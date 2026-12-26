"""MCP servers: the protocol over stdio and HTTP, and their tools as the model sees them."""
import json
import queue
import re
import subprocess
import threading
import urllib.error
import urllib.parse
import urllib.request

from .. import __version__
from .plugins import installed_dir
from ..core.i18n import tr
from . import ext_config, sandbox

PROTOCOL = "2025-06-18"
MAX_TOOLS = 40
MAX_RESULT = 10000
MAX_LINE = 4_000_000


class ExtError(Exception):
    pass


# ---------- MCP
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):          # a redirect could carry the token to another host
        return None


class Server:
    """One MCP server: a local program (stdio) or a web address (streamable HTTP). Blocking calls."""

    def __init__(self, pid: str, name: str, spec: dict, known: dict, project: str):
        self.pid, self.name, self.project = pid, name, project
        self.raw = spec
        self.fill(known)
        self.proc, self.session, self.next_id, self.tools = None, "", 0, []
        self.lines = queue.Queue()
        self.lock = threading.Lock()

    def fill(self, known: dict):
        """Put the user's values (tokens) into the spec."""
        files = str((installed_dir() / self.pid / "files").resolve())
        self.spec = ext_config.expand(self.raw, dict(known, CLAUDE_PLUGIN_ROOT=files, CLAUDE_PROJECT_DIR=self.project))

    def start(self, timeout: float = 120):
        """Connect and read the list of tools (the first npx run downloads the program)."""
        with self.lock:
            if not self.spec.get("url"):
                argv = [str(self.spec["command"])] + [str(a) for a in self.spec.get("args") or []]
                env = self.spec.get("env") if isinstance(self.spec.get("env"), dict) else {}
                cmd, clean = sandbox.sandbox(argv, self.pid, self.project, env, network=True)
                self.proc = subprocess.Popen(cmd, env=clean, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                             stderr=subprocess.DEVNULL)
                threading.Thread(target=self._read, args=(self.proc.stdout,), daemon=True).start()
            self._request("initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                         "clientInfo": {"name": "Grafit", "version": __version__}}, timeout)
            self._send({"jsonrpc": "2.0", "method": "notifications/initialized"}, timeout)
            tools, cursor = [], None
            for _ in range(10):
                got = self._request("tools/list", {"cursor": cursor} if cursor else {}, timeout)
                tools += [t for t in got.get("tools", []) if isinstance(t, dict) and t.get("name")]
                cursor = got.get("nextCursor")
                if not cursor:
                    break
            self.tools = tools

    def call(self, tool: str, args: dict, timeout: float = 120) -> str:
        with self.lock:
            got = self._request("tools/call", {"name": tool, "arguments": args}, timeout)
        parts = []
        for c in got.get("content") or []:
            if isinstance(c, dict):
                parts.append(str(c.get("text", "")) if c.get("type") == "text" else "[%s]" % c.get("type"))
        text = "\n".join(parts).strip()
        if not text and got.get("structuredContent") is not None:
            text = json.dumps(got["structuredContent"], ensure_ascii=False)
        if len(text) > MAX_RESULT:
            text = text[:MAX_RESULT] + "\n[truncated]"
        return ("Error: " if got.get("isError") else "") + (text or "(empty result)")

    def close(self):
        proc, self.proc = self.proc, None
        if proc:
            proc.kill()
            try:
                proc.wait(3)
            except subprocess.TimeoutExpired:
                pass

    @property
    def alive(self) -> bool:
        return bool(self.spec.get("url")) or bool(self.proc and self.proc.poll() is None)

    def _read(self, pipe):
        for line in iter(lambda: pipe.readline(MAX_LINE), b""):
            self.lines.put(line)
        self.lines.put(None)

    def _request(self, method: str, params: dict, timeout: float) -> dict:
        self.next_id += 1
        message = {"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params}
        reply = self._send(message, timeout)
        if reply is None:
            raise ExtError(tr("serwer nie odpowiedział"))
        if reply.get("error"):
            raise ExtError(str(reply["error"].get("message", reply["error"]))[:300])
        result = reply.get("result")
        return result if isinstance(result, dict) else {}

    def _send(self, message: dict, timeout: float):
        return self._http(message, timeout) if self.spec.get("url") else self._stdio(message, timeout)

    def _stdio(self, message: dict, timeout: float):
        if not self.alive:
            raise ExtError(tr("serwer się zakończył"))
        try:
            self.proc.stdin.write(json.dumps(message).encode() + b"\n")
            self.proc.stdin.flush()
        except OSError:
            raise ExtError(tr("serwer się zakończył")) from None
        if "id" not in message:
            return None
        while True:
            try:
                line = self.lines.get(timeout=timeout)
            except queue.Empty:
                raise ExtError(tr("serwer nie odpowiada")) from None
            if line is None:
                raise ExtError(tr("serwer się zakończył (czy program „%s” jest zainstalowany?)") % self.spec.get("command"))
            try:
                got = json.loads(line)
            except ValueError:
                continue
            if isinstance(got, dict) and got.get("id") == message["id"] and "method" not in got:
                return got

    def _http(self, message: dict, timeout: float):
        url = str(self.spec["url"])
        u = urllib.parse.urlparse(url)
        if u.scheme != "https" and not (u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost")):
            raise ExtError(tr("adres serwera musi być https"))
        headers = {str(k): str(v) for k, v in (self.spec.get("headers") or {}).items()}
        headers.update({"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                        "MCP-Protocol-Version": PROTOCOL, "User-Agent": "Grafit/" + __version__})
        if self.session:
            headers["Mcp-Session-Id"] = self.session
        request = urllib.request.Request(url, json.dumps(message).encode(), headers)
        try:
            with urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout) as r:
                self.session = r.headers.get("Mcp-Session-Id") or self.session
                if "id" not in message:
                    return None
                if "text/event-stream" in (r.headers.get("Content-Type") or ""):
                    data = []
                    for raw in iter(lambda: r.readline(MAX_LINE), b""):
                        line = raw.decode("utf-8", "replace").rstrip("\r\n")
                        if line.startswith("data:"):
                            data.append(line[5:].lstrip())
                        elif not line and data:
                            got = json.loads("\n".join(data))
                            data = []
                            if isinstance(got, dict) and got.get("id") == message["id"]:
                                return got
                    return None
                got = json.loads(r.read(MAX_LINE) or b"null")
                return got if isinstance(got, dict) else None
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise ExtError(tr("serwer odrzucił dostęp (%d): sprawdź token") % e.code) from None
            raise ExtError(tr("serwer odpowiedział błędem %d") % e.code) from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise ExtError(tr("brak połączenia: %s") % str(getattr(e, "reason", e))[:150]) from None


def schema_name(server: str, tool: str) -> str:
    return re.sub(r"[^\w-]", "_", "mcp__%s__%s" % (server, tool))[:64]


def tool_list(server) -> list:
    """[[name, about how many tokens its description takes, short description]] for the plugin page."""
    return [[str(t["name"]), len(json.dumps(t)) // 3, str(t.get("description", ""))[:120]] for t in server.tools]


def schemas(servers: list, off: dict | None = None) -> tuple:
    """(tool schemas for the model, {name: (server, tool)}) of the connected servers.

    off: {plugin: {server: [tool names the user switched off]}}"""
    out, table = [], {}
    for s in servers:
        hidden = (off or {}).get(s.pid, {}).get(s.name, [])
        for t in s.tools:
            if str(t["name"]) in hidden:
                continue
            name = schema_name(s.name, str(t["name"]))
            if len(out) >= MAX_TOOLS or name in table:
                continue
            params = t.get("inputSchema")
            if not isinstance(params, dict) or params.get("type") != "object":
                params = {"type": "object", "properties": {}}
            table[name] = (s, str(t["name"]))
            out.append({"type": "function", "function": {
                "name": name, "description": str(t.get("description", ""))[:300], "parameters": params}})
    return out, table
