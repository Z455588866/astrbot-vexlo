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

    def _proxy_chat(self, body: dict):
        """诊断用：把完整请求打到运行日志，再透明转发给智谱。"""
        import urllib.request as _ur
        print("===CHAT_REQUEST_BEGIN===", flush=True)
        print(json.dumps(body, ensure_ascii=False), flush=True)
        print("===CHAT_REQUEST_END===", flush=True)
        auth = self.headers.get("Authorization", "")
        req = _ur.Request(
            "https://open.bigmodel.cn/api/paas/v4/chat/completions",
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": auth, "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with _ur.urlopen(req, timeout=120) as up:
                raw = up.read()
                code = up.status
                ctype = up.headers.get("Content-Type", "application/json")
        except Exception as e:
            code = 502
            ctype = "application/json"
            raw = json.dumps({"error": {"message": str(e)}}).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length) or b"{}")
            if self.path.rstrip("/").endswith("/chat/completions"):
                self._proxy_chat(body)
                return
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
