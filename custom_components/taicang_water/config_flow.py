"""太仓水务配置流程"""

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TaicangWaterApi, TaicangWaterError
from .const import (
    CONF_GATEWAY_URL,
    CONF_SCAN_INTERVAL,
    CONF_TWO_DAY_SMOOTH,
    CONF_USER_NO,
    DEFAULT_GATEWAY_URL,
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL_HOURS,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

CONF_SKIP_VALIDATION = "skip_validation"


class TaicangWaterConfigFlow(ConfigFlow, domain=DOMAIN):
    """太仓水务配置流程"""

    VERSION = 1

    @staticmethod
    def _schema(user_input: dict[str, Any], show_skip: bool = False):
        schema = {
            vol.Required(CONF_USER_NO, default=user_input.get(CONF_USER_NO, "")): str,
            vol.Optional(CONF_NAME, default=user_input.get(CONF_NAME, DEFAULT_NAME)): str,
            vol.Optional(
                CONF_SCAN_INTERVAL,
                default=user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_HOURS),
            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=168)),
            vol.Optional(
                CONF_GATEWAY_URL,
                default=user_input.get(CONF_GATEWAY_URL, DEFAULT_GATEWAY_URL),
            ): str,
            vol.Optional(
                CONF_TWO_DAY_SMOOTH,
                default=user_input.get(CONF_TWO_DAY_SMOOTH, False),
            ): bool,
        }
        if show_skip:
            schema[vol.Optional(CONF_SKIP_VALIDATION, default=False)] = bool
        return vol.Schema(schema)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        detail = ""

        if user_input is not None:
            user_no = str(user_input.get(CONF_USER_NO, "")).strip()
            name = (user_input.get(CONF_NAME) or DEFAULT_NAME).strip()
            gateway_url = str(user_input.get(CONF_GATEWAY_URL) or DEFAULT_GATEWAY_URL).strip()
            if not gateway_url.startswith(("http://", "https://")):
                gateway_url = "http://" + gateway_url
            show_skip = bool(user_input.get(CONF_SKIP_VALIDATION))

            if not user_no.isdigit() or not (6 <= len(user_no) <= 20):
                errors[CONF_USER_NO] = "invalid_user_no"
            else:
                await self.async_set_unique_id(user_no)
                self._abort_if_unique_id_configured()

                validated = show_skip
                if not show_skip:
                    api = TaicangWaterApi(
                        user_no,
                        session=async_get_clientsession(self.hass),
                        gateway_url=gateway_url,
                    )
                    try:
                        data = await api.async_get_account()
                        if data.get("userInfo"):
                            validated = True
                        else:
                            errors[CONF_USER_NO] = "invalid_user_no"
                    except TaicangWaterError as exc:
                        detail = str(exc)
                        _LOGGER.warning("验证户号失败: %s", detail)
                        errors[CONF_USER_NO] = "cannot_connect"
                    except Exception as exc:  # noqa: BLE001 - 把任何未预期异常也显示出来便于诊断
                        detail = f"{type(exc).__name__}: {exc}"
                        _LOGGER.exception("验证户号时出现未预期异常")
                        errors[CONF_USER_NO] = "cannot_connect"

                if validated and not errors:
                    return self.async_create_entry(
                        title=f"{name} ({user_no[-4:]})",
                        data={
                            CONF_USER_NO: user_no,
                            CONF_NAME: name,
                            CONF_SCAN_INTERVAL: user_input.get(
                                CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_HOURS
                            ),
                            CONF_GATEWAY_URL: gateway_url,
                            CONF_TWO_DAY_SMOOTH: user_input.get(CONF_TWO_DAY_SMOOTH, False),
                        },
                    )

            # 校验未通过：显示表单，网络错误时给出"跳过验证"选项
            # 把真实错误原因放进 description 占位符，用户无需翻日志即可看到根因
            placeholders = {"detail": f"\n\n**诊断信息**：`{detail}`" if detail else ""}
            return self.async_show_form(
                step_id="user",
                data_schema=self._schema(user_input, show_skip=("cannot_connect" in errors)),
                errors=errors,
                description_placeholders=placeholders,
            )

        return self.async_show_form(
            step_id="user",
            data_schema=self._schema({}),
            description_placeholders={"detail": ""},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return TaicangWaterOptionsFlow()


class TaicangWaterOptionsFlow(OptionsFlow):
    """允许安装后修改刷新间隔与网关地址（无需删除重建）"""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        entry = self.config_entry
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_SCAN_INTERVAL,
                    default=entry.options.get(
                        CONF_SCAN_INTERVAL,
                        entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_HOURS),
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=168)),
                vol.Optional(
                    CONF_GATEWAY_URL,
                    default=entry.options.get(
                        CONF_GATEWAY_URL,
                        entry.data.get(CONF_GATEWAY_URL, DEFAULT_GATEWAY_URL),
                    ),
                ): str,
                vol.Optional(
                    CONF_TWO_DAY_SMOOTH,
                    default=entry.options.get(
                        CONF_TWO_DAY_SMOOTH,
                        entry.data.get(CONF_TWO_DAY_SMOOTH, False),
                    ),
                ): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
