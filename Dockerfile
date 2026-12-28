FROM soulter/astrbot:latest

ENV TZ=Asia/Shanghai

COPY entrypoint.sh /vexlo_entrypoint.sh
RUN chmod +x /vexlo_entrypoint.sh

EXPOSE 6185 6199

ENTRYPOINT ["/usr/bin/tini", "-s", "--", "/bin/bash", "/vexlo_entrypoint.sh"]
