"""Streaming client for llama-server (chat endpoint, also used to continue an answer).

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
    p = {"temperature": profile["temperature"], "top_p": profile["top_p"], "top_k": profile["top_k"]}
    if profile.get("min_p", 0) > 0:                    # 0 = the server's default
        p["min_p"] = profile["min_p"]
    if profile.get("repeat_penalty", 1.0) > 1.0:
        p["repeat_penalty"] = profile["repeat_penalty"]
    if profile.get("presence_penalty", 0.0):
        p["presence_penalty"] = profile["presence_penalty"]
    if profile.get("dry_multiplier", 0) > 0:           # llama.cpp's penalty for repeating whole passages
        p.update(dry_multiplier=profile["dry_multiplier"], dry_allowed_length=profile.get("dry_allowed_length", 40),
                 dry_penalty_last_n=4096)
    if profile.get("seed", -1) >= 0:
        p["seed"] = profile["seed"]
    return p


def chat_body(messages: list, profile: dict, tools: list | None = None) -> dict:
    body = {"model": "local", "messages": messages, "stream": True, "cache_prompt": True, "id_slot": 0}
    if tools:
        body["tools"] = tools
    body.update(sampling_params(profile))
    body["return_progress"] = True                     # how far the prompt has been read
    kwargs = {}
    if profile.get("no_think"):
        kwargs["enable_thinking"] = False
    if profile.get("keep_thinking"):                   # the template keeps earlier turns' thinking
        kwargs["preserve_thinking"] = True
    if kwargs:
        body["chat_template_kwargs"] = kwargs
    if profile.get("max_tokens", 0) > 0:
        body["max_tokens"] = profile["max_tokens"]
    return body


def continue_body(messages: list, partial: dict, profile: dict, tools: list | None = None) -> dict:
    """The unfinished answer goes last and the server prefills it: same template, tools and prompt
    cache as the first request, and thinking stays separate from the answer."""
    last = {"role": "assistant", "content": partial.get("content", "")}
    if partial.get("reasoning"):
        last["reasoning_content"] = partial["reasoning"]
    body = chat_body(messages + [last], profile, tools)
    body.update(continue_final_message=True, add_generation_prompt=False)
    return body


class StreamWorker(QThread):
    chunk = pyqtSignal(str, str)   # kind ("content" | "reasoning"), text
    done = pyqtSignal(dict)        # {"finish": str|None, "stopped": bool, "tokens": int, "tps": float}
    failed = pyqtSignal(str)
    progress = pyqtSignal(dict)    # {"total", "cache", "processed", "time_ms"} while the prompt is read

    def __init__(self, host, port, mode, messages, partial, profile, parent=None, tools=None, endpoint=None):
        super().__init__(parent)
        self.host, self.port = host, port
        self.mode = mode              # "chat" | "continue"
        self.messages = messages      # without the unfinished assistant message
        self.partial = partial        # {"content", "reasoning"} to continue from (mode == "continue")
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

    def run(self):
        n, finish, tps = 0, None, 0.0
        t_first = None
        calls = {}
        used = 0
        t0, timings = time.monotonic(), {}
        try:
            path = "/v1/chat/completions"
            if self.mode == "continue":
                body = continue_body(self.messages, self.partial, self.profile, self.tools)
            else:
                body = chat_body(self.messages, self.profile, self.tools)
            headers = {"Content-Type": "application/json"}
            e = self.endpoint
            if e:
                body = {k: v for k, v in body.items()
                        if k not in ("cache_prompt", "id_slot", "top_k", "min_p", "repeat_penalty",
                                     "dry_multiplier", "dry_allowed_length", "dry_penalty_last_n",
                                     "return_progress", "chat_template_kwargs")}   # llama.cpp only
                body["messages"] = [{k: v for k, v in m.items() if k != "reasoning_content"}
                                    for m in body["messages"]]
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
                if obj.get("prompt_progress"):
                    self.progress.emit(obj["prompt_progress"])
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
                tm = obj.get("timings")
                if tm:
                    timings = tm
                    used = sum(int(tm.get(k) or 0) for k in ("prompt_n", "cache_n", "predicted_n")) or used
                if tm and tm.get("predicted_per_second"):
                    tps = float(tm["predicted_per_second"])
            if not tps and t_first and n > 1:
                tps = n / max(time.monotonic() - t_first, 1e-3)
            tool_calls = [{"id": e["id"] or "call_%d" % i, "type": "function",
                           "function": {"name": e["name"], "arguments": e["arguments"]}}
                          for i, e in sorted(calls.items()) if e["name"]]
            self.done.emit({"finish": finish, "stopped": self._stop, "tokens": n, "tps": tps,
                            "tool_calls": tool_calls, "ctx_used": used, "timings": timings,
                            "first_token_s": t_first - t0 if t_first else 0.0})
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
