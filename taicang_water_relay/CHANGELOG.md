# 变更记录

## 1.0.0

- 首个版本：把太仓水务 Node.js 中继代理做成 Home Assistant 加载项
- 容器内端口 8787，宿主机端口由用户在配置页映射
- 日志写入 `/data/relay.log` 并输出到控制台
- 支持 aarch64 / amd64 / armv7，由 Supervisor 在本机构建
