"""太仓水务传感器

数据来源（统一网关方法名）：
  CXQF      账户余额/基础信息
  CXZDJL    账单记录
  CXJFJL2FY 缴费记录
  CXSFSL    月度水费水量
  CXYCSFSL  日用水（远传表）
"""

import logging
import re
from datetime import date, datetime, timedelta
from typing import Any, Optional

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import TaicangWaterCoordinator
from .const import (
    CONF_TWO_DAY_SMOOTH,
    CONF_USER_NO,
    DOMAIN,
    SENSOR_TYPES,
    WATER_BILLING_CYCLE,
    WATER_PRICE_UNIT,
    WATER_TIER1_MAX,
    WATER_TIER1_PRICE,
    WATER_TIER2_MAX,
    WATER_TIER2_PRICE,
    WATER_TIER3_PRICE,
    WATER_USAGE_UNIT,
)

_LOGGER = logging.getLogger(__name__)

UNIT_MAP = {"CNY": "CNY", "m³": "m³", "t": "t", "元/t": "元/t"}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: TaicangWaterCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [
        TaicangWaterSensor(coordinator, entry, key, cfg)
        for key, cfg in SENSOR_TYPES.items()
    ]
    async_add_entities(entities)


def _to_float(value: Any) -> Optional[float]:
    """安全转 float"""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_datetime(value: Any) -> Optional[datetime]:
    """解析日期时间字符串 -> 带时区的 datetime（HA timestamp sensor 要求 aware）"""
    if not value:
        return None
    s = str(value).strip()
    dt = dt_util.parse_datetime(s)
    if dt is None:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d"):
            try:
                dt = datetime.strptime(s, fmt)
                break
            except ValueError:
                continue
    if dt is None:
        return None
    # naive -> 按 HA 配置的本地时区补上时区信息（兼容 zoneinfo / pytz）
    if dt.tzinfo is None:
        tz = dt_util.DEFAULT_TIME_ZONE
        dt = dt.replace(tzinfo=tz) if hasattr(tz, "key") else tz.localize(dt)
    return dt


# ---- 辅助信息（electricity-info-card）字段归一化 ----
_DAY_KEYS = (
    "rq", "kfrq", "ysrq", "jzrq", "date", "day", "statDate", "useDate",
    "dataDate", "createTime", "time", "rqDate", "waterDate",
)
_MONTH_KEYS = (
    "recMonth", "month", "y_m", "ym", "billMonth", "rlmonth", "acctMonth",
)


def _norm_day(value: Any) -> Optional[str]:
    """任意日期表示 -> 'YYYY-MM-DD'，无法识别返回 None"""
    if not value:
        return None
    s = str(value).strip()
    m = re.search(r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})", s)
    if not m:
        m = re.fullmatch(r"(20\d{2})(\d{2})(\d{2})", s)
    if not m:
        return None
    y, mo, d = (int(x) for x in m.groups())
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return None
    return f"{y:04d}-{mo:02d}-{d:02d}"


def _norm_month(value: Any) -> Optional[str]:
    """任意月份表示 -> 'YYYY-MM'，无法识别返回 None"""
    if not value:
        return None
    s = str(value).strip()
    m = re.search(r"(20\d{2})[-/.年](\d{1,2})", s)
    if not m:
        m = re.fullmatch(r"(20\d{2})(\d{2})", s)
    if not m:
        return None
    y, mo = int(m.group(1)), int(m.group(2))
    if not (1 <= mo <= 12):
        return None
    return f"{y:04d}-{mo:02d}"


def _pick_field(obj: dict, keys: tuple, normalizer) -> Optional[str]:
    """优先按候选键取值，失败后扫描全部字符串值"""
    for key in keys:
        if key in obj:
            got = normalizer(obj.get(key))
            if got:
                return got
    for value in obj.values():
        if isinstance(value, (str, int, float)):
            got = normalizer(value)
            if got:
                return got
    return None


def _pick_day(obj: dict) -> Optional[str]:
    return _pick_field(obj, _DAY_KEYS, _norm_day)


def _pick_month(obj: dict) -> Optional[str]:
    return _pick_field(obj, _MONTH_KEYS, _norm_month)


