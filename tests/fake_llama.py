"""Minimal fake llama-server for tests: /health, SSE chat, /apply-template, /completion."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    log = []
    script = []

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            self._json({"status": "ok"})
        elif self.path == "/props":
            self._json({"default_generation_settings": {"n_ctx": 16384}})
        else:
            self._json({}, 404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Handler.log.append((self.path, body))
        if self.path.startswith("/slots/"):
            action = self.path.rsplit("=", 1)[1]
            self._json({"n_saved" if action == "save" else "n_restored": 321})
            return
        if self.path == "/completion" and body.get("stream") is False:
            self._json({"content": "x", "timings": {"prompt_per_second": 410.0, "predicted_per_second": 38.0, "prompt_ms": 2100}})
            return
        if self.path == "/v1/chat/completions" and body.get("stream") is False:
            self._json({"choices": [{"message": {"content": "STRESZCZENIE"}}]})
            return
        if self.path == "/apply-template":
            self._json({"prompt": "<u>" + body["messages"][-1]["content"] + "</u><a>"})
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        if self.path == "/v1/chat/completions" and Handler.script:
            item = Handler.script.pop(0)
            if "tool_calls" in item:
                for i, c in enumerate(item["tool_calls"]):
                    first = {"choices": [{"delta": {"tool_calls": [{"index": i, "id": "call_%d" % i, "type": "function",
                             "function": {"name": c["name"], "arguments": ""}}]}}]}
                    self.wfile.write(("data: %s\n\n" % json.dumps(first)).encode())
                    args = json.dumps(c["arguments"])
                    for part in (args[:len(args) // 2], args[len(args) // 2:]):
                        ev = {"choices": [{"delta": {"tool_calls": [{"index": i, "function": {"arguments": part}}]}}]}
                        self.wfile.write(("data: %s\n\n" % json.dumps(ev)).encode())
                ev = {"choices": [{"delta": {}, "finish_reason": "tool_calls"}]}
            else:
                for piece in item["text"]:
                    self.wfile.write(("data: %s\n\n" % json.dumps({"choices": [{"delta": {"content": piece}}]})).encode())
                ev = {"choices": [{"delta": {}, "finish_reason": "stop"}]}
            self.wfile.write(("data: %s\n\n" % json.dumps(ev)).encode())
            self.wfile.write(b"data: [DONE]\n\n")
        elif self.path == "/v1/chat/completions":
            for piece in ["Hel", "lo", " wor", "ld"]:
                ev = {"choices": [{"delta": {"content": piece}}]}
                self.wfile.write(("data: %s\n\n" % json.dumps(ev)).encode())
                self.wfile.flush()
                time.sleep(0.02)
            ev = {"choices": [{"delta": {}, "finish_reason": "stop"}],
                  "timings": {"predicted_per_second": 42.5, "prompt_n": 900, "cache_n": 100, "predicted_n": 4}}
            self.wfile.write(("data: %s\n\n" % json.dumps(ev)).encode())
            self.wfile.write(b"data: [DONE]\n\n")
        elif self.path == "/completion":
            for piece in [" and", " more"]:
                self.wfile.write(("data: %s\n\n" % json.dumps({"content": piece, "stop": False})).encode())
                self.wfile.flush()
            self.wfile.write(("data: %s\n\n" % json.dumps({"content": "", "stop": True, "stop_type": "eos"})).encode())


def start(port=0):
    Handler.log = []
    Handler.script = []
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd
