"""Restore points: before the model first changes a file in a request, its old content is kept in
.grafit/restore, so the whole request can be undone also after the app was closed."""
import json
import re
import shutil
import time
from pathlib import Path

from ..core.config import atomic_write_json
from .tool_types import _sha
from ..core.i18n import tr

KEEP = 30
NAME = re.compile(r"^\d{13,16}$")


def folder(project) -> Path:
    return project.ensure_kod() / "restore"


def new_id() -> str:
    return "%d" % int(time.time() * 1000)


def _read(point: Path) -> dict:
    try:
        data = json.loads((point / "point.json").read_text(encoding="utf-8"))
        return data if isinstance(data.get("files"), dict) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def record(project, point_id: str, title: str, rel: str, old: bytes | None, new: bytes):
    point = folder(project) / point_id
    point.mkdir(parents=True, exist_ok=True)
    data = _read(point) or {"title": title[:80], "time": time.strftime("%Y-%m-%d %H:%M"), "files": {}}
    entry = data["files"].get(rel)
    if entry is None:                                   # only the state from before the request
        entry = data["files"][rel] = {"copy": None}
        if old is not None:
            entry["copy"] = "%d.bin" % len(data["files"])
            (point / entry["copy"]).write_bytes(old)
    entry["after"] = _sha(new)
    atomic_write_json(point / "point.json", data)
    for stale in sorted(p for p in folder(project).iterdir() if NAME.match(p.name))[:-KEEP]:
        shutil.rmtree(stale, ignore_errors=True)


def points(project) -> list:
    """[(id, time, title, [files])], newest first."""
    base = project.root / ".grafit" / "restore"
    out = []
    if base.is_dir():
        for p in sorted(base.iterdir(), reverse=True):
            data = _read(p) if NAME.match(p.name) else {}
            if data:
                out.append((p.name, data.get("time", ""), data.get("title", ""), sorted(data["files"])))
    return out


def restore(project, point_id: str) -> tuple:
    """Bring the files back. What is there now becomes a new restore point, so this can be undone too.
    Returns (restored, [problems])."""
    if not NAME.match(point_id):
        raise ValueError(tr("zły punkt przywracania"))
    point = folder(project) / point_id
    data = _read(point)
    if not data:
        raise ValueError(tr("uszkodzony punkt przywracania"))
    done, problems, fresh = 0, [], new_id()
    for rel, entry in data["files"].items():
        try:
            path = project.resolve(rel)
            project.check_write(project.rel(path))
            old = None
            if entry.get("copy"):
                old = (point / Path(entry["copy"]).name).read_bytes()
            current = path.read_bytes() if path.is_file() else None
            if current == old:
                continue
            record(project, fresh, tr("Przed przywróceniem: ") + data.get("title", ""), rel, current,
                   old if old is not None else b"")
            if old is None:
                path.unlink(missing_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(old)
            done += 1
        except Exception as e:  # noqa: BLE001 - one protected or unreadable file must not stop the rest
            problems.append("%s: %s" % (rel, e))
    return done, problems
