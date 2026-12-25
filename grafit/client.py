"""Streaming client for llama-server (chat endpoint and raw continuation).

Waits are never cut by a timeout: the socket stays open for as long as the
server needs (prompt processing can take minutes on a small GPU). Stopping
shuts the socket down from another thread.
"""
import http.client
import json
import socket
import time

from PyQt6.QtCore import QThread, pyqtSignal


def iter_sse(lines):
    """Yield parsed JSON objects from Server-Sent-Events lines."""
    for raw in lines:
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", "replace")
        line = raw.strip()
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            return
        try:
            yield json.loads(data)
        except ValueError:
            continue


def sampling_params(profile: dict) -> dict:
    p = {"temperature": profile["temperature"], "top_p": profile["top_p"],
         "top_k": profile["top_k"], "min_p": profile["min_p"]}
    return p


def chat_body(messages: list, profile: dict, tools: list | None = None) -> dict:
    body = {"model": "local", "messages": messages, "stream": True, "cache_prompt": True, "id_slot": 0}
    if tools:
        body["tools"] = tools
    body.update(sampling_params(profile))
    if profile.get("max_tokens", 0) > 0:
        body["max_tokens"] = profile["max_tokens"]
    return body


def completion_body(prompt: str, profile: dict) -> dict:
    body = {"prompt": prompt, "stream": True, "cache_prompt": True, "id_slot": 0,
            "n_predict": profile["max_tokens"] if profile.get("max_tokens", 0) > 0 else -1}
    body.update(sampling_params(profile))
    return body


class StreamWorker(QThread):
    chunk = pyqtSignal(str, str)   # kind ("content" | "reasoning"), text
    done = pyqtSignal(dict)        # {"finish": str|None, "stopped": bool, "tokens": int, "tps": float}
    failed = pyqtSignal(str)

    def __init__(self, host, port, mode, messages, partial, profile, parent=None, tools=None, endpoint=None):
        super().__init__(parent)
        self.host, self.port = host, port
        self.mode = mode              # "chat" | "continue"
        self.messages = messages      # without the unfinished assistant message
        self.partial = partial        # text to continue from (mode == "continue")
        self.profile = profile
        self.tools = tools
        self.endpoint = endpoint      # network model (see remote.py); None = local llama-server
        self._stop = False
        self._conn = None

    def stop(self):
        self._stop = True
        conn = self._conn
        try:
            if conn is not None and conn.sock is not None:
                conn.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def _post_json(self, path, body, timeout):
        conn = http.client.HTTPConnection(self.host, self.port, timeout=timeout)
        conn.request("POST", path, json.dumps(body), {"Content-Type": "application/json"})
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        if resp.status != 200:
            raise RuntimeError("HTTP %d: %s" % (resp.status, data[:300].decode("utf-8", "replace")))
        return json.loads(data)

    def run(self):
        n, finish, tps = 0, None, 0.0
        t_first = None
        calls = {}
        used = 0
        try:
            if self.mode == "continue":
                tpl = self._post_json("/apply-template", {"messages": self.messages}, 30)
                path = "/completion"
                body = completion_body(tpl["prompt"] + self.partial, self.profile)
            else:
                path = "/v1/chat/completions"
                body = chat_body(self.messages, self.profile, self.tools)
            headers = {"Content-Type": "application/json"}
            e = self.endpoint
            if e:
                body = {k: v for k, v in body.items()
                        if k not in ("cache_prompt", "id_slot", "top_k", "min_p")}   # llama.cpp only
                body["model"], path = e["model"], e["path"]
                headers.update(e["headers"])
                cls = http.client.HTTPSConnection if e["tls"] else http.client.HTTPConnection
                conn = cls(e["host"], e["port"], timeout=600)
            else:
                conn = http.client.HTTPConnection(self.host, self.port, timeout=None)
            self._conn = conn
            conn.request("POST", path, json.dumps(body), headers)
            resp = conn.getresponse()
            if resp.status != 200:
                raise RuntimeError("HTTP %d: %s" % (resp.status, resp.read(400).decode("utf-8", "replace")))
            for obj in iter_sse(resp):
                if self._stop:
                    break
                if "choices" in obj:
                    ch = obj["choices"][0] if obj["choices"] else {}
                    d = ch.get("delta") or {}
                    if d.get("reasoning_content"):
                        self.chunk.emit("reasoning", d["reasoning_content"])
                        n += 1
                        t_first = t_first or time.monotonic()
                    if d.get("content"):
                        self.chunk.emit("content", d["content"])
                        n += 1
                        t_first = t_first or time.monotonic()
                    for tc in d.get("tool_calls") or []:
                        e = calls.setdefault(tc.get("index", 0), {"id": "", "name": "", "arguments": ""})
                        if tc.get("id"):
                            e["id"] = tc["id"]
                        fn = tc.get("function") or {}
                        if fn.get("name") and not e["name"]:
                            e["name"] = fn["name"]
                        if fn.get("arguments"):
                            e["arguments"] += fn["arguments"]
                            self.chunk.emit("tool", fn["arguments"])
                            n += 1
                            t_first = t_first or time.monotonic()
                    if ch.get("finish_reason"):
                        finish = ch["finish_reason"]
                else:
                    if obj.get("content"):
                        self.chunk.emit("content", obj["content"])
                        n += 1
                        t_first = t_first or time.monotonic()
                    if obj.get("stop"):
                        finish = "length" if obj.get("stop_type") == "limit" else "stop"
                tm = obj.get("timings")
                if tm:
                    used = sum(int(tm.get(k) or 0) for k in ("prompt_n", "cache_n", "predicted_n")) or used
                if tm and tm.get("predicted_per_second"):
                    tps = float(tm["predicted_per_second"])
            if not tps and t_first and n > 1:
                tps = n / max(time.monotonic() - t_first, 1e-3)
            tool_calls = [{"id": e["id"] or "call_%d" % i, "type": "function",
                           "function": {"name": e["name"], "arguments": e["arguments"]}}
                          for i, e in sorted(calls.items()) if e["name"]]
            self.done.emit({"finish": finish, "stopped": self._stop, "tokens": n, "tps": tps,
                            "tool_calls": tool_calls, "ctx_used": used})
        except Exception as e:  # noqa: BLE001 - report everything to the UI
            if self._stop:
                self.done.emit({"finish": None, "stopped": True, "tokens": n, "tps": tps, "tool_calls": []})
            else:
                self.failed.emit(str(e) or e.__class__.__name__)
        finally:
            try:
                if self._conn is not None:
                    self._conn.close()
            except OSError:
                pass
