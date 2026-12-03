"""太仓水务 API 客户端

协议：POST /wechat_interface/wechat/interface
请求：AES-128-ECB(PKCS7) 加密业务 JSON, AES 密钥用 RSA-2048 公钥加密
返回：独立 AES 密钥加密的 JSON, 该密钥用 RSA 公钥加密，需私钥解密

cryptography 是 Home Assistant 核心自带依赖，无需额外安装。
"""

import base64
import json
import logging
import secrets
import string
import urllib.parse
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import aiohttp
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding as asym_padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.padding import PKCS7

from .const import (
    AGENCY_CODE,
    API_ENDPOINT,
    BASE_URL,
    DEFAULT_GATEWAY_URL,
    METHOD_ACCOUNT,
    METHOD_BILLS,
    METHOD_DAILY_USAGE,
    METHOD_MEMO,
    METHOD_MONTHLY_USAGE,
    METHOD_NOTICE,
    METHOD_PAYMENTS,
    RSA_PRIVATE_KEY_B64,
    RSA_PUBLIC_KEY_B64,
)

_LOGGER = logging.getLogger(__name__)


class TaicangWaterError(Exception):
    """太仓水务 API 通用异常"""


class CryptoInitError(TaicangWaterError):
    """加密组件初始化失败"""


def _load_keys():
    """加载 RSA 公私钥（DER Base64 -> 对象）"""
    try:
        public_key = serialization.load_der_public_key(base64.b64decode(RSA_PUBLIC_KEY_B64))
        private_key = serialization.load_der_private_key(base64.b64decode(RSA_PRIVATE_KEY_B64), password=None)
        return public_key, private_key
    except Exception as exc:  # pragma: no cover
        raise CryptoInitError(f"RSA 密钥加载失败: {exc}") from exc


# 前端 d() 函数：16 位随机串（1 特殊字符 + 7 大写 + 8 小写），服务端只当 AES-128 key 用
_SPECIAL = list("!@#$%&*()_123456789")
_UPPER = list(string.ascii_uppercase)
_LOWER = list(string.ascii_lowercase)


def _random_aes_key(length: int = 16) -> str:
    """生成与前端等价的随机 AES 密钥字符串（ASCII，长度=16 字节）"""
    chars = [_SPECIAL[0], *_UPPER[:7], *_LOWER[:8]]
    # 打乱并补足到 length 位，保证全 ASCII
    pool = _SPECIAL + _UPPER + _LOWER
    return "".join(secrets.choice(pool) for _ in range(length))


def _random_unique_key(length: int = 32) -> str:
    pool = string.ascii_letters + string.digits
    return "".join(secrets.choice(pool) for _ in range(length))


def _now_str() -> str:
    """北京时间 YYYYMMDDHHMMSS"""
    now = datetime.now(timezone(timedelta(hours=8)))
    return now.strftime("%Y%m%d%H%M%S")


