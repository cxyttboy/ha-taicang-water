"""太仓水务 Home Assistant 集成"""

import logging
from datetime import datetime, timedelta, timezone

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TaicangWaterApi
from .const import (
    CONF_GATEWAY_URL,
    CONF_SCAN_INTERVAL,
    CONF_USER_NO,
    DEFAULT_GATEWAY_URL,
    DEFAULT_SCAN_INTERVAL_HOURS,
    DOMAIN,
    PLATFORMS,
)

_LOGGER = logging.getLogger(__name__)


class TaicangWaterCoordinator(DataUpdateCoordinator[dict]):
    """统一定时拉取太仓水务数据"""

    def __init__(self, hass: HomeAssistant, api: TaicangWaterApi, interval_hours: int, user_no: str):
        super().__init__(
            hass,
            _LOGGER,
            name=f"太仓水务 {user_no[-4:]}",
            update_interval=timedelta(hours=interval_hours),
        )
        self.api = api
        self.user_no = user_no
        # DataUpdateCoordinator 没有内置时间戳属性，这里自己维护，供传感器使用
        self.last_update_success_time: datetime | None = None

    async def _async_update_data(self) -> dict:
        try:
            data = await self.api.async_get_all_data()
        except Exception as exc:
            raise UpdateFailed(f"拉取太仓水务数据失败: {exc}") from exc
        self.last_update_success_time = datetime.now(timezone.utc)
        # 全部子请求都失败才判定为整体失败；部分失败仍产出可用数据
        if len(data) <= 1 and data.get("_errors"):
            raise UpdateFailed("; ".join(data["_errors"]))
        return data


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """设置集成"""
    user_no = entry.data[CONF_USER_NO]
    # options 优先（用户可在"配置"里改刷新间隔/网关地址，无需删掉重建）
    interval = entry.options.get(
        CONF_SCAN_INTERVAL,
        entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_HOURS),
    )
    gateway_url = entry.options.get(
        CONF_GATEWAY_URL,
        entry.data.get(CONF_GATEWAY_URL, DEFAULT_GATEWAY_URL),
    )

    api = TaicangWaterApi(
        user_no,
        session=async_get_clientsession(hass),
        gateway_url=gateway_url,
    )
    coordinator = TaicangWaterCoordinator(hass, api, interval, user_no)

    # 首次刷新：即使失败也允许集成加载（传感器会显示 unavailable 并在下周期重试），
    # 避免网络/WAF 临时波动导致整个集成无法初始化。用 async_refresh 而非
    # async_config_entry_first_refresh，后者失败会抛 ConfigEntryNotReady 阻断加载。
    try:
        await coordinator.async_refresh()
    except Exception as exc:
        _LOGGER.warning("太仓水务首次刷新失败，集成将以离线状态加载: %s", exc)

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    _LOGGER.info("太仓水务集成已加载: %s", entry.title)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """配置选项变更后重载集成"""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """卸载集成"""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unload_ok
