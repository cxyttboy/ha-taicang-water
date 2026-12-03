"""太仓水务 Home Assistant 集成常量定义"""

from homeassistant.const import Platform, UnitOfVolume, UnitOfTime

# ============ 基础 ============
DOMAIN = "taicang_water"
PLATFORM_NAME = "太仓水务"
PLATFORMS = [Platform.SENSOR]

# ============ API ============
BASE_URL = "https://www.tcwt.net"
API_ENDPOINT = "/wechat_interface/wechat/interface"
AGENCY_CODE = "kfr"  # 太仓水务机构代码

# 自定义网关：当 HA 主机的 TLS 指纹被雷池 WAF 拦截时，可指向一个能过 WAF 的中转代理
# （例如跑在 Windows 上的 Node 转发服务）。默认直连官方网关。
CONF_GATEWAY_URL = "gateway_url"
DEFAULT_GATEWAY_URL = BASE_URL

# RSA 密钥对：源自营业厅前端 JS 硬编码（网站公开材料，非用户隐私）
# 公钥加密请求 AES 密钥；私钥解密响应的 AES 密钥
RSA_PUBLIC_KEY_B64 = (
    "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAlzDkhg91zfiJOiaOcL5ALovfBMEUMxKAds1qYkfBEZ2IGowIr6zYXRqg8SsA9zgHs4yHl7N1N2NVRj3wQgm8O8NLi3t9868W/N46TWPSSe0EScio+ZBERz2pdp18WoF2n2z4pmKHFZUGAlnUiv1BDXi58xCQF5Ncwp3CTmP6M2MtzBSHE3H43PPOM4oLtxn/71bve2/IPlixxc8vRVDmUBqhkVgz5PZ0d4uqnM2DEDEiBc/PLJP5C7Sia2EYLp70rgw3SxEKtd2Oh2lrIeJXK4B8m5oX9v/HX53pFUQ0YOHVm+u8Rpwiul9ts1QOC1cTIYT48g8DmQxjUGwGQVaTVQIDAQAB"
)
RSA_PRIVATE_KEY_B64 = (
    "MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQCXMOSGD3XN+Ik6Jo5wvkAui98EwRQzEoB2zWpiR8ERnYgajAivrNhdGqDxKwD3OAezjIeXs3U3Y1VGPfBCCbw7w0uLe33zrxb83jpNY9JJ7QRJyKj5kERHPal2nXxagXafbPimYocVlQYCWdSK/UENeLnzEJAXk1zCncJOY/ozYy3MFIcTcfjc884zigu3Gf/vVu97b8g+WLHFzy9FUOZQGqGRWDPk9nR3i6qczYMQMSIFz88sk/kLtKJrYRgunvSuDDdLEQq13Y6HaWsh4lcrgHybmhf2/8dfnekVRDRg4dWb67xGnCK6X22zVA4LVxMhhPjyDwOZDGNQbAZBVpNVAgMBAAECggEAWpnhB/kxxjk+ussqJqPLwFjvT2EI4sYel5LnQnfvWcgGLKpn9iZlDf4MHhmAHaXE77Kx+pV/E68CBfLODDTbSRDyL2bUhngRFX1ygLfl54kSPcjygYMTd4GbEMq1H2Nfm4/ovYRjoOpJzJTaSmQTXKhQ/jiZsJcNSk7Rhrpgz/Obqb0wLhHC0AtZJGMoum49L6NOaxwiQvqOhdR4K4RicgaonuexvNNszABjBYQhYTiGGz8JWIcIozMHBUIYvO5di3rjneIQtN8apUD2f7ezD9Qi31+UdlOtGdq3H7j3xPbb0ppezDrQW+I+iothtso0Qj+PaauaxKnIpZCHlpvNbQKBgQDkfO7fVwuMLDj+aQ1B5qAgwTJo3+2mts4BT7Nw8/V5/HnCUS+h4oXTRBGA9x2nLf/4H6FGxvzWyz9f6PNG/2wXHpKFpyKAxNlJvNUHgmT9sDXt2oiIjy19YsvNWiLzulIRs2RA5NdGXkPbnNh7x4z0/p1zJ3/C3lEV8KnsO1UUwwKBgQCpZU3p8UCUPucx20pE+HXpO4dGF2a+lAudaxrxEG+fx+QmyzBeZ+l3EBmpvgulbrYea+7yn+2gV/dBm6rw3S0S70memfQ+w6s8bQDEU56uD9blUpwwivYtS9vBfINJhCV++PKwTS3+T1qHojGSa42AivQUVEZ298eyx5ipqDjWBwKBgHl9kIoCv6odzYRBGYKD/XrNH1+ySawOoYUC+vfBUDI3tApFnt0mFGBcXi5Dt2mwRN2K+/clUUVott7pf4mtwKyeXexhDTCI+ryBgohGpipaKqK5Q0XRU6/K+3DKT7FmzcKJr3Ht/CV3c/9u65ENbv7J77BOPVnBWj4fRErO1ZN/AoGACjhUdRLbJJaO+FEUsAiVhJbU2IO87S6dbMfzfivRsEAtIbIMnwWB7m8IPVd7+GUvk7JLXlQL0Cq+fjTYIWQWvhe1x13egJLpl+GztCSfZD0MaBWN2tfndmAnSAstGJhicsCuU7i0V62N9rTwbLcUeHbptvhGsBLO95hXO5UsqK0CgYEAywIj5zpjfQ+Yu+NGsxizesEVZSy6ohUGfC1Y1IvjxUvRW2lwLhp7qwPk89QQRNP1dsA6S07EDDLULnGvBQPKLnqvoDOP+635Xh6ZAiRAm2uHMMx2tVRT1t6XLVYZEON1EV/IGlnrmeISSTRcq5rUIWfwHRGwVFW/qQcew9BHieE="
)

