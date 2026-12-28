# astrbot-vexlo

AstrBot 部署骨架，用于 Vexlo Cloud（Public Git URL 部署）。

- 仓库内 **不含任何密钥**。
- 完整 `cmd_config.json`（含智谱 Key、QQ 凭据、管理员、TTS、主人规则）Base64 后通过 Vexlo 环境变量 `ASTRBOT_CONFIG_B64` 注入，容器启动时解码到 `/AstrBot/data/cmd_config.json`。
- 基础镜像：`soulter/astrbot:latest`。
