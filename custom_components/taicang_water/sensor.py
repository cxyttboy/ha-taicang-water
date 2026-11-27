"""太仓水务传感器

数据来源（统一网关方法名）：
  CXQF      账户余额/基础信息
  CXZDJL    账单记录
  CXJFJL2FY 缴费记录
  CXSFSL    月度水费水量
  CXYCSFSL  日用水（远传表）
"""

import logging
from datetime import datetime
from typing import Any, Optional

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import TaicangWaterCoordinator
from .const import CONF_USER_NO, DOMAIN, SENSOR_TYPES

_LOGGER = logging.getLogger(__name__)

UNIT_MAP = {"CNY": "CNY", "m³": "m³"}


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
    """解析 'YYYY-MM-DD HH:MM:SS' -> datetime"""
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            continue
    return None


class TaicangWaterSensor(CoordinatorEntity, SensorEntity):
    """太仓水务数据传感器"""

    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, key: str, cfg: dict):
        super().__init__(coordinator)
        self._key = key
        self._cfg = cfg
        self._user_no = entry.data[CONF_USER_NO]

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

    @property
    def native_value(self):
        key = self._key
        data = self.coordinator.data or {}

        # ---- 状态 ----
        if key == "last_update":
            return self.coordinator.last_update_success_time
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
            return _to_float(daily[-1].get("yssl")) if daily else None
        if key == "yesterday_usage":
            return _to_float(daily[-2].get("yssl")) if len(daily) >= 2 else None
        if key == "water_energy_dashboard":
            if daily:
                return _to_float(daily[-1].get("ycEcode"))
            if monthly:
                return _to_float(monthly[0].get("readEcode"))
            return None

        return None
