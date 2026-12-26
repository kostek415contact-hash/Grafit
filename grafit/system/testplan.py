"""The test list from docs/testy.md and the results you mark."""
import json
import re
from dataclasses import dataclass, field

from .. import __version__
from ..core.paths import data_dir
from .updater import APP_ROOT
from ..core.config import atomic_write_json

CASE = re.compile(r"^### +(T\d+) +(.+)$")
RESULTS = {"ok": "✓", "bad": "✗", "skip": "–"}


@dataclass
class Case:
    ident: str
    section: str
    title: str
    body: list = field(default_factory=list)
    prompts: list = field(default_factory=list)


def parse(text: str) -> list:
    """Cases in file order. A fenced block is a prompt to copy; everything else is the description."""
    out, section, fence = [], "", None
    for line in text.splitlines():
        if fence is not None:
            if line.startswith("```"):
                out[-1].prompts.append("\n".join(fence))
                fence = None
            else:
                fence.append(line)
            continue
        m = CASE.match(line)
        if m:
            out.append(Case(m.group(1), section, m.group(2).strip()))
        elif line.startswith("## "):
            section = line[3:].strip()
        elif out and out[-1].section == section:
            if line.startswith("```"):
                fence = []
            else:
                out[-1].body.append(line)
    return out


def load() -> list:
    try:
        return parse((APP_ROOT / "docs" / "testy.md").read_text(encoding="utf-8"))
    except (OSError, UnicodeError):
        return []


def results_path():
    return data_dir() / "testy.json"


def results() -> dict:
    """{ident: {"result", "note", "version"}}"""
    try:
        data = json.loads(results_path().read_text(encoding="utf-8"))
        return {k: v for k, v in data.items() if isinstance(v, dict)}
    except (OSError, ValueError, AttributeError):
        return {}


def mark(ident: str, result: str, note: str):
    data = results()
    old = data.get(ident) or {}
    if result == "ok" and old.get("version") != __version__ and note.strip() == old.get("note"):
        note = ""                                     # it works now: the old complaint no longer applies
    data[ident] = {"result": result, "note": note.strip(), "version": __version__}
    atomic_write_json(results_path(), data)


def summary(cases: list) -> str:
    done = results()
    lines = []
    for c in cases:
        r = done.get(c.ident)
        if r:
            note = " — " + r["note"] if r.get("note") else ""
            lines.append("%s %s %s (%s)%s" % (RESULTS.get(r.get("result"), "?"), c.ident, c.title,
                                              r.get("version", "?"), note))
    lines.append("%d / %d" % (len(lines), len(cases)))
    return "\n".join(lines)
