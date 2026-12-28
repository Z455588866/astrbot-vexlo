FROM soulter/astrbot:latest

ENV TZ=Asia/Shanghai

# 移除内置英文技能包（其 <skills_instructions> 英文说明会干扰回复）
RUN rm -rf /AstrBot/astrbot/builtin_stars/astrbot/skills

COPY plugins/ /AstrBot/data/plugins/
COPY embed_server.py /vexlo_embed_server.py
COPY entrypoint.sh /vexlo_entrypoint.sh
RUN chmod +x /vexlo_entrypoint.sh

EXPOSE 6185 6199

ENTRYPOINT ["/bin/bash", "/vexlo_entrypoint.sh"]
