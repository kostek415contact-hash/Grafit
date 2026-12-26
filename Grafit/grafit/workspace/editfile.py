"""Files you edit yourself in the window. The model's blocks do not apply to you, only .git stays closed.

Nothing typed is lost: unsaved text is kept as a draft on disk, and the old file is copied aside before a save."""
import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path

from ..core.i18n import tr
from ..core.paths import data_dir
from .project import Project, ToolError

MAX_SIZE = 1_500_000
BOM = b"\xef\xbb\xbf"


@dataclass
class Doc:
    text: str            # with "\n" line ends
    base: str            # which version on disk the text comes from ("": the file was not there)
    crlf: bool
    bom: bool


def stamp(raw: bytes | None) -> str:
    return "" if raw is None else hashlib.sha1(raw).hexdigest()


def gone() -> Doc:
    """A file that is no longer there but has unsaved text: saving makes it again."""
    return Doc("", "", False, False)


class Changed(ToolError):
    """The file on disk is not the one that was opened."""


def _path(project: Project, rel: str) -> Path:
    path = project.resolve(rel)
    if ".git" in [part.lower() for part in path.relative_to(project.root).parts]:
        raise ToolError(tr("Folderu .git nie edytuje się tutaj."))
    return path


def read(project: Project, rel: str) -> Doc:
    path = _path(project, rel)
    if not path.is_file():
        raise ToolError(tr("Nie ma takiego pliku: %s") % rel)
    if path.stat().st_size > MAX_SIZE:
        raise ToolError(tr("Plik jest za duży na edytor (ponad %.1f MB).") % (MAX_SIZE / 1_000_000))
    raw = path.read_bytes()
    body = raw[len(BOM):] if raw.startswith(BOM) else raw
    if b"\0" in body[:8192]:
        raise ToolError(tr("To plik binarny, nie tekstowy."))
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:
        raise ToolError(tr("To nie jest tekst UTF-8: zapis tutaj mógłby go uszkodzić.")) from None
    return Doc(text.replace("\r\n", "\n"), stamp(raw), "\r\n" in text, raw.startswith(BOM))


def save(project: Project, rel: str, doc: Doc, text: str, force: bool = False) -> Doc:
    path = _path(project, rel)
    now = path.read_bytes() if path.is_file() else None
    if stamp(now) != doc.base and not force:
        raise Changed(rel)
    body = (text.replace("\n", "\r\n") if doc.crlf else text).encode("utf-8")
    body = BOM + body if doc.bom else body
    if now is not None and now != body:
        folder = project.ensure_kod() / "backups" / "editor"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / ("%s-%s" % (time.strftime("%Y%m%d-%H%M%S"), path.name))).write_bytes(now)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return Doc(text, stamp(body), doc.crlf, doc.bom)


# ---------- unsaved text
def _drafts_file() -> Path:
    return data_dir() / "drafts.json"


def _load(project: Project) -> tuple:
    """(everything in the drafts file, the drafts of this project)"""
    try:
        data = json.loads(_drafts_file().read_text(encoding="utf-8"))
        mine = data.setdefault(str(project.root), {})
        if isinstance(mine, dict):
            return data, mine
    except (OSError, ValueError, AttributeError):
        pass
    return {str(project.root): {}}, {}


def drafts(project: Project) -> dict:
    """{path in the project: unsaved text}"""
    return {rel: d["text"] if isinstance(d, dict) else d for rel, d in _load(project)[1].items()}


def draft_base(project: Project, rel: str) -> str | None:
    """Which version on disk the draft was made from; None when not known."""
    d = _load(project)[1].get(rel)
    return d.get("base") if isinstance(d, dict) else None


def keep_draft(project: Project, rel: str, text: str | None, base: str = "") -> None:
    """text None: forget it."""
    data, _ = _load(project)
    mine = data.setdefault(str(project.root), {})
    if text is None:
        mine.pop(rel, None)
    else:
        mine[rel] = {"text": text, "base": base}
    if not mine:
        data.pop(str(project.root))
    try:
        _drafts_file().parent.mkdir(parents=True, exist_ok=True)
        _drafts_file().write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
