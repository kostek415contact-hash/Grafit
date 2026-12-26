"""What a plugin declares (MCP servers, hooks) and what you allowed it to run."""
import hashlib
import json
import re
from pathlib import Path

from .plugins import installed_dir
from ..core.i18n import tr

EVENTS = ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop")
VAR = re.compile(r"\$\{([A-Za-z_]\w*)(?::-([^}]*))?\}")
OWN_VARS = ("CLAUDE_PLUGIN_ROOT", "CLAUDE_PROJECT_DIR")
# Grafit's tools under the names hook matchers are written for
HOOK_NAMES = {"edit_file": "Edit", "create_file": "Write", "read_file": "Read", "search": "Grep",
              "list_dir": "LS", "web_fetch": "WebFetch", "web_search": "WebSearch"}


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
