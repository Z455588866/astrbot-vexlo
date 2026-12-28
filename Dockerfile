FROM soulter/astrbot:latest

ENV TZ=Asia/Shanghai

# 移除内置英文技能包（documents/pdf/spreadsheets/skill-creator）：
# 其 <skills_instructions> 英文说明会干扰小模型导致答非所问，故整体移除
RUN rm -rf /AstrBot/astrbot/builtin_stars/astrbot/skills

COPY plugins/ /AstrBot/data/plugins/
COPY t2i_templates/ /AstrBot/data/t2i_templates/
COPY embed_server.py /vexlo_embed_server.py
COPY entrypoint.sh /vexlo_entrypoint.sh
RUN chmod +x /vexlo_entrypoint.sh /vexlo_embed_server.py

EXPOSE 6185 6199

ENTRYPOINT ["/bin/bash", "/vexlo_entrypoint.sh"]
