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

# 诊断补丁：记录 QQ 群富媒体（图片）上传结果与发送接口返回值，用于定位「大群图片不显示」。
RUN python3 - <<'PY'
p = '/AstrBot/astrbot/core/platform/sources/qqofficial/qqofficial_message_event.py'
s = open(p, encoding='utf-8').read()

anchor_upload = '''        if not isinstance(result, dict):
            raise RuntimeError(
                f"Failed to upload image, response is not dict: {result}"
            )

        return Media(
            file_uuid=result["file_uuid"],
            file_info=result["file_info"],
            ttl=result.get("ttl", 0),
        )'''
repl_upload = '''        if not isinstance(result, dict):
            raise RuntimeError(
                f"Failed to upload image, response is not dict: {result}"
            )

        logger.info(
            "[QQOfficial][diag] upload image ok uuid=%s ttl=%s b64len=%s",
            result.get("file_uuid"),
            result.get("ttl"),
            len(image_base64),
        )
        return Media(
            file_uuid=result["file_uuid"],
            file_info=result["file_info"],
            ttl=result.get("ttl", 0),
        )'''
assert s.count(anchor_upload) == 1, 'upload anchor not found'
s = s.replace(anchor_upload, repl_upload, 1)

anchor_send = '''                ret = await self._send_with_markdown_fallback(
                    send_func=lambda retry_payload: self.bot.api.post_group_message(
                        group_openid=source.group_openid,  # type: ignore
                        **retry_payload,
                    ),
                    payload=payload,
                    plain_text=plain_text,
                    stream=stream,
                )'''
repl_send = '''                logger.info(
                    "[QQOfficial][diag] group send msg_type=%s has_media=%s content=%r msg_seq=%s has_msg_id=%s",
                    payload.get("msg_type"),
                    bool(payload.get("media")),
                    payload.get("content"),
                    payload.get("msg_seq"),
                    bool(payload.get("msg_id")),
                )
                try:
                    ret = await self._send_with_markdown_fallback(
                        send_func=lambda retry_payload: self.bot.api.post_group_message(
                            group_openid=source.group_openid,  # type: ignore
                            **retry_payload,
                        ),
                        payload=payload,
                        plain_text=plain_text,
                        stream=stream,
                    )
                    logger.info("[QQOfficial][diag] group send ok ret=%s", ret)
                except Exception as _diag_err:
                    logger.error("[QQOfficial][diag] group send FAILED: %r", _diag_err)
                    raise'''
assert s.count(anchor_send) == 1, 'send anchor not found'
s = s.replace(anchor_send, repl_send, 1)

open(p, 'w', encoding='utf-8').write(s)
print('[patch] qq group media diagnostics enabled')
PY

# 诊断补丁：记录 QQ WebSocket 断开（含关闭码），便于判断机器人是否“掉线收不到消息”。
RUN python3 - <<'PY'
p = '/AstrBot/astrbot/core/platform/sources/qqofficial/qqofficial_platform_adapter.py'
s = open(p, encoding='utf-8').read()
old = '''    async def on_closed(self, close_status_code, close_msg):
        if self._client.is_shutting_down:'''
new = '''    async def on_closed(self, close_status_code, close_msg):
        logger.warning(
            "[QQOfficial][diag] websocket closed code=%s msg=%s",
            close_status_code,
            close_msg,
        )
        if self._client.is_shutting_down:'''
assert s.count(old) == 1, 'ws anchor not found'
s = s.replace(old, new, 1)
open(p, 'w', encoding='utf-8').write(s)
print('[patch] qq websocket close diagnostics enabled')
PY

# 诊断补丁：记录工具直发图片时消息链内容与 QQ 适配器解析结果。
RUN python3 - <<'PY'
p = '/AstrBot/astrbot/core/astr_agent_runtime/tool_executor.py'
s = open(p, encoding='utf-8').read()
old = '''                            if res := run_context.context.event.get_result():
                                if res.chain:
                                    try:
                                        await event.send('''
new = '''                            if res := run_context.context.event.get_result():
                                logger.info(
                                    "[diag] tool direct send chain=%s",
                                    [
                                        (type(c).__name__, str(getattr(c, "file", ""))[:90])
                                        for c in (res.chain or [])
                                    ],
                                )
                                if res.chain:
                                    try:
                                        await event.send('''
if s.count(old) == 1:
    s = s.replace(old, new, 1)
    open(p, 'w', encoding='utf-8').write(s)
    print('[patch] tool direct send diagnostics enabled')
else:
    print('[patch] WARN tool_executor anchor not found, skipped')

p2 = '/AstrBot/astrbot/core/platform/sources/qqofficial/qqofficial_message_event.py'
s2 = open(p2, encoding='utf-8').read()
old2 = '''        ) = await QQOfficialMessageEvent._parse_to_qqofficial(
            message_to_send,
            allow_at_everyone=isinstance(
                source, botpy.message.GroupMessage | botpy.message.Message
            )
            or (isinstance(source, Interaction) and source.scene in ("group", "guild")),
        )'''
new2 = old2 + '''
        logger.info(
            "[QQOfficial][diag] parsed plain=%r b64len=%s imgpath=%s comps=%s",
            plain_text,
            len(image_base64 or ""),
            image_path,
            [type(c).__name__ for c in message_to_send.chain],
        )'''
if s2.count(old2) == 1:
    s2 = s2.replace(old2, new2, 1)
    open(p2, 'w', encoding='utf-8').write(s2)
    print('[patch] parse diagnostics enabled')
else:
    print('[patch] WARN parse anchor not found, skipped')
PY
