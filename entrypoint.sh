#!/bin/bash
set -e

mkdir -p /AstrBot/data \
         /AstrBot/data/plugins \
         /AstrBot/data/t2i_templates \
         /AstrBot/data/knowledge_base \
         /AstrBot/data/attachments \
         /AstrBot/data/temp \
         /AstrBot/data/webchat

# 敏感配置由 Vexlo 环境变量 ASTRBOT_CONFIG_B64 注入，绝不写入公开仓库
if [ -n "$ASTRBOT_CONFIG_B64" ]; then
  printf '%s' "$ASTRBOT_CONFIG_B64" | base64 -d > /AstrBot/data/cmd_config.json
  echo "[vexlo] restored cmd_config.json from env"
fi

cd /AstrBot
exec python main.py
