#!/bin/bash
set -e
mkdir -p /AstrBot/data /AstrBot/data/plugins /AstrBot/data/t2i_templates /AstrBot/data/knowledge_base /AstrBot/data/attachments /AstrBot/data/temp /AstrBot/data/webchat
if [ -n "$ASTRBOT_CONFIG_B64" ]; then
  printf '%s' "$ASTRBOT_CONFIG_B64" | base64 -d > /AstrBot/data/cmd_config.json
  echo "[vexlo] restored cmd_config.json from env"
fi

# 导出智谱 key 给生图插件（从配置读取，不写入公开仓库）
python3 - <<'PY' >/tmp/vexlo_env_export.sh 2>/dev/null || true
import json
try:
    d = json.load(open('/AstrBot/data/cmd_config.json', encoding='utf-8'))
    for s in d.get('provider_sources', []):
        if s.get('id') == 'zhipu':
            k = s.get('key', [])
            key = k[0] if isinstance(k, list) and k else (k if isinstance(k, str) else '')
            if key:
                print("export ZHIPU_API_KEY='%s'" % key)
            break
except Exception:
    pass
PY
if [ -f /tmp/vexlo_env_export.sh ]; then
  source /tmp/vexlo_env_export.sh
fi

# 启动轻量本地 Embedding 服务（供原生知识库使用）
nohup python3 /vexlo_embed_server.py >/tmp/vexlo_embed.log 2>&1 &
echo "[vexlo] local embedding server started"

# AstrBot 4.x 主对话人格存于 SQLite personas 表；用配置中的 system_prompt 预置 default 人格
python3 - <<'PY'
import json, sqlite3, datetime, os
cfg = '/AstrBot/data/cmd_config.json'
if not os.path.exists(cfg):
    raise SystemExit(0)
with open(cfg, encoding='utf-8') as f:
    d = json.load(f)
prompt = d.get('agent', {}).get('config', {}).get('persona', {}).get('system_prompt', '')
if not prompt:
    raise SystemExit(0)
conn = sqlite3.connect('/AstrBot/data/data_v4.db')
conn.execute('''CREATE TABLE IF NOT EXISTS personas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  persona_id VARCHAR(255) NOT NULL UNIQUE,
  system_prompt TEXT NOT NULL,
  begin_dialogs JSON, tools JSON, skills JSON,
  custom_error_message TEXT,
  folder_id VARCHAR(36) DEFAULT NULL,
  sort_order INTEGER DEFAULT 0,
  created_at DATETIME, updated_at DATETIME
)''')
now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S.%f')
conn.execute('''INSERT INTO personas (persona_id, system_prompt, created_at, updated_at)
 VALUES ('default', ?, ?, ?)
 ON CONFLICT(persona_id) DO UPDATE SET
   system_prompt=excluded.system_prompt, updated_at=excluded.updated_at''', (prompt, now, now))
conn.commit()
conn.close()
print('[vexlo] seeded default persona, len=%d' % len(prompt))
PY

# 预热 jieba 词典，避免启动后首次分词阻塞事件循环导致 QQ 登录超时
python3 - <<'PY' || true
try:
    import jieba
    jieba.initialize()
    print("[vexlo] jieba prewarmed")
except Exception as e:
    print("[vexlo] jieba prewarm skipped:", e)
PY

cd /AstrBot
exec python main.py
