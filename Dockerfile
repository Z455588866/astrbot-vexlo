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

# 兼容性补丁：部分智谱模型（如 glm-4-flash）不识别 OpenAI 分段 content 数组，
# 会把纯文本分段当成空内容导致答非所问。发送前把「全为 text 分段」的消息合并为纯字符串。
RUN python3 - <<'PY'
p = '/AstrBot/astrbot/core/provider/sources/openai_source.py'
s = open(p, encoding='utf-8').read()
old = '    def _finally_convert_payload(self, payloads: dict) -> None:\n        """Finally convert the payload. Such as think part conversion, tool inject."""\n'
new = old + '''        for _m in payloads.get("messages", []):
            _c = _m.get("content")
            if (
                isinstance(_c, list)
                and _c
                and all(isinstance(_p, dict) and _p.get("type") == "text" for _p in _c)
            ):
                _m["content"] = "\\n".join(str(_p.get("text", "")) for _p in _c)
'''
assert old in s, 'patch anchor not found'
open(p, 'w', encoding='utf-8').write(s.replace(old, new, 1))
print('[patch] text-only content parts flatten enabled')
PY
