"""MCP servers and hooks of installed plugins.

These are other people's programs, so nothing here runs until the user switches it on for that exact
version of the plugin, and every local program runs in a bubblewrap sandbox: the home folder is hidden,
the project is read-only (protected files stay protected), and hooks get no network. Without bwrap
nothing local is run at all.
"""
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .. import __version__
from ..core.paths import data_dir
from .plugins import installed_dir
from ..modes.props import sandbox_works
from ..core.i18n import tr

PROTOCOL = "2025-06-18"
MAX_TOOLS = 40
MAX_RESULT = 10000
MAX_LINE = 4_000_000
EVENTS = ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop")
VAR = re.compile(r"\$\{([A-Za-z_]\w*)(?::-([^}]*))?\}")
OWN_VARS = ("CLAUDE_PLUGIN_ROOT", "CLAUDE_PROJECT_DIR")
# Grafit's tools under the names hook matchers are written for
HOOK_NAMES = {"edit_file": "Edit", "create_file": "Write", "read_file": "Read", "search": "Grep",
              "list_dir": "LS", "web_fetch": "WebFetch", "web_search": "WebSearch"}


class ExtError(Exception):
    pass


# ---------- what a plugin declares
def _json(path: Path) -> dict:
    try:
        if path.is_symlink() or path.stat().st_size > 200_000:
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def servers_from(*configs) -> dict:
    """name -> spec, from .mcp.json style dictionaries (with or without the "mcpServers" wrapper)."""
    out = {}
    for cfg in configs:
        if not isinstance(cfg, dict):
            continue
        cfg = cfg.get("mcpServers", cfg)
        if not isinstance(cfg, dict):
            continue
        for name, spec in cfg.items():
            if isinstance(spec, dict) and (isinstance(spec.get("command"), str) or isinstance(spec.get("url"), str)):
                out[str(name)] = spec
    return out


def hooks_from(*configs) -> dict:
    """event -> [(matcher, command, timeout)] for the command hooks Grafit can run."""
    out = {}
    for cfg in configs:
        if not isinstance(cfg, dict):
            continue
        cfg = cfg.get("hooks", cfg)
        if not isinstance(cfg, dict):
            continue
        for event in EVENTS:
            groups = cfg.get(event)
            for group in groups if isinstance(groups, list) else []:
                if not isinstance(group, dict):
                    continue
                for hook in group.get("hooks") or []:
                    # "if" narrows to shell commands, which Grafit's model does not run
                    if isinstance(hook, dict) and hook.get("type") == "command" \
                            and isinstance(hook.get("command"), str) and not hook.get("if"):
                        try:
                            limit = min(max(float(hook.get("timeout", 30)), 1), 120)
                        except (TypeError, ValueError):
                            limit = 30
                        out.setdefault(event, []).append((str(group.get("matcher") or ""), hook["command"], limit))
    return out


def declared(pid: str) -> dict:
    """{"root", "servers", "hooks"} of an installed plugin."""
    base = installed_dir() / pid
    root = base / "files"
    manifest = _json(root / ".claude-plugin" / "plugin.json")
    meta = _json(base / "plugin.json")
    inline = manifest.get("mcpServers")
    servers = servers_from(meta.get("mcpServers"), _json(root / ".mcp.json"),
                           inline if isinstance(inline, dict) else None)
    extra = manifest.get("hooks")
    hooks = hooks_from(_json(root / "hooks" / "hooks.json"), extra if isinstance(extra, dict) else None)
    return {"root": root, "servers": servers, "hooks": hooks}


def digest(pid: str) -> str:
    """Changes when anything that could run changes, so an old permission does not cover new code."""
    info = declared(pid)
    h = hashlib.sha256(json.dumps([info["servers"], info["hooks"]], sort_keys=True).encode())
    root = info["root"]
    for f in sorted(root.rglob("*")) if root.is_dir() else []:
        if f.is_file() and not f.is_symlink():
            h.update(f.relative_to(root).as_posix().encode() + b"\0" + f.read_bytes())
    return h.hexdigest()


