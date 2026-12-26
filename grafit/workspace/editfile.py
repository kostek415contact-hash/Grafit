"""Files you edit yourself in the window. The model's blocks do not apply to you, only .git stays closed.

Nothing typed is lost: unsaved text is kept as a draft on disk, and the old file is copied aside before a save."""
import json
import time
from dataclasses import dataclass
from pathlib import Path

from ..core.paths import data_dir
from .project import Project, ToolError

MAX_SIZE = 1_500_000
BOM = b"\xef\xbb\xbf"


@dataclass
class Doc:
    text: str            # with "\n" line ends
    raw: bytes           # what was on disk when it was read
    crlf: bool
    bom: bool


class Changed(ToolError):
    """The file on disk is not the one that was opened."""


def _path(project: Project, rel: str) -> Path:
    path = project.resolve(rel)
    if ".git" in [part.lower() for part in path.relative_to(project.root).parts]:
        raise ToolError(".git is not edited here.")
    return path


def read(project: Project, rel: str) -> Doc:
    path = _path(project, rel)
    if not path.is_file():
        raise ToolError("Not a file: %s" % rel)
    if path.stat().st_size > MAX_SIZE:
        raise ToolError("File too large (over %.1f MB)." % (MAX_SIZE / 1_000_000))
    raw = path.read_bytes()
    body = raw[len(BOM):] if raw.startswith(BOM) else raw
    if b"\0" in body[:8192]:
        raise ToolError("Binary file.")
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:
        raise ToolError("Not a UTF-8 text file: saving it here could damage it.") from None
    return Doc(text.replace("\r\n", "\n"), raw, "\r\n" in text, raw.startswith(BOM))


def save(project: Project, rel: str, doc: Doc, text: str, force: bool = False) -> Doc:
    path = _path(project, rel)
    now = path.read_bytes() if path.is_file() else None
    if now != doc.raw and not force:
        raise Changed(rel)
    body = (text.replace("\n", "\r\n") if doc.crlf else text).encode("utf-8")
    body = BOM + body if doc.bom else body
    if now is not None and now != body:
        folder = project.ensure_kod() / "backups" / "editor"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / ("%s-%s" % (time.strftime("%Y%m%d-%H%M%S"), path.name))).write_bytes(now)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return Doc(text, body, doc.crlf, doc.bom)


# ---------- unsaved text
def _drafts_file() -> Path:
    return data_dir() / "drafts.json"


def drafts(project: Project) -> dict:
    """{path in the project: unsaved text}"""
    try:
        data = json.loads(_drafts_file().read_text(encoding="utf-8"))
        return dict(data.get(str(project.root), {}))
    except (OSError, ValueError, AttributeError):
        return {}


def keep_draft(project: Project, rel: str, text: str | None) -> None:
    """text None: forget it."""
    try:
        data = json.loads(_drafts_file().read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    mine = data.setdefault(str(project.root), {})
    if text is None:
        mine.pop(rel, None)
    else:
        mine[rel] = text
    if not mine:
        data.pop(str(project.root))
    try:
        _drafts_file().parent.mkdir(parents=True, exist_ok=True)
        _drafts_file().write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
