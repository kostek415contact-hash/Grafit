"""Background requests to llama-server: save/restore the prompt cache and measure speed."""
import http.client
import json
import time

from PyQt6.QtCore import QThread, pyqtSignal
from ..core.i18n import tr

SLOT_FILE = "grafit-hibernate.bin"


def post(host, port, path, body, timeout):
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        conn.request("POST", path, json.dumps(body), {"Content-Type": "application/json"})
        resp = conn.getresponse()
        data = resp.read()
    finally:
        conn.close()
    if resp.status != 200:
        raise RuntimeError("HTTP %d: %s" % (resp.status, data[:200].decode("utf-8", "replace")))
    return json.loads(data or b"{}")


class SlotWorker(QThread):
    done = pyqtSignal(bool, str)             # success, detail

    def __init__(self, host, port, action: str, parent=None):
        super().__init__(parent)
        self.host, self.port, self.action = host, port, action

    def run(self):
        try:
            r = post(self.host, self.port, "/slots/0?action=" + self.action, {"filename": SLOT_FILE}, 180)
            n = r.get("n_saved", r.get("n_restored", 0))
            self.done.emit(True, tr("%s tokenów") % n)
        except Exception as e:  # noqa: BLE001
            self.done.emit(False, str(e))


SUMMARY_PROMPT = ("Summarize this conversation so the work can continue: the goal, decisions made, files "
                  "changed, what is left and open problems. At most 250 words, in the user's language. "
                  "Reply with the summary only.\n\n")


# asked at the end of the chat itself: the server has all of it in memory and reads only this
SUMMARY_ASK = SUMMARY_PROMPT.replace("this conversation", "the conversation above").strip() + " Do not call tools."


class SummaryWorker(QThread):
    done = pyqtSignal(str, str)              # summary, error

    def __init__(self, host, port, transcript: str, parent=None, warm: dict | None = None):
        super().__init__(parent)
        self.host, self.port, self.transcript = host, port, transcript
        self.warm = warm        # the chat as it was last sent ("messages", "tools", "keep"), still cached

    def run(self):
        body = {"model": "local", "stream": False, "temperature": 0.2, "max_tokens": 2500, "id_slot": 0,
                "messages": [{"role": "user", "content": SUMMARY_PROMPT + self.transcript}]}
        # no thinking: a long think can use up the whole limit and leave the summary empty
        quiet = {"reasoning_effort": "none", "chat_template_kwargs": {"enable_thinking": False}}
        if self.warm:
            text = self._from_cache(body, quiet)
            if text:
                self.done.emit(text, "")
                return
        try:
            try:
                r = post(self.host, self.port, "/v1/chat/completions", dict(body, **quiet), 900)
            except RuntimeError:              # a template that cannot switch thinking off
                r = post(self.host, self.port, "/v1/chat/completions", body, 900)
            text = (r["choices"][0]["message"].get("content") or "").strip()
            self.done.emit(text, "" if text else tr("model nie zwrócił streszczenia"))
        except Exception as e:  # noqa: BLE001
            self.done.emit("", str(e))


    def _from_cache(self, body: dict, quiet: dict) -> str:
        """"" when that did not work (no room left, a tool call): the short transcript is used then."""
        ask = dict(body, cache_prompt=True, messages=self.warm["messages"] + [{"role": "user", "content": SUMMARY_ASK}])
        ask.update(quiet)
        if self.warm.get("tools"):
            ask["tools"] = self.warm["tools"]        # part of the cached start of the prompt
        if self.warm.get("keep"):
            ask["chat_template_kwargs"] = dict(quiet["chat_template_kwargs"], preserve_thinking=True)
        try:
            r = post(self.host, self.port, "/v1/chat/completions", ask, 900)
            return (r["choices"][0]["message"].get("content") or "").strip()
        except Exception:  # noqa: BLE001
            return ""


BENCH_PROMPT = ("You are reviewing a small program. " * 60 +
                "\nWrite a Python function that parses a CSV line with quoted fields, then explain it.")


class BenchWorker(QThread):
    done = pyqtSignal(dict, str)             # result, error

    def __init__(self, host, port, parent=None):
        super().__init__(parent)
        self.host, self.port = host, port

    def run(self):
        try:
            t0 = time.monotonic()
            r = post(self.host, self.port, "/completion",
                     {"prompt": BENCH_PROMPT, "n_predict": 128, "stream": False, "cache_prompt": False,
                      "temperature": 0.0, "ignore_eos": True}, 600)
            tm = r.get("timings") or {}
            self.done.emit({"prompt_tps": round(float(tm.get("prompt_per_second", 0)), 1),
                            "gen_tps": round(float(tm.get("predicted_per_second", 0)), 1),
                            "first_token_s": round(float(tm.get("prompt_ms", 0)) / 1000, 2),
                            "total_s": round(time.monotonic() - t0, 1)}, "")
        except Exception as e:  # noqa: BLE001
            self.done.emit({}, str(e))
