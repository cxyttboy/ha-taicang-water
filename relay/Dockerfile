FROM node:22-alpine
WORKDIR /app
COPY server.js /app/server.js
ENV RELAY_LOG_FILE=/app/logs/relay.log TZ=Asia/Shanghai
EXPOSE 8787
CMD ["node", "/app/server.js", "8787"]
