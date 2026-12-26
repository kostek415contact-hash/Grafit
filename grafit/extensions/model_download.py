"""The files of a model and fetching them to disk, part by part."""
import hashlib
import json
import os
import re
import shutil
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from PyQt6.QtCore import QThread, pyqtSignal

from ..core.i18n import tr
from . import hubnet, model_search, plugins_hub


def _safe_path(path: str) -> bool:
    return bool(path) and not path.startswith("/") and "\\" not in path \
        and all(part not in ("", ".", "..") for part in path.split("/"))


def model_files(repo: str) -> dict:
    """{"models": [{label, files, size}], "mmproj": [{label, files, size}]} of one repository."""
    if not plugins_hub.REPO.match(repo):
        raise ValueError(tr("zła nazwa repozytorium"))
    rows = json.loads(hubnet.fetch("%s/api/models/%s/tree/main?recursive=true" % (hubnet.HF, repo)))
    models, vision = {}, []
    for r in rows:
        path = str(r.get("path", ""))
        if r.get("type") != "file" or not path.lower().endswith(".gguf") or not _safe_path(path):
            continue
        lfs = r.get("lfs") or {}
        f = {"path": path, "size": int(lfs.get("size") or r.get("size") or 0), "sha": str(lfs.get("oid") or "")}
        name = path.rsplit("/", 1)[-1][:-5]
        if "mmproj" in name.lower():
            vision.append({"label": name, "files": [f], "size": f["size"]})
        elif not model_search.NOT_A_MODEL.search(path):
            key = re.sub(r"-\d{5}-of-\d{5}$", "", name)
            m = models.setdefault(key, {"label": key, "files": [], "size": 0})
            m["files"].append(f)
            m["size"] += f["size"]
    for m in models.values():
        m["files"].sort(key=lambda f: f["path"])
    return {"models": sorted(models.values(), key=lambda m: m["size"]),
            "mmproj": sorted(vision, key=lambda m: m["size"])}


def model_folder(models_dir: str, repo: str) -> Path:
    if not plugins_hub.REPO.match(repo):
        raise ValueError(tr("zła nazwa repozytorium"))
    owner, name = repo.split("/")
    return Path(models_dir).expanduser() / owner / name


class Download(QThread):
    """Files of one model, continued where an earlier attempt stopped and checked against their hash."""
    progress = pyqtSignal(object, object)     # bytes done, bytes of everything
    done = pyqtSignal(str, str)               # first model file ("" if not finished), error

    def __init__(self, repo: str, files: list, folder: Path):
        super().__init__()
        self.repo, self.files, self.folder = repo, files, Path(folder)
        self.total = sum(f["size"] for f in files)
        self.current = 0
        self.stop = threading.Event()

    def target(self, f: dict) -> Path:
        return self.folder / f["path"].rsplit("/", 1)[-1]

    def missing(self) -> int:
        out = 0
        for f in self.files:
            t = self.target(f)
            if not t.is_file():
                part = t.with_name(t.name + ".part")
                out += f["size"] - (part.stat().st_size if part.is_file() else 0)
        return max(0, out)

    def run(self):
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            (self.folder / ".grafit-repo").write_text(self.repo, encoding="utf-8")
            free = shutil.disk_usage(self.folder).free
            if self.missing() + 500_000_000 > free and self.total > 10_000_000:
                raise ValueError(tr("za mało miejsca na dysku: trzeba %.1f GB, wolne %.1f GB")
                                 % (self.missing() / 1024 ** 3, free / 1024 ** 3))
            for f in self.files:
                if not self._one(f):
                    self.done.emit("", "")
                    return
            self.done.emit(str(self.target(self.files[0])), "")
        except Exception as e:  # noqa: BLE001
            self.done.emit("", hubnet.reason(e))

    def _one(self, f: dict) -> bool:
        target = self.target(f)
        if target.is_file() and target.stat().st_size == f["size"]:
            self.current += f["size"]
            return True
        part = target.with_name(target.name + ".part")
        have = part.stat().st_size if part.is_file() else 0
        if have > f["size"]:
            have = 0
        digest = hashlib.sha256()
        if have:
            with open(part, "rb") as old:
                while chunk := old.read(4 << 20):
                    digest.update(chunk)
                    if self.stop.is_set():
                        return False
        if have < f["size"]:
            url = "%s/%s/resolve/main/%s" % (hubnet.HF, self.repo, urllib.parse.quote(f["path"]))
            with hubnet._open(url, {"Range": "bytes=%d-" % have} if have else None, 60) as r:
                if have and r.status != 206:              # the server starts from the beginning
                    have, digest = 0, hashlib.sha256()
                with open(part, "ab" if have else "wb") as out:
                    shown = 0
                    while chunk := r.read(1 << 20):
                        out.write(chunk)
                        digest.update(chunk)
                        have += len(chunk)
                        if have - shown >= 8 << 20 or have == f["size"]:
                            shown = have
                            self.progress.emit(self.current + have, self.total)
                        if self.stop.is_set():
                            return False
                        if have > f["size"]:
                            raise ValueError(tr("serwer wysłał więcej danych, niż zapowiedział"))
        if have != f["size"]:
            raise ValueError(tr("pobieranie przerwane; kliknij „Pobierz” jeszcze raz, żeby dokończyć"))
        if f.get("sha") and digest.hexdigest() != f["sha"]:
            part.unlink()
            raise ValueError(tr("plik jest uszkodzony (inna suma kontrolna); pobierz jeszcze raz"))
        os.replace(part, target)
        self.current += f["size"]
        return True
