"""@file mentions: completion list and attaching file contents to a message."""
import base64
import os
import re
from pathlib import Path

from . import pdftext
from .project import Project, ToolError

AT = re.compile(r"(?<![\w@])@")       # also right after "?" or "(", not inside an e-mail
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


def match(files: list, query: str, limit: int = 300) -> list:
    q = query.casefold()

    def rank(rel):
        name = rel.rsplit("/", 1)[-1].casefold()
        if name.startswith(q):
            return 0
        if q in name:
            return 1
        return 2 if q in rel.casefold() else None
    hits = [(rank(f), f.startswith(".") or "/." in f, len(f) if q else 0, f) for f in files]
    return [h[-1] for h in sorted(h for h in hits if h[0] is not None)][:limit]


def expand(text: str, project: Project | None):
    """(text for the model, list of attached paths). Unknown or outside paths stay as typed."""
    if project is None:
        return text, []
    blocks, names, left = [], [], TOTAL
    for options in candidates(text):
        for token in options:
            try:
                p = project.resolve(token)
                if p.is_file() and p.suffix.lower() == ".pdf":
                    data = pdftext.extract(p).encode("utf-8")
                    break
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


IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".bmp": "image/bmp",
               ".gif": "image/gif"}
MAX_IMAGE = 8_000_000


def images_in(text: str, project: Project) -> list:
    """Image files of the project named with @ in a message."""
    out = []
    for options in candidates(text):
        for token in options:
            try:
                p = project.resolve(token)
                if p.suffix.lower() in IMAGE_TYPES and p.is_file() and p.stat().st_size <= MAX_IMAGE:
                    out.append(p)
                    break
            except (ToolError, OSError):
                continue
    return out


def pictures_of(message: dict, project: Project) -> list:
    """Pictures of one message: the attached ones first, then those named with @."""
    out = []
    for rel in message.get("images", []):
        try:
            p = project.resolve(rel)
            if p.suffix.lower() in IMAGE_TYPES and p.is_file() and p.stat().st_size <= MAX_IMAGE:
                out.append(p)
        except (ToolError, OSError):
            continue
    named = images_in(message.get("display", message.get("content", "")), project)
    return out + [p for p in named if p not in out]


def with_images(api: list, history: list, project: Project) -> list:
    """Add the pictures of the latest user message to the request (stored history stays text)."""
    last = next((m for m in reversed(history) if m["role"] == "user"), None)
    index = next((i for i in range(len(api) - 1, -1, -1) if api[i]["role"] == "user"), None)
    if last is None or index is None:
        return api
    parts = []
    for p in pictures_of(last, project):
        data = base64.b64encode(p.read_bytes()).decode("ascii")
        parts.append({"type": "image_url", "image_url": {"url": "data:%s;base64,%s" % (IMAGE_TYPES[p.suffix.lower()], data)}})
    if not parts:
        return api
    out = list(api)
    out[index] = dict(api[index], content=[{"type": "text", "text": api[index]["content"]}] + parts)
    return out