def _smooth_two_day(values: list[float]) -> list[float]:
    """把「两天一上传」的用量还原到每一天。

    水务远传表每两天上报一次：上传日写入**前一日 + 当日**的合计，
    非上传日为 0。真实每天 1 吨时接口返回 2,0,2,0,...。

    处理规则（按日期升序）：
    - 非零日与它**前面**紧邻的零值日配对，合计量均摊到这两天；
      这样即使窗口最后一天刚好是上传日（2,0,2），今天也能还原成 1。
    - 序列首日没有前一日可配对：其合计有一天落在窗口之外，折半保留。
    - 前一日也是非零（逐日上传）时不拆分，保持真实值。
    - 已被配对过的零值日不重复使用。
    """
    # 没有零值日说明是逐日上传，不存在隔日合计，直接返回
    if not any(v is not None and v == 0 for v in values):
        return list(values)

    n = len(values)
    out = list(values)
    paired: set[int] = set()
    for i in range(n):
        v = values[i]
        if v is None or v <= 0:
            continue
        if i > 0 and (i - 1) not in paired and (values[i - 1] or 0) == 0:
            half = round(v / 2, 2)
            out[i] = half
            out[i - 1] = half
            paired.add(i)
            paired.add(i - 1)
        elif i == 0:
            # 窗口外还有一天被这次上传覆盖，只保留属于首日的那一半
            out[0] = round(v / 2, 2)
    return out


def build_billing_standard(year: Optional[int] = None, year_usage: float = 0.0) -> dict:
    """生成 electricity-info-card 可识别的「计费标准」对象。

    卡片 v4 对 water/gas 类型，若 YAML 未手动写 tier1_max/tier1_price 等，
    会从实体属性的 `计费标准` 节点自动读取阶梯额度与单价。
    字段名按卡片源码（renderPriceBlock / updateTierDisplay）约定生成。

    year_usage: 当年累计用水量（吨）。卡片阶梯指示器（updateTierIndicator）
    读取「年阶梯累计用水量」与「当前年阶梯档」；若这两个字段缺失，卡片会
    回退用 daylist 最近 30 天数据推断档位与用量，导致阶梯标记显示成短期
    用量（如 3.9 吨）而非真实年累计（如 50 吨）。因此这里必须一并输出。
    """
    y = year or datetime.now().year
    if year_usage <= WATER_TIER1_MAX:
        current_tier = "第1档"
    elif year_usage <= WATER_TIER2_MAX:
        current_tier = "第2档"
    else:
        current_tier = "第3档"
    return {
        "计费标准": "年阶梯",
        "年阶梯第2档起始用水量": WATER_TIER1_MAX,
        "年阶梯第3档起始用水量": WATER_TIER2_MAX,
        "年阶梯第1档水价": WATER_TIER1_PRICE,
        "年阶梯第2档水价": WATER_TIER2_PRICE,
        "年阶梯第3档水价": WATER_TIER3_PRICE,
        "当前年阶梯档": current_tier,
        "年阶梯累计用水量": round(year_usage, 2),
        "当前年阶梯起始日期": f"{y}.01.01",
        "当前年阶梯结束日期": f"{y}.12.31",
        "计费周期": WATER_BILLING_CYCLE,
        "用量单位": WATER_USAGE_UNIT,
        "单价单位": WATER_PRICE_UNIT,
    }