class TaicongWaterCrypto:
    """RSA + AES 加解密封装，纯同步无 IO"""

    def __init__(self):
        self._pub, self._priv = _load_keys()

    def encrypt_request(self, biz_obj: dict) -> str:
        """加密业务 JSON，返回 requestJsonStr 字符串"""
        plain = json.dumps(biz_obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        aes_key = _random_aes_key(16).encode("utf-8")

        # AES-128-ECB / PKCS7
        padder = PKCS7(128).padder()
        padded = padder.update(plain) + padder.finalize()
        encryptor = Cipher(algorithms.AES(aes_key), modes.ECB()).encryptor()
        enc_data = encryptor.update(padded) + encryptor.finalize()

        # RSA-2048 公钥加密 AES 密钥
        enc_key = self._pub.encrypt(aes_key, asym_padding.PKCS1v15())

        return json.dumps(
            {
                "data": base64.b64encode(enc_data).decode("ascii"),
                "key": base64.b64encode(enc_key).decode("ascii"),
            },
            separators=(",", ":"),
        ), aes_key.decode("utf-8")

    def decrypt_response(self, payload: dict, fallback_key: str = "") -> dict:
        """解密响应 payload -> 业务 JSON dict"""
        enc_data = base64.b64decode(payload["data"])
        enc_key = base64.b64decode(payload["key"])

        # 响应密钥用 RSA 私钥解；失败则复用请求密钥（兼容两种实现）
        try:
            aes_key = self._priv.decrypt(enc_key, asym_padding.PKCS1v15())
        except Exception:
            if not fallback_key:
                raise TaicangWaterError("响应密钥解密失败且无回退密钥")
            aes_key = fallback_key.encode("utf-8")

        decryptor = Cipher(algorithms.AES(aes_key), modes.ECB()).decryptor()
        padded = decryptor.update(enc_data) + decryptor.finalize()
        unpadder = PKCS7(128).unpadder()
        plain = unpadder.update(padded) + unpadder.finalize()
        return json.loads(plain.decode("utf-8"))


class TaicangWaterApi:
    """太仓水务 API 客户端（aiohttp，异步）"""

    def __init__(
        self,
        user_no: str,
        session: Optional[aiohttp.ClientSession] = None,
        verify_ssl: bool = True,
        gateway_url: str = DEFAULT_GATEWAY_URL,
    ):
        self.user_no = str(user_no).strip()
        self._session = session
        self._own_session = session is None
        self._verify_ssl = verify_ssl
        self._gateway_url = (gateway_url or DEFAULT_GATEWAY_URL).rstrip("/")
        self._crypto = TaicongWaterCrypto()
        self._last_keys: dict[str, str] = {}

    async def _ensure_session(self):
        if self._session is None or self._session.closed:
            connector = aiohttp.TCPConnector(ssl=self._verify_ssl)
            self._session = aiohttp.ClientSession(connector=connector)
            self._own_session = True
        return self._session

    async def close(self):
        if self._own_session and self._session is not None and not self._session.closed:
            await self._session.close()

    def _build_request(self, method: str, body: dict) -> tuple[str, str]:
        biz = {
            "head": {
                "accessName": method,
                "msgTime": _now_str(),
                "uniqueKey": _random_unique_key(32),
                "memo": METHOD_MEMO.get(method, "查询"),
                "hireCode": AGENCY_CODE,
                "agencyCode": AGENCY_CODE,
                "accessSource": AGENCY_CODE,
            },
            "body": body,
        }
        return self._crypto.encrypt_request(biz)

    async def call(self, method: str, body: dict) -> dict:
        """调用统一网关，返回 body 字典（明文）"""
        request_json_str, aes_key = self._build_request(method, body)
        self._last_keys[method] = aes_key

        session = await self._ensure_session()
        # 直连官方时用 BASE_URL+API_ENDPOINT；使用中继代理时代理挂在网关根路径上，
        # 因此只替换 host 部分，保留 /wechat_interface/wechat/interface 路径。
        if self._gateway_url.rstrip("/") == BASE_URL.rstrip("/"):
            url = BASE_URL + API_ENDPOINT
        else:
            url = self._gateway_url + API_ENDPOINT
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "b": "1",
            "User-Agent": (
                "Mozilla/5.0 (Linux; U; Android 13; zh-CN; SM-S9180 Build/TP1A) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/110.0.0.0 "
                "Mobile Safari/537.36 MicroMessenger/8.0.47"
            ),
            # Origin/Referer 必须是水务官网，WAF 会校验；即使走代理也保持官方值
            "Origin": BASE_URL,
            "Referer": BASE_URL + "/wechat_public_page/",
            "Accept": "*/*",
        }
        payload_form = "requestJsonStr=" + urllib.parse.quote(request_json_str, safe="")

        try:
            async with session.post(
                url,
                data=payload_form,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                text = await resp.text()
                if resp.status != 200:
                    raise TaicangWaterError(f"HTTP {resp.status}: {text[:150]}")
        except aiohttp.ClientError as exc:
            raise TaicangWaterError(f"网络请求失败: {exc}") from exc

        try:
            envelope = json.loads(text)
        except json.JSONDecodeError as exc:
            raise TaicangWaterError(f"响应非 JSON: {text[:150]}") from exc

        if "data" not in envelope or "key" not in envelope:
            raise TaicangWaterError(f"响应缺少加密字段: {str(envelope)[:150]}")

        try:
            plain = self._crypto.decrypt_response(envelope, fallback_key=aes_key)
        except Exception as exc:
            raise TaicangWaterError(f"响应解密失败: {exc}") from exc

        body_out = plain.get("body", {})
        if isinstance(body_out, dict):
            code = body_out.get("responseCode")
            if code and code != "ok":
                raise TaicangWaterError(f"业务错误 {code}: {body_out.get('responseMsg', '')}")
        return body_out

    # ============ 业务封装 ============
    async def async_get_account(self) -> dict:
        return await self.call(METHOD_ACCOUNT, {"userNo": self.user_no})

    async def async_get_bills(self, page: int = 1, page_size: int = 20) -> dict:
        # 抓包验证：arscrarmonths/arscrarmonthe 为账单月份区间
        now = datetime.now(timezone(timedelta(hours=8)))
        start = f"{now.year - 1}.{now.month:02d}"
        end = f"{now.year + 1}.{now.month:02d}"
        return await self.call(
            METHOD_BILLS,
            {
                "userNo": self.user_no,
                "hireCode": AGENCY_CODE,
                "arscrarmonths": start,
                "arscrarmonthe": end,
                "currentPage": page,
                "pageSize": page_size,
            },
        )

    async def async_get_payments(self, page: int = 1, page_size: int = 30) -> dict:
        return await self.call(
            METHOD_PAYMENTS,
            {"userNo": self.user_no, "hireCode": AGENCY_CODE, "currentPage": page, "pageSize": page_size},
        )

    async def async_get_monthly_usage(self) -> dict:
        now = datetime.now(timezone(timedelta(hours=8)))
        start = f"{now.year - 1}.{now.month:02d}"
        end = f"{now.year}.{now.month:02d}"
        return await self.call(
            METHOD_MONTHLY_USAGE,
            {"userNo": self.user_no, "recsMonth": start, "receMonth": end},
        )

    async def async_get_daily_usage(self, rows: int = 30) -> dict:
        return await self.call(METHOD_DAILY_USAGE, {"userNo": self.user_no, "yrownum": str(rows)})

    async def async_get_notice(self) -> dict:
        return await self.call(METHOD_NOTICE, {})

    async def async_get_all_data(self) -> dict:
        """聚合拉取全部业务数据，单项失败不影响其他"""
        result: dict[str, Any] = {}
        errors: list[str] = []
        tasks = {
            "account": self.async_get_account,
            "bills": self.async_get_bills,
            "payments": self.async_get_payments,
            "monthly": self.async_get_monthly_usage,
            "daily": self.async_get_daily_usage,
        }
        for key, func in tasks.items():
            try:
                result[key] = await func()
            except Exception as exc:
                errors.append(f"{key}: {exc}")
                _LOGGER.warning("拉取 %s 失败: %s", key, exc)
        if errors:
            result["_errors"] = errors
        return result
