# 太仓水务中继代理

## 为什么需要它

Home Assistant 集成用 Python 的 aiohttp 直连水务接口时，会被水务网站的**雷池 WAF 拦截（HTTP 403）**。这是 Python/OpenSSL 的 TLS 指纹特征导致的，与户号、UA 无关；实测 Node.js 的 fetch 可以正常通过。

本目录提供一个极简的 Node.js 转发服务：HA 把请求发给它，它用 Node 转发到水务官网并把结果返回。**中继需要 7×24 常开**，所以推荐部署在 NAS（fnOS）上。

---

## 方案一：部署到 fnOS（推荐，常开）

前提：fnOS 已安装「Docker」应用（fnOS 应用中心可装）。你无需在 NAS 上手动装 Node——Docker 镜像里自带。

### 1. 准备文件

在 fnOS 的某个共享文件夹（例如 `/vol1/1000/docker/tcwt-relay`）里放入本目录的两个文件：

- `server.js`
- `docker-compose.yml`

### 2. 启动容器（二选一）

**方式 A：fnOS 图形界面（Docker → Compose/项目）**

1. 打开 fnOS → **Docker** → **Compose**（或「项目」）→ **新建项目**
2. 项目名称填 `tcwt-relay`，路径选上一步放文件的文件夹
3. 把 `docker-compose.yml` 的内容粘贴进去 → 勾选立即启动 → 完成

**方式 B：SSH 命令行**

```bash
cd /vol1/1000/docker/tcwt-relay
docker compose up -d
```

镜像 `node:22-alpine` 会自动拉取（约 50MB）。容器设置 `restart: unless-stopped`，NAS 重启后会自动运行。

### 3. 验证

```bash
docker logs tcwt-relay
```

看到 `太仓水务中继代理已启动，监听 0.0.0.0:8788` 即成功。日志同时写到文件夹里的 `logs/relay.log`。

浏览器访问 `http://<fnOS的IP>:8788/` 应返回 `Only POST is allowed`，说明端口可达。

---

## 方案二：Windows 临时部署

双击 `启动中继.bat`，或在终端执行 `node server.js 8787`。看到启动日志即可（Windows 本地默认 8787；fnOS Docker 部署用 8788）。

> bat 文件是纯英文 + CRLF 格式，避免 Windows 命令行中文乱码。若你此前运行过旧版出现乱码提示，用本版覆盖即可。

---

## HA 集成里配置网关地址

中继跑起来后，在 HA 里把集成的**网关地址**指向它：

- 地址格式：`http://<fnOS的IP>:8788`
- 新安装：添加集成时直接填
- 已安装：集成 →「配置」→ 网关地址改成上面地址 → 保存（自动重载）

留空或保持默认 `https://www.tcwt.net` 会走官方直连，仍会被 403。

---

## 常见问题

- **HA 仍报 403**：确认网关地址填的是 `http://<fnOS的IP>:8788`，不是官方地址；确认 HA 主机能访问 fnOS 的 8788 端口。
- **日志显示上游 HTTP 403**：说明连 Node 的出口 IP 也被 WAF 拦了（换网络出口或稍后重试）。若只是偶发，重启容器即可。
- **容器起不来 / 端口被占用**：改 `docker-compose.yml` 里的端口映射（如 `9999:8788`），HA 网关地址相应改为 `http://IP:9999`。
- **日志看不到**：确认 `logs` 目录有写权限；或执行 `docker logs tcwt-relay` 直接看容器输出。

## 安全说明

- 中继只把 HA 发来的加密请求体原样转发给水务官网，不解密、不存储户号或账单数据。
- 日志仅记录时间、字节数和 HTTP 状态，不含敏感内容。
- 建议只在家庭局域网内使用，不要把 8788 端口映射到公网。
