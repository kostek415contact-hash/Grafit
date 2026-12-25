"""Minimal fake ComfyUI for tests."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de0000000c4944415408d763f8cfc000000301010018dd8db00000000049454e44ae426082")


class Handler(BaseHTTPRequestHandler):
    log, names, fail = [], ["sd15.safetensors"], False

    def log_message(self, *a):
        pass

    def _send(self, data, kind="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/system_stats":
            self._send(b"{}")
        elif self.path.startswith("/object_info"):
            self._send(json.dumps({"CheckpointLoaderSimple": {"input": {"required": {"ckpt_name": [Handler.names]}}}}).encode())
        elif self.path.startswith("/history/"):
            status = {"status_str": "error", "messages": ["CUDA out of memory"]} if Handler.fail else {"status_str": "success"}
            self._send(json.dumps({"p1": {"status": status, "outputs": {"7": {"images": [
                {"filename": "../../grafit_0001.png", "subfolder": "", "type": "output"}]}}}}).encode())
        elif self.path.startswith("/view"):
            self._send(PNG, "image/png")

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        Handler.log.append((self.path, body))
        self._send(json.dumps({"prompt_id": "p1"}).encode())


def start():
    Handler.log, Handler.names, Handler.fail = [], ["sd15.safetensors"], False
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd
