"""保障用户 @ 后面的文字完整进入模型提示词。"""
from astrbot.api import logger
from astrbot.api.event import filter
from astrbot.api.message_components import Plain
from astrbot.api.star import Context, Star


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
        logger.info(
            "[zzz_fix] prompt=%r message_str=%r chain=%r",
            req.prompt,
            event.message_str,
            chain_text,
        )
        if not chain_text:
            return
        # 文字已在提示词里就不动；不在就补进去
        if chain_text in prompt:
            return
        req.prompt = (
            (chain_text + "\n" + prompt) if prompt else chain_text
        )
        logger.info("[zzz_fix] 已补入用户文字, 新prompt=%r", req.prompt)
