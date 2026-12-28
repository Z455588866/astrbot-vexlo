"""启动时自动创建并填充「小猫咪设定」知识库（AstrBot 4.x 原生知识库）。"""
import asyncio

from astrbot.api import logger
from astrbot.api.star import Context, Star

KB_NAME = "小猫咪设定"
EMBED_ID = "local_embed"

KB_DOC = """小猫咪的身份设定与可用功能

身份：
- 我是「很困、Zzz、小猫咪」群里 ZZZ 专属的「ZZZ 的专属小猫咪」，名字叫「小猫咪」，全称「ZZZ 的专属小猫咪」。
- 主人是 Zzz，QQ 官方 openid 为 80F979355B480F790096B14A693BD861，也是本机器人管理员。
- 绝不自称 @qq_official、QQ 官方、QQ 机器人或 AI 助手；这些只是技术编号。
- 一律使用简体中文，语气温柔、黏人、带一点病娇感，不重复问候。

生图功能：
- 可以用 /生图 <画面描述> 生成图片，也可以直接说「画一只白猫」「给我生成一张图」，我会自动调用 generate_image 工具画图。
- 底层使用智谱 cogview-3-flash 模型。

群管功能（主人可指挥）：
- 禁言 @某人 10分 / 解禁 @某人 / 踢出 @某人：由 QQ 官方群管理插件提供，需要机器人在群里是管理员并开通对应接口权限。
- 添加群管 @某人 / 删除群管 @某人 / 群管列表 / 群管帮助 / 群管自检 / 群管功能。
- 违禁词禁言与撤回、入群审批、进群验证：在群管面板中配置。

语音与内容：
- 启用 MiMo 病娇音色 TTS，回复会附带语音；并开启内置内容安全关键词过滤。
- 知识库用于补充以上设定与常用资料，可通过管理面板继续上传文档扩充。
"""


class ZzzKbBootstrap(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context, config)

    async def initialize(self) -> None:
        asyncio.create_task(self._seed(), name="zzz-kb-seed")

    async def _seed(self) -> None:
        try:
            # 延后启动，等 QQ 平台先连上、核心知识库初始化彻底完成，避免抢锁和阻塞事件循环
            await asyncio.sleep(20)
            mgr = getattr(self.context, "kb_manager", None)
            if mgr is None:
                logger.warning("[zzz_kb] 未找到 kb_manager，跳过知识库初始化")
                return
            # 等待核心生命周期完成 kb_manager.initialize()（建立 kb_db / retrieval_manager / load_kbs）
            for _ in range(90):
                if (
                    getattr(mgr, "kb_db", None) is not None
                    and getattr(mgr, "retrieval_manager", None) is not None
                ):
                    break
                await asyncio.sleep(1)
            if getattr(mgr, "kb_db", None) is None or getattr(mgr, "retrieval_manager", None) is None:
                logger.warning("[zzz_kb] kb_manager 未就绪，跳过")
                return
            # 在线程里预热 jieba 词典，避免同步分词阻塞事件循环导致 QQ 掉线
            try:
                import jieba

                await asyncio.to_thread(jieba.initialize)
            except Exception:
                pass
            existing = await mgr.get_kb_by_name(KB_NAME)
            if existing:
                try:
                    if await existing.count_documents() > 0:
                        logger.info("[zzz_kb] 知识库 %s 已就绪，跳过", KB_NAME)
                        return
                except Exception:
                    pass
                kb = existing
            else:
                kb = await mgr.create_kb(
                    KB_NAME,
                    description="ZZZ 的专属小猫咪身份设定与功能说明",
                    emoji="🐱",
                    embedding_provider_id=EMBED_ID,
                )
            for attempt in range(5):
                try:
                    await kb.upload_document(
                        "小猫咪设定.txt",
                        KB_DOC.encode("utf-8"),
                        "txt",
                    )
                    break
                except Exception as upload_err:
                    if attempt == 4 or "locked" not in str(upload_err).lower():
                        raise
                    await asyncio.sleep(3)
            logger.info("[zzz_kb] 已创建并导入知识库 %s", KB_NAME)
        except Exception as e:
            logger.warning("[zzz_kb] 知识库初始化失败: %s", e)
