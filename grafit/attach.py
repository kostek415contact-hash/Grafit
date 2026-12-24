"""@file mentions: completion list and attaching file contents to a message."""
import os
import re
from pathlib import Path

from .project import Project, ToolError

AT = re.compile(r"(?<!\S)@")
MAX_WORDS = 12                       # unquoted paths with spaces: how many words may belong to one
PER_FILE, TOTAL = 6000, 12000


def quote(rel: str) -> str:
    return '@"%s"' % rel if " " in rel else "@" + rel


def candidates(text: str):
    """For every @: possible paths, longest first. @"a b.cs" is exact; @a b.cs is tried word by word."""
    for m in AT.finditer(text):
        rest = text[m.end():].split("\n", 1)[0]
        if rest.startswith('"'):
            end = rest.find('"', 1)
            if end > 1:
                yield [rest[1:end]]
            continue
        ends = [w.end() for w in re.finditer(r"\S+", rest)][:MAX_WORDS]
        yield [rest[:e].rstrip(".,;:!?)\"") for e in reversed(ends)]


def list_files(project: Project, cap: int = 40000) -> list:
    out = []
    for dp, dn, fn in os.walk(project.root):
        dn[:] = sorted(d for d in dn if not project.hidden(dp, d))
        for f in sorted(fn):
            if f.endswith(".meta"):
                continue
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
    for options in candidates(text):
        for token in options:
            try:
                p = project.resolve(token)
                if p.is_file() and p.stat().st_size <= 2_000_000:
                    data = p.read_bytes()
                    break
            except (ToolError, OSError):
                continue
        else:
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
