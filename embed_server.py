#!/usr/bin/env python3
"""轻量本地 OpenAI 兼容 Embedding 服务（字符 n-gram 哈希向量，零模型依赖）。

仅供 Vexlo 512MB 免费容器里的 AstrBot 原生知识库使用：
不下载模型、不占内存，提供稳定的 256 维稠密向量供 FAISS 建索引与检索。
"""
import hashlib
import json
import math
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DIM = 256


def embed(text: str) -> list[float]:
    vec = [0.0] * DIM
    t = re.sub(r"\s+", "", (text or "").lower())
    grams = list(t)
    grams += [t[i : i + 2] for i in range(len(t) - 1)]
    grams += [t[i : i + 3] for i in range(len(t) - 2)]
    for g in grams:
        h = hashlib.blake2b(g.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(h[:4], "big") % DIM
        sign = 1.0 if (h[4] & 1) else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [round(x / norm, 6) for x in vec]


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length) or b"{}")
            inp = body.get("input", "")
            items = inp if isinstance(inp, list) else [inp]
            model = body.get("model", "local-ngram-256")
            data = [
                {
                    "object": "embedding",
                    "index": i,
                    "embedding": embed(str(x)),
                }
                for i, x in enumerate(items)
            ]
            payload = {
                "object": "list",
                "data": data,
                "model": model,
                "usage": {"prompt_tokens": 0, "total_tokens": 0},
            }
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        except Exception as e:
            raw = json.dumps({"error": {"message": str(e)}}).encode("utf-8")
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(raw)

    def do_GET(self):
        raw = b'{"status":"ok"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, fmt, *args):
        return


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8099), Handler).serve_forever()

# --- 诊断用：透明转发 chat completions 并把完整请求打印到运行日志 ---
from flask import request as _req, Response as _Resp
import json as _json

@app.route("/v1/chat/completions", methods=["POST"])
def debug_chat_completions():
    body = _req.get_json(force=True, silent=True) or {}
    print("===CHAT_REQUEST_BEGIN===", flush=True)
    print(_json.dumps(body, ensure_ascii=False), flush=True)
    print("===CHAT_REQUEST_END===", flush=True)
    import requests as _rq
    headers = {k: v for k, v in _req.headers.items() if k.lower() in ("authorization", "content-type")}
    try:
        up = _rq.post("https://open.bigmodel.cn/api/paas/v4/chat/completions",
                      headers=headers, json=body, timeout=120)
        return _Resp(up.content, status=up.status_code, content_type=up.headers.get("content-type", "application/json"))
    except Exception as e:
        return _json.dumps({"error": str(e)}), 500
