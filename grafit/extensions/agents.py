"""Plugin agents: a helper with its own instructions and a clean context that can only read the project."""
import http.client
import json
import socket

from PyQt6.QtCore import QThread, pyqtSignal

from . import plugins, hook_runs
from ..llm.client import sampling_params
from ..workspace.project import ToolError
from ..workspace.tool_schemas import SCHEMAS, describe_call
from ..core.i18n import tr

READ_ONLY = ("list_dir", "api_summary", "read_file", "search")
MAX_STEPS = 12
PROMPT = ("You are working as a helper on one task. You can only read the project; you cannot change files. "
          "Finish with a short report of what you found, with file paths and line numbers.")


def agents(project_root=None) -> dict:
    out = {}
    for base, root in plugins._bases(project_root):
        for f in sorted((base / "agents").glob("*.md"))[:50]:
            text = plugins._read(f, root)
            if text is None:
                continue
            meta, body = plugins._front(text)
            out[meta.get("name") or f.stem] = {"description": meta.get("description", "")[:200],
                                               "body": body.strip()[:12000]}
    return out


def schema(found: dict) -> dict:
    listing = "; ".join("%s: %s" % (n, a["description"][:100]) for n, a in sorted(found.items())[:12])
    return {"type": "function", "function": {
        "name": "run_agent",
        "description": "Give a self-contained task to a read-only helper and get its report. Helpers: " + listing,
        "parameters": {"type": "object", "properties": {"name": {"type": "string"}, "task": {"type": "string"}},
                       "required": ["name", "task"]}}}


class AgentWorker(QThread):
    step = pyqtSignal(str)
    done = pyqtSignal(str, str)              # report, error

    def __init__(self, host, port, endpoint, profile, instructions, task, toolbox, hooks, parent=None):
        super().__init__(parent)
        self.host, self.port, self.endpoint, self.profile = host, port, endpoint, profile
        self.instructions, self.task, self.toolbox, self.hooks = instructions, task, toolbox, hooks
        self.used = 0
        self._stop, self._conn = False, None

    def stop(self):
        self._stop = True
        try:
            if self._conn is not None and self._conn.sock is not None:
                self._conn.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def _ask(self, messages, tools) -> dict:
        body = {"model": "local", "messages": messages, "stream": False, "id_slot": 0, **sampling_params(self.profile)}
        if tools:
            body["tools"] = tools
        body["max_tokens"] = self.profile.get("max_tokens") or 4000
        headers, path, e = {"Content-Type": "application/json"}, "/v1/chat/completions", self.endpoint
        if e:
            body = {k: v for k, v in body.items() if k not in ("id_slot", "top_k", "min_p", "repeat_penalty")}
            body["model"], path = e["model"], e["path"]
            headers.update(e["headers"])
            cls = http.client.HTTPSConnection if e["tls"] else http.client.HTTPConnection
            self._conn = cls(e["host"], e["port"], timeout=600)
        else:
            self._conn = http.client.HTTPConnection(self.host, self.port, timeout=None)
        try:
            self._conn.request("POST", path, json.dumps(body), headers)
            response = self._conn.getresponse()
            data = response.read()
        finally:
            self._conn.close()
        if response.status != 200:
            raise RuntimeError("HTTP %d: %s" % (response.status, data[:200].decode("utf-8", "replace")))
        return json.loads(data)["choices"][0]["message"]

    def _tool(self, name: str, arguments: str) -> str:
        try:
            args = json.loads(arguments or "{}")
            if name not in READ_ONLY or not isinstance(args, dict):
                raise ToolError("only %s are available" % ", ".join(READ_ONLY))
            root = str(self.toolbox.project.root)
            shown, data = hook_runs.hook_input(name, args, root)
            if hook_runs.has_hooks(self.hooks, "PreToolUse", shown):
                block = hook_runs.run_hooks(self.hooks, "PreToolUse", {"tool_name": shown, "tool_input": data}, root)[0]
                if block:
                    raise ToolError("blocked by a plugin hook: " + block)
            self.step.emit(describe_call(name, args))
            return self.toolbox.execute(name, args).text
        except Exception as e:  # noqa: BLE001 - the helper is told, the app goes on
            return "Error: %s" % e

    def run(self):
        tools = [s for s in SCHEMAS if s["function"]["name"] in READ_ONLY] if self.toolbox else []
        messages = [{"role": "system", "content": PROMPT + "\n\n" + self.instructions},
                    {"role": "user", "content": self.task}]
        try:
            for turn in range(MAX_STEPS):
                answer = self._ask(messages, tools if turn < MAX_STEPS - 1 else [])
                if self._stop:
                    break
                calls = answer.get("tool_calls") or []
                if not calls:
                    report = (answer.get("content") or "").strip()
                    self.done.emit(report[:8000], "" if report else tr("pomocnik nic nie odpowiedział"))
                    return
                messages.append({"role": "assistant", "content": answer.get("content") or "", "tool_calls": calls})
                for i, call in enumerate(calls[:8]):
                    fn = call.get("function") or {}
                    messages.append({"role": "tool", "tool_call_id": call.get("id") or "c%d" % i,
                                     "content": self._tool(str(fn.get("name", "")), fn.get("arguments", ""))[:6000]})
                    self.used += 1
            self.done.emit("", tr("przerwano") if self._stop else tr("pomocnik nie skończył w %d krokach") % MAX_STEPS)
        except Exception as e:  # noqa: BLE001
            self.done.emit("", tr("przerwano") if self._stop else str(e))
