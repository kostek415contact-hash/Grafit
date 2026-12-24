"""@file mentions: completion list and attaching file contents to a message."""
import os
import re
from pathlib import Path

from .project import Project, ToolError

MENTION = re.compile(r"(?<!\S)@([^\s@]+)")
PER_FILE, TOTAL = 6000, 12000


def list_files(project: Project, cap: int = 5000) -> list:
    out = []
    for dp, dn, fn in os.walk(project.root):
        dn[:] = sorted(d for d in dn if not project.is_ignored_dir(d))
        for f in sorted(fn):
            out.append(project.rel(Path(dp) / f))
            if len(out) >= cap:
                return out
    return out


def match(files: list, query: str, limit: int = 8) -> list:
    q = query.casefold()

    def rank(rel):
        name = rel.rsplit("/", 1)[-1].casefold()
        if name.startswith(q):
            return 0
        if q in name:
            return 1
        return 2 if q in rel.casefold() else None
    hits = [(rank(f), len(f), f) for f in files]
    return [f for r, _, f in sorted(h for h in hits if h[0] is not None)][:limit]


def expand(text: str, project: Project | None):
    """(text for the model, list of attached paths). Unknown or outside paths stay as typed."""
    if project is None:
        return text, []
    blocks, names, left = [], [], TOTAL
    for token in MENTION.findall(text):
        token = token.rstrip(".,;:!?)")
        try:
            p = project.resolve(token)
            if not p.is_file() or p.stat().st_size > 2_000_000:
                continue
            data = p.read_bytes()
        except (ToolError, OSError):
            continue
        rel = project.rel(p)
        if b"\0" in data[:8192] or rel in names or left <= 0:
            continue
        body = data.decode("utf-8", "replace")
        cap = min(PER_FILE, left)
        note = "\n[file continues, use read_file for the rest]" if len(body) > cap else ""
        blocks.append("Attached file %s:\n```\n%s%s\n```" % (rel, body[:cap], note))
        names.append(rel)
        left -= min(len(body), cap)
    return ("\n\n".join([text] + blocks) if blocks else text), names
