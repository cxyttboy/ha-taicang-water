# 太仓水务 Home Assistant 集成

> 参照 [ha-crcgas](https://github.com/C3H3-AI/ha-crcgas) 的架构，为**太仓市水务集团**网上营业厅打造的 Home Assistant 集成。
> 直接查询水务服务器，把水费、余额、用水量等数据接入 HA，**无需微信、无需浏览器、无需 Excel 中转**。

## 功能

- 账户余额、应付金额、总欠费、滞纳金、欠费笔数
- 户名、用水地址、是否可缴费
- 最近账单金额 / 用水量 / 月份 / 是否已缴
- 最近缴费金额 / 时间 / 方式，年度缴费次数与总额
- 本期用水量 / 水费、年度累计用水量
- 最近两日用水量（按接口实际日期动态命名，如「2026-12-01 用水量」）、水表读数（远传表用户）
- 提供 `能源面板用水量` 传感器，可直接加入 HA 能源面板做用水趋势统计
- **辅助信息实体**：可对接 `electricity-info-card` 等自定义卡片，展示日/月/年用水与缴费记录
- **隔日上传摊平**：把两天一上传的合计用量还原到每一天（默认关闭；逐日上传的水表无需开启）

## 安装

### 方式一：HACS（推荐）

1. HACS → 集成 → 右上角「⋮」→ 自定义存储库
2. 输入本仓库地址：`https://github.com/cxyttboy/ha-taicang-water`
3. 类别选 **Integration**，添加
4. 搜索「太仓水务」→ 下载 → 重启 Home Assistant
5. 设置 → 设备与服务 → 添加集成 → 搜索「太仓水务」

### 方式二：手动安装

1. 下载本仓库，把 `custom_components/taicang_water/` 整个文件夹复制到 HA 配置目录下的 `custom_components/`
2. 重启 Home Assistant
3. 设置 → 设备与服务 → 添加集成 → 搜索「太仓水务」

## 配置

只需填一个参数：**水费户号**。

- 获取方式：微信搜索并关注公众号「**太仓市水务集团**」→ 底部菜单进入**网上营业厅** → **用户管理** 中查看户号（10 位数字，如 `0510xxxxxx`）。
- 集成会用该户号直接调用水务接口验证；若你的网络环境访问受限，可勾选「跳过连接验证」先保存，之后由传感器定时重试。
- **网关地址**：默认官方直连 `https://www.tcwt.net`。若添加时提示「无法连接到水务服务器」且诊断信息为 `HTTP 403`（雷池 WAF 拦截页），说明 HA 主机的 Python/OpenSSL TLS 指纹被拦，直连无法解决——需要按下方「[WAF 403 解决：中继代理](#waf-403-解决中继代理)」配置一个中继。
- 刷新间隔默认 **24 小时**，可在配置里改（1–168 小时）。账单是**双月出账**（2/4/6/8/10/12 月），不需要高频刷新。
- **隔日上传摊平**：默认关闭。当前水务接口已逐日返回用量，无需均摊；若你的水表仍是两天上报一次（出现 `2,0,2,0` 锯齿），在集成「配置」里开启即可。

## 隔日上传摊平（重要）

太仓水务的远传水表**每两天上报一次**：上传日写入「前一日 + 当日」的两天合计，中间日为 `0`。
例如真实每天用水 1 吨，接口返回的日序列是 `2, 0, 2, 0, ...`，直接用会出现「前天 2、昨天 0、今天 2」的锯齿。

摊平开关默认关闭（接口已逐日上传）。若你的水表确实是隔日上报，开启后集成会：

- 把每个上传日的合计与其**前一日**配对，均摊到两天（`2,0,2` → `1,1,1`）；
- 序列首日折半（另一半落在窗口之外）；
- 最近两日的用水量传感器与辅助信息卡片的日序列都使用摊平后的值；传感器名称直接显示该条数据对应的日期；
- 原始值保留在辅助信息实体的 `daily_raw` 属性中，便于核对。

> 注意：摊平只作用于**日维度**。月用量、年用量、账单金额等来自独立接口，不受影响。
> 若你的水表实际是逐日上传（序列中没有 0 值），集成会自动跳过摊平，不会误改数据。

## 对接 electricity-info-card

打开卡片演示前，先确认已安装 `electricity-info-card`（放在 HA 的 `www` 目录并在仪表板资源中注册）。
集成新增的 `sensor.taicang_water_<户号后4位>_aux_info` 实体可直接作为卡片的数据源：

```yaml
type: custom:electricity-info-card
theme: light
name: 太仓水费
multiclass:
  "1":
    utility_type: water
    info: 悦章水费
    entity: sensor.taicang_water_1234_aux_info    # 换成你 HA 里的实际实体 ID
    jiaofei_entity: >-
      sensor.taicang_water_1234_aux_info,[node:jiaofei,date:date,pay_amount:pay_amount,pay_mode:pay_mode]
    hide: time-distribution-bar,pie-chart-section
```

> `hide` 必须是逗号分隔的字符串，不能写成 YAML 列表。
> 卡片 v4 要求 `utility_type` / `entity` / `jiaofei_entity` / `hide` 写在 `multiclass` 子项下。

字段映射：

| 卡片字段 | 水务数据来源 |
|---|---|
| `dayEleNum` / `dayNPq` | 日用水 `yssl`（已按隔日上传摊平） |
| `dayEleCost` | 日用水 × 一档水价 2.91 元/吨估算（垃圾费只在双月账单中计，不摊到日费用） |
| `monthEleNum` / `monthNPq` | 月度用水量 `water` |
| `monthEleCost` | 月度水费 `chargeAmt` |
| `yearEleNum` / `yearEleCost` | 按月聚合 |
| `jiaofei` / `paylist` | 缴费记录（`paidment` / `pdatetime` / `manageName`） |

水务没有峰谷分时，全部用量归入 NPq（平），其余时段为 0。
卡片 water 类型的用量单位固定为 `t`（吨，1 m³ ≈ 1 吨），价格单位为 `元/t`。

**阶梯水价已内置在集成中**（按自然年累计）：

| 档位 | 年累计用水量 | 单价 |
|---|---|---|
| 一档 | 0–216 吨 | 2.91 元/吨 |
| 二档 | 216–300 吨 | 3.71 元/吨 |
| 三档 | 300 吨以上 | 6.11 元/吨 |

集成在 `aux_info` 实体上输出 `计费标准` / `tier_config` 属性，卡片会自动读取。
因此**卡片 YAML 里不要再写 `tier1_max` / `tier1_price` 等参数**，否则卡片会优先用 YAML 值而忽略集成属性。
双月账期垃圾处理费 8 元（4 元/月×2）已包含在接口账单金额 `chargeAmt` 中，不重复计算。

**日期字段兼容**：源码中没有真实抓包样例，日期/月份字段名做了多候选兼容（`rq`、`date`、`day`、`recMonth`、`month` 等），找不到时会扫描全部字符串值匹配日期格式。若部署后 `daylist` / `monthlist` 为空，请查看 `aux_info` 实体的 `raw_keys.daily` 与 `raw_keys.monthly` 属性并反馈真实字段名。

## WAF 403 解决：中继代理

太仓水务官网部署了**雷池 SafeLine WAF**，会按 TLS 指纹拦截客户端。实测：

- Node.js 请求 → HTTP 200（正常）
- Python / aiohttp（HA 所用）请求 → HTTP **403**（返回带 `/.safeli...` 的拦截页）

这与户号、UA 无关，是 Python 的 TLS 指纹特征导致，**改代码或换 UA 都无法绕过**。解决办法是让请求从 Node.js 环境出去：

中继可以部署在 **Home Assistant 本机（加载项）** 或 **NAS / 服务器（Docker）**，二选一即可。集成侧始终只填一个「网关地址」，不绑定部署方式。

### 方式一：HA 加载项（推荐，直接跑在 HA 上）

1. HA → 设置 → 加载项 → 右上角「⋮」→ 存储库 → 添加 `https://github.com/cxyttboy/ha-taicang-water`
2. 安装「太仓水务中继」，在「配置」页把容器端口 `8787/tcp` 映射到宿主机端口（建议 `8788`）
3. 启动后日志出现「太仓水务中继代理已启动」即正常
4. 集成的网关地址填 `http://<HA主机IP>:8788`

详细见 [`taicang_water_relay/README.md`](taicang_water_relay/README.md)。加载项由 Supervisor 在 HA 本机构建，首次安装需下载 Node 基础镜像。

### 方式二：Docker 部署在 NAS / 服务器（如 fnOS）

完整步骤见 [`relay/README.md`](relay/README.md)。

fnOS 上：把 `relay/server.js` 和 `relay/docker-compose.yml` 放进同一文件夹，在 Docker → Compose 里新建项目指向它，或 SSH 执行：

```bash
docker compose up -d
```

Windows 上：双击 `relay/启动中继.bat`（需 Node.js 18+，无需安装依赖）。

### 在集成里填网关地址

查中继主机的局域网 IP（如 `192.168.1.10`），确保 HA 主机能访问它的 8788 端口，然后在集成配置里把 **网关地址** 填为 `http://192.168.1.10:8788`：

- 新安装：添加集成时直接填写；
- 已安装：集成 → **配置** → 修改网关地址 → 保存（自动重载生效）。

查看日志（加载项日志 / `logs/relay.log` / `docker logs tcwt-relay`），出现 `上游HTTP 200` 即正常。

> 若中继主机的出口 IP 本身也被 WAF 拦（日志显示上游 403），换一台能正常打开营业厅的主机或网络出口再试。中继需常开，别用会休眠的 Windows 电脑长期跑。

## 传感器清单

| 实体 | 数据来源 | 单位 |
|---|---|---|
| 账户余额 / 应付金额 / 总欠费 / 滞纳金 | CXQF | ¥ |
| 欠费笔数 / 户名 / 用水地址 / 是否可缴费 | CXQF | — |
| 最近账单金额 / 用水量 / 月份 / 是否已缴 | CXZDJL | ¥ / m³ |
| 最近缴费金额 / 时间 / 方式 | CXJFJL2FY | ¥ / 时间 |
| 年度缴费次数 / 总额 | CXJFJL2FY | — / ¥ |
| 本期用水量 / 水费 | CXSFSL | m³ / ¥ |
| 年度累计用水量 / 水表读数 | CXSFSL / CXYCSFSL | m³ |
| 最近两日用水量（已摊平，按实际日期命名） | CXYCSFSL | m³ |
| 能源面板用水量 | CXYCSFSL / CXSFSL | m³ |
| 辅助信息（用电卡片） | 聚合 | ¥ |
| 数据更新时间 / 数据状态 | — | — |

## 能源面板

「能源面板用水量」传感器带 `total_increasing` 状态类和 `water` 设备类，可在：
**设置 → 仪表板 → 能源 → 水 → 添加用水量统计** 中选择它。

## 工作原理

太仓水务营业厅是一个 Vue H5 页面，所有业务走**单一加密网关**：

```
POST https://www.tcwt.net/wechat_interface/wechat/interface
Content-Type: application/x-www-form-urlencoded
body: requestJsonStr={"data":"<AES密文>","key":"<RSA加密的密钥>"}
```

- 请求：业务 JSON 用 **AES-128-ECB/PKCS7** 加密，密钥用 **RSA-2048** 公钥加密。
- 返回：服务端用独立 AES 密钥加密响应，密钥同样用 RSA 公钥加密；集成用内置私钥解开。
- RSA 密钥对来自营业厅前端 JS 的硬编码常量（属网站公开材料，**不是你的个人隐私**），内置于集成中，无需你提供。
- 业务通过 `head.accessName` 区分（如 `CXQF`=余额、`CXSFSL`=月度用水）。
- 接口**无状态**：只凭户号即可查询，不需要 Cookie / Token / 微信授权。

## 隐私与安全

- 集成只保存你的**户号**（用于配置），不会上传任何数据到第三方。
- 所有请求直接发往 `www.tcwt.net`（太仓水务官方服务器）。
- 请在自己家网络中运行 HA；若 HA 服务器在境外或被 WAF 拦截，可能无法访问水务接口。
- 这是**逆向的非公开接口**：若水务网站改版或调整加密方式，集成可能需要更新。

## 故障排查

- **传感器全部 unavailable**：检查 HA 能否访问 `https://www.tcwt.net`；查看 HA 日志中 `custom_components.taicang_water` 的报错。
- **提示「数据状态：部分失败」**：部分接口临时不可用，不影响其他数据，集成会在下个刷新周期重试。
- **日用水出现 2/0/2 锯齿**：确认集成配置里「隔日上传摊平」已开启；实体 `daily_raw` 属性可查看原始值与摊平值对照。
- **配置时提示「无法连接到水务服务器」**：
  - 看界面上的「诊断信息」：`HTTP 403` + `/.safeli...` 即雷池 WAF 拦截（Python TLS 指纹问题），按「[WAF 403 解决：中继代理](#waf-403-解决中继代理)」配置中继；`网络请求失败/timeout` 则是 HA 到该主机的网络不通。
  - 勾选「跳过连接验证」只能让集成先装上，拿不到数据，不能解决 403。

## 版本

- 1.2.6：修正 daylist 为真正的降序（卡片取第一条有效数据即最近一天）。
- 1.2.5：`aux_info` 的 state 改为应付/欠费金额（水费不预交），daylist 输出最近 30 天降序并按 2.91 元/吨计日费用，补 `剩余天数` 属性，重排传感器顺序。
- 1.2.4：新增独立阶梯价实体（一档/二档上限、三档价格、计费周期），在集成设备页直接可见；阶梯数据仍同步写入 `aux_info` 的 `计费标准` 属性供卡片读取。
- 1.2.3：内置阶梯水价（216/300 吨，2.91/3.71/6.11 元/吨）并通过 `计费标准` 属性输出；最近两日用水量按实际日期动态命名；补回 timestamp 时区修复。
- 1.2.2：兼容 `electricity-info-card` v4 的 `usage` / `amount` / `day` 标准字段。
- 1.2.1：远传表显示名称整体前移一日，避免「今日」误读。

## 致谢

架构参考 [C3H3-AI/ha-crcgas](https://github.com/C3H3-AI/ha-crcgas)。

## 许可证

MIT
