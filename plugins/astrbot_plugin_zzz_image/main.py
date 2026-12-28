"""Zzz 小猫咪生图插件：智谱 cogview-3-flash 文生图。

- 指令：/生图 <描述>、/画图 <描述>、/image <描述>
- LLM 工具：generate_image(prompt) —— 自然语言直接让小猫咪画图
密钥取自 cmd_config.json 中的 zhipu 提供方或环境变量 ZHIPU_API_KEY，不写入仓库。
"""
import base64
import json
import os
import uuid

import httpx
from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star

CONFIG_PATH = "/AstrBot/data/cmd_config.json"
API_URL = "https://open.bigmodel.cn/api/paas/v4/images/generations"
MODEL = "cogview-3-flash"
OUT_DIR = "/AstrBot/data/plugin_data/astrbot_plugin_zzz_image"


def _load_key() -> str:
    key = os.environ.get("ZHIPU_API_KEY", "").strip()
    if key:
        return key
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            conf = json.load(f)
        for src in conf.get("provider_sources", []):
            if src.get("id") == "zhipu":
                k = src.get("key", [])
                if isinstance(k, list) and k:
                    return str(k[0])
                if isinstance(k, str):
                    return k
    except Exception as e:
        logger.warning(f"[zzz_image] 读取智谱密钥失败: {e}")
    return ""


class ZzzImagePlugin(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context, config)
        self.api_key = _load_key()
        os.makedirs(OUT_DIR, exist_ok=True)
        logger.info(
            "[zzz_image] 初始化完成, key=%s, model=%s",
            "已加载" if self.api_key else "缺失",
            MODEL,
        )

    async def generate(self, prompt: str) -> str:
        """返回生成的本地图片路径"""
        if not self.api_key:
            self.api_key = _load_key()
        if not self.api_key:
            raise RuntimeError("没有找到智谱 API Key，请检查配置")
        prompt = (prompt or "").strip()
        if not prompt:
            raise RuntimeError("请告诉我想画什么呀～")

        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                API_URL,
                headers={"Authorization": "Bearer " + self.api_key},
                json={"model": MODEL, "prompt": prompt},
            )
            if resp.status_code != 200:
                raise RuntimeError(f"生图接口返回 {resp.status_code}: {resp.text[:200]}")
            data = resp.json()
            item = (data.get("data") or [{}])[0]
            url = item.get("url")
            path = os.path.join(OUT_DIR, f"zzz_{uuid.uuid4().hex[:12]}.png")
            if url:
                img = await client.get(url)
                img.raise_for_status()
                with open(path, "wb") as f:
                    f.write(img.content)
                logger.info(
                    "[zzz_image] 生成成功 path=%s size=%s bytes",
                    path,
                    len(img.content),
                )
                return path
            b64 = item.get("b64_json")
            if b64:
                with open(path, "wb") as f:
                    f.write(base64.b64decode(b64))
                return path
            raise RuntimeError("接口未返回图片数据")

    @filter.command("生图")
    async def cmd_sheng_tu(self, event: AstrMessageEvent):
        prompt = (event.get_message_str() or "").strip()
        for prefix in ("/生图", "生图", "/画图", "画图", "/image", "image"):
            if prompt.startswith(prefix):
                prompt = prompt[len(prefix) :].strip()
                break
        try:
            path = await self.generate(prompt)
            yield event.image_result(path)
            yield event.plain_result("画好啦～给主人看看 ✨")
        except Exception as e:
            logger.exception("[zzz_image] 生图失败")
            yield event.plain_result(f"画图没成功：{e}")

    @filter.command("画图")
    async def cmd_hua_tu(self, event: AstrMessageEvent):
        async for r in self.cmd_sheng_tu(event):
            yield r

    @filter.llm_tool(name="generate_image")
    async def llm_generate_image(self, event: AstrMessageEvent, prompt: str):
        """当用户要求画一张图、生成图片、 visualized/出图时使用。

        Args:
            prompt(string): 画面描述，包含主体、风格、构图、光影等。
        """
        try:
            path = await self.generate(prompt)
            img_res = event.image_result(path)
            # 图片和文案必须放在同一个结果里一次性返回：
            # 工具里连续 yield 两个结果时，后面的文本结果会把图片结果覆盖掉，
            # 导致只发出「图片生成好了～」而没有图。
            img_res.message("图片生成好了～")
            logger.info(
                "[zzz_image] 工具准备发送图片 chain=%s",
                [(type(c).__name__, str(getattr(c, "file", ""))[:90]) for c in img_res.chain],
            )
            yield img_res
        except Exception as e:
            logger.exception("[zzz_image] LLM 工具生图失败")
            yield event.plain_result(f"生图失败：{e}")