# ============ 配置键 ============
CONF_USER_NO = "user_no"          # 水费户号
CONF_SCAN_INTERVAL = "scan_interval"  # 刷新间隔（小时）
CONF_NAME = "name"
CONF_TWO_DAY_SMOOTH = "two_day_smooth"  # 两天一上传的用水量摊平开关

DEFAULT_NAME = "太仓水务"
DEFAULT_SCAN_INTERVAL_HOURS = 24  # 日用水数据两天更新一次，24h 刷新足够

# ============ 阶梯水价（用户实账单确认，按自然年累计，单位：吨 / 元每吨）============
# 1 m³ 水 ≈ 1 吨，卡片 electricity-info-card 的水费单位固定显示为 t。
WATER_TIER1_MAX = 216          # 第一档上限（吨）
WATER_TIER1_PRICE = 2.91       # 第一档水价（元/吨）
WATER_TIER2_MAX = 300          # 第二档上限，同时是第三档起始量（吨）
WATER_TIER2_PRICE = 3.71       # 第二档水价（元/吨）
WATER_TIER3_PRICE = 6.11       # 第三档水价（元/吨）
WATER_BILLING_CYCLE = "1.1-12.31"
WATER_USAGE_UNIT = "t"         # 卡片/账单口径：吨
WATER_PRICE_UNIT = "元/t"      # 卡片/账单口径：元每吨

# 双月账期垃圾处理费 8 元（4 元/月），账单 chargeAmt 中已包含，不在卡片中重复计算。
WATER_GARBAGE_FEE_PER_CYCLE = 8.0

# ============ 业务方法名 ============
METHOD_ACCOUNT = "CXQF"          # 用户基础信息/余额
METHOD_BILLS = "CXZDJL"          # 账单记录
METHOD_PAYMENTS = "CXJFJL2FY"    # 缴费记录
METHOD_MONTHLY_USAGE = "CXSFSL"  # 水费水量（按月）
METHOD_DAILY_USAGE = "CXYCSFSL"  # 日用水（远传表）
METHOD_NOTICE = "HQGGXX"         # 公告

METHOD_MEMO = {
    METHOD_ACCOUNT: "获取用户基础信息",
    METHOD_BILLS: "获取账单记录",
    METHOD_PAYMENTS: "获取缴费记录",
    METHOD_MONTHLY_USAGE: "获取水费水量",
    METHOD_DAILY_USAGE: "获取水费水量",
    METHOD_NOTICE: "获取温馨提示及公告信息",
}

