#!/bin/sh
set -e

echo "太仓水务中继启动，监听 0.0.0.0:8787"
echo "日志: ${RELAY_LOG_FILE:-/data/relay.log}"
exec node /app/server.js 8787