class TaicangWaterSensor(CoordinatorEntity, SensorEntity):
    """太仓水务数据传感器"""

    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, key: str, cfg: dict):
        super().__init__(coordinator)
        self._key = key
        self._cfg = cfg
        self._user_no = entry.data[CONF_USER_NO]
        # 隔日上传摊平：options 优先，默认关闭（水务接口已逐日上传）
        self._two_day_smooth = bool(
            entry.options.get(
                CONF_TWO_DAY_SMOOTH,
                entry.data.get(CONF_TWO_DAY_SMOOTH, False),
            )
        )

        self._attr_unique_id = f"taicang_water_{self._user_no}_{key}"
        self._attr_name = cfg["name"]
        self._attr_icon = cfg.get("icon")
        self._attr_native_unit_of_measurement = UNIT_MAP.get(cfg.get("unit"))

        device_class = cfg.get("device_class")
        if device_class == "monetary":
            self._attr_device_class = SensorDeviceClass.MONETARY
        elif device_class == "water":
            self._attr_device_class = SensorDeviceClass.WATER
        elif device_class == "timestamp":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP

        state_class = cfg.get("state_class")
        if state_class == "total":
            self._attr_state_class = SensorStateClass.TOTAL
        elif state_class == "total_increasing":
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._user_no)},
            name=f"太仓水务 {self._user_no[-4:]}",
            manufacturer="太仓市水务集团",
            model="网上营业厅",
            configuration_url="https://www.tcwt.net",
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.last_update_success

    @property
    def name(self) -> Optional[str]:
        """最近两日日用水量按接口实际日期命名，避免「昨日/前日」产生歧义。

        entity_id 保持不变，只覆盖显示名；数据刷新时随状态一起更新。
        """
        if self._key in ("today_usage", "yesterday_usage"):
            series = self._daily_series()
            idx = -1 if self._key == "today_usage" else -2
            if len(series) >= abs(idx):
                day = series[idx].get("day")
                if day:
                    return f"{day} 用水量"
        return self._attr_name

    def _account(self) -> dict:
        return (self.coordinator.data or {}).get("account", {}).get("userInfo", {}) or {}

    def _bills(self) -> list:
        page = (self.coordinator.data or {}).get("bills", {}).get("bcsReceivableInfoPage", {}) or {}
        return page.get("list", []) or []

    def _payments(self) -> list:
        page = (self.coordinator.data or {}).get("payments", {}).get("bcsPaymentPage", {}) or {}
        return page.get("list", []) or []

    def _monthly(self) -> list:
        return (self.coordinator.data or {}).get("monthly", {}).get("list", []) or []

    def _daily(self) -> list:
        return (self.coordinator.data or {}).get("daily", {}).get("list", []) or []

    def _daily_series(self) -> list[dict]:
        """按日期升序返回日用水序列，并按配置摊平隔日上传的合计值。

        每一项含 day / num（摊平后）/ raw_num（接口原值）。
        日期无法识别的条目保留在序列末尾，不参与日期排序键。
        """
        rows: list[dict] = []
        for d in self._daily():
            num = _to_float(d.get("yssl"))
            if num is None:
                continue
            rows.append({
                "day": _pick_day(d),
                "num": num,
                "raw_num": num,
            })
        rows.sort(key=lambda r: r["day"] or "9999-99-99")

        if self._two_day_smooth:
            smoothed = _smooth_two_day([r["num"] for r in rows])
            for row, value in zip(rows, smoothed):
                row["num"] = value
        return rows

    @property
    def native_value(self):
        key = self._key
        data = self.coordinator.data or {}

        # ---- 阶梯水价（固定值，集成内直接可见）----
        tier_values = {
            "tier1_max": WATER_TIER1_MAX,
            "tier1_price": WATER_TIER1_PRICE,
            "tier2_max": WATER_TIER2_MAX,
            "tier2_price": WATER_TIER2_PRICE,
            "tier3_price": WATER_TIER3_PRICE,
            "billing_cycle": WATER_BILLING_CYCLE,
        }
        if key in tier_values:
            return tier_values[key]

        # ---- 状态 ----
        if key == "last_update":
            return getattr(self.coordinator, "last_update_success_time", None)
        if key == "data_source":
            errors = data.get("_errors", [])
            if not data:
                return "无数据"
            if errors:
                return f"部分失败({len(errors)})"
            return "正常"

        # ---- 账户 (CXQF) ----
        if key in ("account_balance", "payable_amount", "total_arrears", "total_late_fee", "arrears_count"):
            ui = self._account()
            mapping = {
                "account_balance": "balance",
                "payable_amount": "payableMoney",
                "total_arrears": "totalArrears",
                "total_late_fee": "totalLateFee",
                "arrears_count": "arrearsNum",
            }
            val = _to_float(ui.get(mapping[key]))
            if key == "arrears_count" and val is not None:
                return int(val)
            return val
        if key == "user_name":
            return self._account().get("userName") or None
        if key == "user_address":
            return self._account().get("userAddr") or None
        if key == "can_pay":
            v = self._account().get("isCanPay")
            return "是" if str(v) == "1" else ("否" if v is not None else None)

        # ---- 账单 (CXZDJL) ----
        bills = self._bills()
        if key == "latest_bill_amount":
            return _to_float(bills[0].get("rlje")) if bills else None
        if key == "latest_bill_usage":
            return _to_float(bills[0].get("rlsl")) if bills else None
        if key == "latest_bill_month":
            return bills[0].get("rlmonth") if bills else None
        if key == "latest_bill_paid":
            if not bills:
                return None
            return "已缴" if str(bills[0].get("rlpaidflag")).upper() == "Y" else "未缴"

        # ---- 缴费记录 (CXJFJL2FY) ----
        pays = self._payments()
        if key == "latest_payment_amount":
            return _to_float(pays[0].get("paidment")) if pays else None
        if key == "latest_payment_time":
            return _parse_datetime(pays[0].get("pdatetime")) if pays else None
        if key == "latest_payment_method":
            return pays[0].get("manageName") if pays else None
        if key in ("year_payment_count", "year_payment_total"):
            year = datetime.now().year
            year_pays = [p for p in pays if str(p.get("pdatetime", "")).startswith(str(year))]
            if key == "year_payment_count":
                return len(year_pays) if pays else None
            total = sum(_to_float(p.get("paidment")) or 0 for p in year_pays)
            return round(total, 2) if year_pays else None

        # ---- 用水量 ----
        monthly = self._monthly()
        daily = self._daily()
        if key == "current_usage":
            return _to_float(monthly[0].get("water")) if monthly else None
        if key == "current_charge":
            return _to_float(monthly[0].get("chargeAmt")) if monthly else None
        if key == "meter_reading":
            # 优先用日用水实时表底，否则用月度账单表底
            if daily:
                return _to_float(daily[-1].get("ycEcode"))
            if monthly:
                return _to_float(monthly[0].get("readEcode"))
            return None
        if key == "year_usage_total":
            year = datetime.now().year
            total = 0.0
            found = False
            for m in monthly:
                rm = str(m.get("recMonth", ""))
                if rm.startswith(str(year)):
                    v = _to_float(m.get("water"))
                    if v is not None:
                        total += v
                        found = True
            return round(total, 2) if found else None
        if key == "today_usage":
            series = self._daily_series()
            return series[-1]["num"] if series else None
        if key == "yesterday_usage":
            series = self._daily_series()
            return series[-2]["num"] if len(series) >= 2 else None
        if key == "water_energy_dashboard":
            if daily:
                return _to_float(daily[-1].get("ycEcode"))
            if monthly:
                return _to_float(monthly[0].get("readEcode"))
            return None

        # ---- 辅助信息（electricity-info-card 直接用）----
        # 水费不支持预交，卡片把 sensor.state 当作金额显示，因此返回应付/欠费金额，
        # 而不是账户余额（账户余额恒为 0，显示出来没有意义）。
        if key == "aux_info":
            return _to_float(self._account().get("payableMoney"))

        return None

    @property
    def extra_state_attributes(self) -> dict:
        """electricity-info-card 所需的辅助属性。

        卡片固定读取 date / daylist / monthlist / yearlist，且月/年字段名为
        *EleNum / *EleCost（水费场景沿用该命名，值分别为水量与水费）。
        水务无峰谷分时，全部用量归入 NPq（平），其余时段置 0，避免图表 NaN。
        """
        if self._key != "aux_info":
            return {}

        monthly = self._monthly()
        daily = self._daily()
        payments = self._payments()

        # ---- daylist：最近 30 天、降序（v4 卡片取第一条有效数据作为“数据日期”）----
        # 接口只返回 7 天，缺失日期补 0，日历才能完整显示 30 天；已摊平隔日上传值。
        day_by_date = {
            row["day"]: row["num"]
            for row in self._daily_series()
            if row["day"]
        }
        raw_by_date = {
            row["day"]: row["raw_num"]
            for row in self._daily_series()
            if row["day"]
        }
        daylist = []
        raw_daily = []
        today = date.today()
        for offset in range(0, 30):
            day = (today - timedelta(days=offset)).isoformat()
            num = day_by_date.get(day, 0.0)
            # 日用水接口不带金额，按一档水价 2.91 元/吨估算；垃圾费只在账单中计，不摊到日费用
            cost = round(num * WATER_TIER1_PRICE, 2)
            daylist.append({
                "day": day,
                # v4 卡片对非电类型走“标准数组”检测，要求 usage/amount/day 字段
                "usage": round(num, 2),
                "amount": cost,
                # 卡片 water/gas 默认字段映射旧字段名（usge/money、f_gas/e_gas），
                # 输出同值别名以确保日期行能追加显示用量与费用
                "usge": round(num, 2),
                "money": cost,
                "f_gas": round(num, 2),
                "e_gas": cost,
                "dayEleNum": round(num, 2),
                "dayEleCost": cost,
                "dayTPq": 0,
                "dayPPq": 0,
                "dayNPq": round(num, 2),
                "dayVPq": 0,
            })
            if day in day_by_date:
                raw_daily.append({
                    "day": day,
                    "raw_num": raw_by_date.get(day, num),
                    "num": round(num, 2),
                })

        # ---- monthlist：降序，卡片把 monthlist[1] 当作上月 ----
        monthlist = []
        for m in monthly:
            mk = _pick_month(m)
            num = _to_float(m.get("water"))
            cost = _to_float(m.get("chargeAmt"))
            if not mk or (num is None and cost is None):
                continue
            num = num or 0.0
            month_cost = round(cost, 2) if cost is not None else 0.0
            monthlist.append({
                "month": mk,
                # 标准数组检测字段：date 用 day（YYYY-MM），usage/amount 为用量与金额
                "day": mk,
                "date": mk,
                "usage": round(num, 2),
                "amount": month_cost,
                "monthEleNum": round(num, 2),
                "monthEleCost": month_cost,
                "monthTPq": 0,
                "monthPPq": 0,
                "monthNPq": round(num, 2),
                "monthVPq": 0,
            })
        monthlist.sort(key=lambda x: x["month"], reverse=True)

        # ---- yearlist：由月数据聚合，年份必须是字符串 ----
        year_map: dict[str, dict] = {}
        for item in monthlist:
            y = item["month"][:4]
            agg = year_map.setdefault(y, {
                "year": y, "day": y, "date": y, "usage": 0.0, "amount": 0.0,
                "yearEleNum": 0.0, "yearEleCost": 0.0,
                "yearTPq": 0, "yearPPq": 0, "yearNPq": 0.0, "yearVPq": 0,
            })
            agg["yearEleNum"] += item["monthEleNum"]
            agg["yearEleCost"] += item["monthEleCost"]
            agg["yearNPq"] += item["monthNPq"]
            # 同步累加 v4 标准字段
            agg["usage"] += item["usage"]
            agg["amount"] += item["amount"]
        yearlist = []
        for y in sorted(year_map, reverse=True):
            agg = year_map[y]
            agg["yearEleNum"] = round(agg["yearEleNum"], 2)
            agg["yearEleCost"] = round(agg["yearEleCost"], 2)
            agg["yearNPq"] = round(agg["yearNPq"], 2)
            agg["usage"] = round(agg["usage"], 2)
            agg["amount"] = round(agg["amount"], 2)
            yearlist.append(agg)

        # ---- 缴费记录：兼容 jiaofei_entity 与旧版 paylist ----
        jiaofei = []
        paylist = []
        for p in payments:
            dt = _parse_datetime(p.get("pdatetime"))
            amount = _to_float(p.get("paidment"))
            method = p.get("manageName") or ""
            jiaofei.append({
                "date": dt.strftime("%Y-%m-%d %H:%M:%S") if dt else str(p.get("pdatetime") or ""),
                "pay_amount": amount,
                "pay_mode": method,
            })
            paylist.append({
                "payDate": dt.strftime("%Y-%m-%d %H:%M:%S") if dt else str(p.get("pdatetime") or ""),
                "rcvAmt": str(amount) if amount is not None else "",
                "payModeName": method,
            })

        ts = getattr(self.coordinator, "last_update_success_time", None)
        date_str = ts.strftime("%Y-%m-%d %H:%M:%S") if ts else datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 水费不预交，只有欠费时才谈"还能用多少天"：按当年日均水费估算
        payable = _to_float(self._account().get("payableMoney")) or 0.0
        current_year_item = next(
            (i for i in yearlist if i.get("year") == str(datetime.now().year)),
            None,
        )
        current_year_amount = current_year_item.get("amount", 0.0) if current_year_item else 0.0
        # 当年累计用水量：优先取年聚合值，回退到独立传感器同口径（月用水累加）
        current_year_usage = current_year_item.get("usage", 0.0) if current_year_item else 0.0
        avg_daily_cost = current_year_amount / 365 if current_year_amount else 0.0
        remaining_days = int(payable // avg_daily_cost) if avg_daily_cost > 0 and payable > 0 else 0

        return {
            "date": date_str,
            "剩余天数": remaining_days,
            "daylist": daylist,
            "monthlist": monthlist,
            "yearlist": yearlist,
            "jiaofei": jiaofei,
            "paylist": paylist,
            "daily_raw": raw_daily,
            "two_day_smooth": self._two_day_smooth,
            # 阶梯水价由集成直接提供，卡片 YAML 不必再写 tier1_max / tier1_price
            # 传入当年累计用水量，让卡片阶梯指示器按年累计定位（而非回退到 daylist 的近 30 天）
            "计费标准": build_billing_standard(datetime.now().year, current_year_usage),
            "tier_config": {
                "tier1_max": WATER_TIER1_MAX,
                "tier1_price": WATER_TIER1_PRICE,
                "tier2_max": WATER_TIER2_MAX,
                "tier2_price": WATER_TIER2_PRICE,
                "tier3_price": WATER_TIER3_PRICE,
                "billing_cycle": WATER_BILLING_CYCLE,
                "usage_unit": WATER_USAGE_UNIT,
                "price_unit": WATER_PRICE_UNIT,
            },
            "usage_unit": WATER_USAGE_UNIT,
            "price_unit": WATER_PRICE_UNIT,
            "raw_keys": {
                "daily": sorted({k for d in daily for k in d.keys()}),
                "monthly": sorted({k for m in monthly for k in m.keys()}),
            },
        }