# ============ 传感器定义 ============
# unit: None=无单位; "CNY"=元; "m³"=立方米
# device_class: monetary / water / timestamp / None
# state_class: total / total_increasing / None
SENSOR_TYPES = {
    # --- 供 electricity-info-card 使用的聚合辅助实体（卡片首选）---
    # state = 应付/欠费金额；attributes 输出 date/daylist/monthlist/yearlist。
    "aux_info": {
        "name": "辅助信息（用电卡片）", "unit": "CNY", "icon": "mdi:chart-line",
        "device_class": "monetary", "state_class": None,
    },

    # --- 账户与余额 (CXQF) ---
    "account_balance": {
        "name": "账户余额", "unit": "CNY", "icon": "mdi:wallet",
        "device_class": "monetary", "state_class": None,
    },
    "payable_amount": {
        "name": "应付金额", "unit": "CNY", "icon": "mdi:cash-clock",
        "device_class": "monetary", "state_class": None,
    },
    "total_arrears": {
        "name": "总欠费", "unit": "CNY", "icon": "mdi:cash-alert",
        "device_class": "monetary", "state_class": None,
    },
    "total_late_fee": {
        "name": "滞纳金", "unit": "CNY", "icon": "mdi:alert-circle-outline",
        "device_class": "monetary", "state_class": None,
    },
    "arrears_count": {
        "name": "欠费笔数", "unit": None, "icon": "mdi:numeric",
        "device_class": None, "state_class": None,
    },
    "user_name": {"name": "户名", "unit": None, "icon": "mdi:account", "device_class": None, "state_class": None},
    "user_address": {"name": "用水地址", "unit": None, "icon": "mdi:home-map-marker", "device_class": None, "state_class": None},
    "can_pay": {"name": "是否可缴费", "unit": None, "icon": "mdi:check-circle-outline", "device_class": None, "state_class": None},

    # --- 阶梯水价（固定值，直接可见；同样的数据也写入 aux_info 的「计费标准」属性）---
    # 顺序按“价格、上限”成对排列，便于在设备页连续查看：
    # 一阶梯价格 / 一阶梯上限 / 二阶梯价格 / 二阶梯上限 / 三阶梯价格
    "tier1_price": {
        "name": "一阶梯价格", "unit": "元/t", "icon": "mdi:currency-cny",
        "device_class": None, "state_class": None,
    },
    "tier1_max": {
        "name": "一阶梯上限", "unit": "t", "icon": "mdi:numeric-1-circle-outline",
        "device_class": None, "state_class": None,
    },
    "tier2_price": {
        "name": "二阶梯价格", "unit": "元/t", "icon": "mdi:currency-cny",
        "device_class": None, "state_class": None,
    },
    "tier2_max": {
        "name": "二阶梯上限", "unit": "t", "icon": "mdi:numeric-2-circle-outline",
        "device_class": None, "state_class": None,
    },
    "tier3_price": {
        "name": "三阶梯价格", "unit": "元/t", "icon": "mdi:currency-cny",
        "device_class": None, "state_class": None,
    },
    "billing_cycle": {
        "name": "阶梯计费周期", "unit": None, "icon": "mdi:calendar-range",
        "device_class": None, "state_class": None,
    },

    # --- 账单 (CXZDJL) ---
    "latest_bill_amount": {
        "name": "最近账单金额", "unit": "CNY", "icon": "mdi:receipt",
        "device_class": "monetary", "state_class": None,
    },
    "latest_bill_usage": {
        "name": "最近账单用水量", "unit": "m³", "icon": "mdi:water",
        "device_class": "water", "state_class": None,
    },
    "latest_bill_month": {"name": "最近账单月份", "unit": None, "icon": "mdi:calendar-month", "device_class": None, "state_class": None},
    "latest_bill_paid": {"name": "最近账单已缴", "unit": None, "icon": "mdi:check-decagram", "device_class": None, "state_class": None},

    # --- 缴费记录 (CXJFJL2FY) ---
    "latest_payment_amount": {
        "name": "最近缴费金额", "unit": "CNY", "icon": "mdi:cash-multiple",
        "device_class": "monetary", "state_class": None,
    },
    "latest_payment_time": {"name": "最近缴费时间", "unit": None, "icon": "mdi:clock-outline", "device_class": "timestamp", "state_class": None},
    "latest_payment_method": {"name": "最近缴费方式", "unit": None, "icon": "mdi:credit-card", "device_class": None, "state_class": None},
    "year_payment_count": {"name": "年度缴费次数", "unit": None, "icon": "mdi:counter", "device_class": None, "state_class": None},
    "year_payment_total": {
        "name": "年度缴费总额", "unit": "CNY", "icon": "mdi:cash-multiple",
        "device_class": "monetary", "state_class": None,
    },

    # --- 用水量 (CXSFSL / CXYCSFSL) ---
    "current_usage": {
        "name": "本期用水量", "unit": "m³", "icon": "mdi:water",
        "device_class": "water", "state_class": None,
    },
    "current_charge": {
        "name": "本期水费", "unit": "CNY", "icon": "mdi:currency-cny",
        "device_class": "monetary", "state_class": None,
    },
    "meter_reading": {
        "name": "水表读数", "unit": "m³", "icon": "mdi:gauge",
        "device_class": "water", "state_class": "total_increasing",
    },
    "year_usage_total": {
        "name": "年度累计用水量", "unit": "m³", "icon": "mdi:sigma",
        "device_class": "water", "state_class": "total_increasing",
    },
    # 远传表数据滞后 1~2 天。显示名由 sensor.py 按数据实际日期动态生成
    # （如「2026-12-01 用水量」），不再写死「昨日/前日」。
    # entity_id 与取值逻辑（series[-1] / series[-2]）均不变。
    "today_usage": {
        "name": "用水量（最近一日）", "unit": "m³", "icon": "mdi:water-drop",
        "device_class": "water", "state_class": None,
    },
    "yesterday_usage": {
        "name": "用水量（前一日）", "unit": "m³", "icon": "mdi:water-drop",
        "device_class": "water", "state_class": None,
    },

    # --- 费用统计（能源面板）---
    "water_energy_dashboard": {
        "name": "能源面板用水量", "unit": "m³", "icon": "mdi:water",
        "device_class": "water", "state_class": "total_increasing",
        "entity_registry_enabled_default": True,
    },

    # --- 状态 ---
    "last_update": {"name": "数据更新时间", "unit": None, "icon": "mdi:clock-digital", "device_class": "timestamp", "state_class": None},
    "data_source": {"name": "数据状态", "unit": None, "icon": "mdi:information-outline", "device_class": None, "state_class": None},

}
