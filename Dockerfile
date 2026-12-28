FROM soulter/astrbot:latest

ENV TZ=Asia/Shanghai

# 群管插件（QQ 官方：禁言/解禁/踢人/违禁词/入群审批/LLM 工具）
RUN git clone --depth 1 https://github.com/yun474/astrbot_plugin_qq_group_admin.git /AstrBot/data/plugins/astrbot_plugin_qq_group_admin \
    && (python -m pip install --no-cache-dir -r /AstrBot/data/plugins/astrbot_plugin_qq_group_admin/requirements.txt || true)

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