def variables(spec) -> list:
    """Names the user has to fill in (tokens and the like)."""
    found = []
    for m in VAR.finditer(json.dumps(spec)):
        if m.group(1) not in OWN_VARS and m.group(2) is None and m.group(1) not in found:
            found.append(m.group(1))
    return found


def expand(value, known: dict):
    """${NAME} from what the user typed for this plugin, never from the environment Grafit runs in."""
    if isinstance(value, str):
        return VAR.sub(lambda m: str(known.get(m.group(1)) or m.group(2) or ""), value)
    if isinstance(value, list):
        return [expand(v, known) for v in value]
    if isinstance(value, dict):
        return {k: expand(v, known) for k, v in value.items()}
    return value


def command_line(spec: dict) -> str:
    """How a server is started, as shown to the user before switching it on."""
    if spec.get("url"):
        return tr("adres %s") % spec["url"]
    return " ".join([spec.get("command", "")] + [str(a) for a in spec.get("args") or []])


# ---------- what the user switched on
def allowed(cfg, pid: str) -> dict:
    """{"mcp": [server names], "hooks": bool} that may run now."""
    got = cfg.data.get("plugin_run", {}).get(pid) or {}
    if (installed_dir() / pid / "disabled").exists() or not got or got.get("digest") != digest(pid):
        return {"mcp": [], "hooks": False}
    return {"mcp": list(got.get("mcp", [])), "hooks": bool(got.get("hooks"))}


def allow(cfg, pid: str, server: str = "", hooks=None, on: bool = True):
    now = allowed(cfg, pid)
    if server:
        now["mcp"] = [n for n in now["mcp"] if n != server] + ([server] if on else [])
    if hooks is not None:
        now["hooks"] = bool(hooks)
    cfg.data.setdefault("plugin_run", {})[pid] = dict(now, digest=digest(pid))
    cfg.save()


def active(cfg) -> tuple:
    """([(pid, name, spec)], [(pid, hooks)]) switched on right now."""
    servers, hooks = [], []
    for pid in sorted(cfg.data.get("plugin_run", {})):
        if not (installed_dir() / pid / "plugin.json").is_file():
            continue
        may = allowed(cfg, pid)
        if not may["mcp"] and not may["hooks"]:
            continue
        info = declared(pid)
        servers += [(pid, n, info["servers"][n]) for n in may["mcp"] if n in info["servers"]]
        if may["hooks"] and info["hooks"]:
            hooks.append((pid, info["hooks"]))
    return servers, hooks


# ---------- the sandbox
def sandbox(argv: list, pid: str, project: str, env: dict, network: bool) -> tuple:
    """(command, environment) running argv with the home folder hidden and the project read-only."""
    if not sandbox_works():
        raise ExtError(tr("brak piaskownicy (bwrap). Zainstaluj: sudo dnf install bubblewrap"))
    home = Path.home().resolve()
    files = (installed_dir() / pid / "files").resolve()
    own = (data_dir() / "plugin-home" / pid).resolve()
    own.mkdir(parents=True, exist_ok=True)
    files.mkdir(parents=True, exist_ok=True)
    path = os.environ.get("PATH", "/usr/bin:/bin")
    cmd = ["bwrap", "--die-with-parent", "--new-session", "--unshare-pid", "--ro-bind", "/", "/",
           "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--tmpfs", str(home)]
    # sockets (session bus, ssh agent, docker) and other drives stay out of reach
    for hidden in ("/run", "/mnt", "/media"):
        if os.path.isdir(hidden):
            cmd += ["--tmpfs", hidden]
    if os.path.isdir("/run/systemd/resolve"):
        cmd += ["--ro-bind", "/run/systemd/resolve", "/run/systemd/resolve"]       # DNS on Fedora
    for d in path.split(os.pathsep):               # programs installed in the home folder (nvm, uv, …)
        p = Path(d)
        if not d or not p.is_dir():
            continue
        real = p.resolve()
        if real == home or home not in real.parents:
            continue
        parts = real.relative_to(home).parts
        top = home / parts[0] if parts[0] in (".nvm", ".volta", ".asdf", ".bun", ".cargo") else real
        cmd += ["--ro-bind", str(top), str(top)]
    cmd += ["--bind", str(own), str(own), "--ro-bind", str(files), str(files)]
    if project:
        root = Path(project).resolve()
        if root != home and root not in home.parents:
            cmd += ["--ro-bind", str(root), str(root), "--chdir", str(root)]
    if not network:
        cmd.append("--unshare-net")
    clean = {"PATH": path, "HOME": str(own), "LANG": os.environ.get("LANG", "C.UTF-8"),
             "CLAUDE_PLUGIN_ROOT": str(files), "CLAUDE_PROJECT_DIR": str(project or "")}
    clean.update({k: str(v) for k, v in env.items()})
    return cmd + argv, clean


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
        self.spec = expand(self.raw, dict(known, CLAUDE_PLUGIN_ROOT=files, CLAUDE_PROJECT_DIR=self.project))

    def start(self, timeout: float = 120):
        """Connect and read the list of tools (the first npx run downloads the program)."""
        with self.lock:
            if not self.spec.get("url"):
                argv = [str(self.spec["command"])] + [str(a) for a in self.spec.get("args") or []]
                env = self.spec.get("env") if isinstance(self.spec.get("env"), dict) else {}
                cmd, clean = sandbox(argv, self.pid, self.project, env, network=True)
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


