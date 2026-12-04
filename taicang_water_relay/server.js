/**
 * 太仓水务 Home Assistant 中继代理（Node.js）
 *
 * 作用：HA 主机的 Python/aiohttp TLS 指纹会被水务网站的雷池 WAF 拦截（HTTP 403）。
 *       本服务跑在一台能正常访问的电脑上（如 Windows），用 Node 的 fetch 转发请求，
 *       Node 的 TLS 指纹可正常通过 WAF。HA 集成里把"网关地址"填成
 *       http://<本电脑局域网IP>:8787 即可。
 *
 * 依赖：仅 Node.js 18+ 内置模块，无需 npm install。
 * 启动：node server.js [端口]   默认端口 8787
 */

const http = require('http');
const fs = require('fs');
const path = require('path');

const PORT = parseInt(process.argv[2], 10) || 8787;
const TARGET = 'https://www.tcwt.net/wechat_interface/wechat/interface';
// 日志路径可用环境变量覆盖，方便 Docker 挂载到 NAS 目录持久化；默认脚本同目录
const LOG_FILE = process.env.RELAY_LOG_FILE || path.join(__dirname, 'relay.log');

function log(msg) {
  const line = `[${new Date().toISOString()}] ${msg}`;
  console.log(line);
  try {
    fs.appendFileSync(LOG_FILE, line + '\n');
  } catch (_) {
    /* 日志写入失败不影响服务 */
  }
}

const server = http.createServer(async (req, res) => {
  // 只接受 POST，路径不限（HA 会在网关地址后拼 /wechat_interface/wechat/interface）
  if (req.method !== 'POST') {
    res.writeHead(405, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Only POST is allowed');
    return;
  }

  // 收集请求体（form-urlencoded 的 requestJsonStr）
  const chunks = [];
  try {
    for await (const chunk of req) chunks.push(chunk);
  } catch (err) {
    res.writeHead(400, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Bad request body');
    return;
  }
  const body = Buffer.concat(chunks);

  log(`收到请求 ${req.method} ${req.url} (${body.length} bytes)`);

  const headers = {
    'Content-Type': 'application/x-www-form-urlencoded',
    'b': '1',
    'User-Agent':
      'Mozilla/5.0 (Linux; U; Android 13; zh-CN; SM-S9180 Build/TP1A) ' +
      'AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/110.0.0.0 ' +
      'Mobile Safari/537.36 MicroMessenger/8.0.47',
    'Origin': 'https://www.tcwt.net',
    'Referer': 'https://www.tcwt.net/wechat_public_page/',
    'Accept': '*/*',
  };

  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 30000);
    const upstream = await fetch(TARGET, {
      method: 'POST',
      headers,
      body,
      signal: controller.signal,
    });
    clearTimeout(timer);
    const text = await upstream.text();
    log(`转发成功 上游HTTP ${upstream.status} 响应 ${text.length} bytes`);

    res.writeHead(upstream.status, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(text);
  } catch (err) {
    log(`转发失败: ${err && err.message ? err.message : err}`);
    res.writeHead(502, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Relay error: ' + (err && err.message ? err.message : String(err)));
  }
});

server.listen(PORT, '0.0.0.0', () => {
  log(`太仓水务中继代理已启动，监听 0.0.0.0:${PORT}`);
  log(`HA 集成的"网关地址"应填: http://<本机局域网IP>:${PORT}`);
  log(`目标网关: ${TARGET}`);
});
