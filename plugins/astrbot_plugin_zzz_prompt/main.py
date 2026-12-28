"""保障用户 @ 后面的文字完整进入模型提示词，并强化主人称呼。"""
from astrbot.api import logger
from astrbot.api.event import filter
from astrbot.api.message_components import Plain
from astrbot.api.star import Context, Star

MASTER_ID = "80F979355B480F790096B14A693BD861"


class ZzzPromptFix(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context, config)

    @filter.on_llm_request()
    async def fix_prompt(self, event, req) -> None:
        chain_text = "".join(
            c.text
            for c in (event.message_obj.message or [])
            if isinstance(c, Plain) and c.text
        ).strip()
        prompt = (req.prompt or "").strip()
        sender_id = str(event.get_sender_id() or "")
        is_master = sender_id == MASTER_ID
        logger.info(
            "[zzz_fix] sender_tail=%s master=%s prompt=%r message_str=%r chain=%r",
            sender_id[-4:],
            is_master,
            req.prompt,
            event.message_str,
            chain_text,
        )
        if chain_text:
            norm = chain_text.lstrip("/")
            already = chain_text in prompt or (norm and norm in prompt)
            if not already:
                req.prompt = (chain_text + "\n" + prompt) if prompt else chain_text
                logger.info("[zzz_fix] 已补入用户文字, 新prompt=%r", req.prompt)
        # glm-4-flash 对长串 openid 匹配不稳定，这里直接告诉它当前发送者是不是主人
        if is_master:
            hint = "【身份确认】当前发消息的人就是你的主人 Zzz。回复必须称呼他为「主人」，不要叫哥哥、姐姐等其他称呼。"
        else:
            hint = "【身份确认】当前发消息的人不是你的主人，禁止称呼「主人」，用「你」或对方昵称。"
        req.prompt = hint + "\n" + (req.prompt or "")
