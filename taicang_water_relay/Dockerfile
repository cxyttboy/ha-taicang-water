FROM node:22-alpine

WORKDIR /app
COPY server.js /app/server.js
COPY run.sh /run.sh
RUN chmod +x /run.sh && mkdir -p /data

ENV TZ=Asia/Shanghai \
    RELAY_LOG_FILE=/data/relay.log

EXPOSE 8787
CMD ["/run.sh"]
