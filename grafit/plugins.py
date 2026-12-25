"""Claude Code style extensions: slash commands and skills (text only; no hooks, no MCP)."""
import os
import re
from pathlib import Path

from .paths import data_dir


def installed_dir() -> Path:
    """Plugins added from the plugin centre (kept apart from ~/.claude, so Claude Code is not touched)."""
    d = data_dir() / "plugins"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _front(text: str) -> tuple:
    """(front matter fields, body)."""
    m = re.match(r"\A---\s*\n(.*?)\n---\s*\n?", text, re.S)
    if not m:
        return {}, text
    meta, folded = {}, ""
    for line in m.group(1).splitlines():
        if folded and line.startswith((" ", "\t")):          # "description: >" goes on below
            meta[folded] = (meta[folded] + " " + line.strip()).strip()
            continue
        folded = ""
        key, sep, value = line.partition(":")
        if sep:
            meta[key.strip()] = value.strip().strip("\"'")
            if value.strip() in (">", "|", ">-", "|-"):
                folded = key.strip()
                meta[folded] = ""
    return meta, text[m.end():]


def _bases(project_root):
    """Installed plugins, then the user folder, then the project: a later entry with the same name wins."""
    out = []
    for d in sorted(installed_dir().glob("*")):
        if d.is_dir() and not d.name.startswith(".") and not (d / "disabled").exists():
            out.append((d, Path(os.path.realpath(d))))
    out.append((Path.home() / ".claude", None))
    if project_root:
        root = Path(os.path.realpath(project_root))
        out.append((root / ".claude", root))
    return out


def _read(path: Path, root):
    real = Path(os.path.realpath(path))
    if root is not None and root not in real.parents:      # a project file may not link outside
        return None
    try:
        if real.stat().st_size > 100_000:
            return None
        return real.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def commands(project_root=None) -> dict:
    out = {}
    for base, root in _bases(project_root):
        for f in sorted((base / "commands").glob("**/*.md"))[:200]:
            text = _read(f, root)
            if text is None:
                continue
            meta, body = _front(text)
            out[f.stem] = {"description": meta.get("description", ""), "body": body.strip()}
    return out


def expand(text: str, available: dict):
    """(prompt for the model, command name) for '/name arguments', else (text, '')."""
    m = re.match(r"\A/([\w:.-]+)(?:\s+(.*))?\Z", text, re.S)
    if not m or m.group(1) not in available:
        return text, ""
    body, args = available[m.group(1)]["body"], (m.group(2) or "").strip()
    if "$ARGUMENTS" in body:
        return body.replace("$ARGUMENTS", args), m.group(1)
    return body + ("\n\n" + args if args else ""), m.group(1)


def skills(project_root=None) -> dict:
    out = {}
    for base, root in _bases(project_root):
        for f in sorted((base / "skills").glob("*/SKILL.md"))[:100]:
            text = _read(f, root)
            if text is None:
                continue
            meta, body = _front(text)
            out[meta.get("name") or f.parent.name] = {"description": meta.get("description", "")[:200], "body": body}
    return out


SKILL_SCHEMA = {"type": "function", "function": {
    "name": "use_skill", "description": "Load the instructions of a skill listed in the system prompt.",
    "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}}}
