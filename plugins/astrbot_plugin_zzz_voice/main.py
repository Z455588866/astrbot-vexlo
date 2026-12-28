"""异步语音：文字先发，语音后台合成后补发。"""
import asyncio

from astrbot.api import logger
from astrbot.api.event import filter
from astrbot.api.message_components import Plain, Record
from astrbot.api.star import Context, Star
from astrbot.core.message.message_event_result import MessageChain


class ZzzVoice(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context, config)

    @filter.on_decorating_result()
    async def on_decorating(self, event) -> None:
        result = event.get_result()
        if result is None or not result.chain:
            return
        if not result.is_llm_result():
            return
        text = "".join(c.text for c in result.chain if isinstance(c, Plain)).strip()
        if len(text) < 2:
            return
        # 错误提示不要念出来（避免把 429/异常信息合成语音）
        if any(
            marker in text
            for marker in (
                "LLM 响应错误",
                "All chat models failed",
                "Error code",
                "Traceback",
                "发生错误",
            )
        ):
            return
        asyncio.create_task(self._speak_later(event, text))

    async def _speak_later(self, event, text: str) -> None:
        try:
            await asyncio.sleep(0.5)  # 等文字消息先发出去
            tts = await self.context.get_using_tts_provider_async(
                event.unified_msg_origin
            )
            if not tts:
                logger.warning("[zzz_voice] 没有可用的 TTS provider")
                return
            audio = await tts.get_audio(text)
            if not audio:
                logger.warning("[zzz_voice] TTS 未返回音频")
                return
            await event.send(MessageChain([Record(file=audio, url=audio)]))
            logger.info("[zzz_voice] 已补发语音: %s", audio)
        except Exception as e:
            logger.warning("[zzz_voice] 异步语音发送失败: %s", e)