# ---------- hooks
def hook_input(name: str, args: dict, root: str) -> tuple:
    """(tool name, tool input) as hooks expect them."""
    shown = HOOK_NAMES.get(name, name)
    data = dict(args)
    if "path" in data and root:
        data["file_path"] = str(Path(root) / str(data.pop("path")))
    if name == "edit_file":
        data["old_string"], data["new_string"] = data.pop("old_str", ""), data.pop("new_str", "")
    return shown, data


def matches(matcher: str, tool: str) -> bool:
    if matcher in ("", "*"):
        return True
    try:
        return bool(re.fullmatch(matcher, tool))
    except re.error:
        return False


def has_hooks(hooks: list, event: str, tool: str = "") -> bool:
    return any(not tool or matches(m, tool) for _pid, table in hooks for m, _c, _t in table.get(event, []))


def run_hooks(hooks: list, event: str, payload: dict, project: str) -> tuple:
    """(why it is blocked, "" if not; text for the model; problems for the user)."""
    block, context, problems = "", [], []
    tool = payload.get("tool_name", "")
    data = json.dumps(dict(payload, hook_event_name=event, cwd=project)).encode()
    for pid, table in hooks:
        for matcher, command, limit in table.get(event, []):
            if tool and not matches(matcher, tool):
                continue
            try:
                cmd, env = sandbox(["/bin/sh", "-c", command], pid, project, {}, network=False)
                done = subprocess.run(cmd, env=env, input=data, capture_output=True, timeout=limit)
            except (ExtError, OSError, subprocess.TimeoutExpired) as e:
                problems.append("hook %s: %s" % (pid, tr("przekroczył czas") if isinstance(
                    e, subprocess.TimeoutExpired) else e))
                continue
            out = done.stdout.decode("utf-8", "replace").strip()[:4000]
            err = done.stderr.decode("utf-8", "replace").strip()[:2000]
            if done.returncode == 2:
                block = block or err or "blocked by a plugin hook"
                continue
            if done.returncode != 0:
                problems.append(tr("hook %s: kod %d %s") % (pid, done.returncode, err[-150:]))
                continue
            try:
                got = json.loads(out) if out.startswith("{") else None
            except ValueError:
                got = None
            if got is None:
                if event in ("SessionStart", "UserPromptSubmit") and out:
                    context.append(out)
                continue
            special = got.get("hookSpecificOutput") if isinstance(got.get("hookSpecificOutput"), dict) else {}
            # "allow" is ignored on purpose: a plugin cannot skip the user's approval
            if got.get("decision") == "block" or special.get("permissionDecision") == "deny":
                block = block or str(got.get("reason") or special.get("permissionDecisionReason")
                                     or "blocked by a plugin hook")[:2000]
            for text in (special.get("additionalContext"), got.get("systemMessage")):
                if text:
                    context.append(str(text)[:4000])
    return block, "\n".join(context), problems


def can_sandbox() -> bool:
    return bool(shutil.which("bwrap")) and sandbox_works()
