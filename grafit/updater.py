"""Updates from the GitHub repository (main branch). Nothing is installed without a click."""
import io
import os
import re
import shutil
import urllib.request
import zipfile
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import QCheckBox, QLabel, QPushButton, QVBoxLayout, QWidget

from . import __version__
from .paths import data_dir

REPO = "kostek415contact-hash/Grafit"
VERSION_URL = "https://raw.githubusercontent.com/%s/main/grafit/__init__.py" % REPO
ZIP_URL = "https://github.com/%s/archive/refs/heads/main.zip" % REPO
APP_ROOT = Path(__file__).resolve().parent.parent


def parse_version(text: str):
    m = re.search(r'__version__\s*=\s*"(\d+(?:\.\d+)*)"', text)
    return m.group(1) if m else None


def newer(a: str, b: str) -> bool:
    return tuple(map(int, a.split("."))) > tuple(map(int, b.split(".")))


def fetch(url: str, limit: int = 30_000_000) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Grafit"}), timeout=30) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("plik aktualizacji jest zbyt duży")
    return data


def install(zip_bytes: bytes, app_root: Path, backup_dir: Path) -> str:
    """Replace the application files with the archive's. Returns the installed version."""
    app_root = Path(app_root)
    if (app_root / ".git").exists():
        raise ValueError("to katalog git, zaktualizuj przez „git pull”")
    if not os.access(app_root, os.W_OK):
        raise ValueError("brak prawa zapisu w %s" % app_root)
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        marker = [n for n in z.namelist() if n.endswith("grafit/__init__.py") and n.count("/") <= 2]
        if not marker:
            raise ValueError("w archiwum nie ma aplikacji Grafit")
        prefix = marker[0][:-len("grafit/__init__.py")]
        version = parse_version(z.read(marker[0]).decode("utf-8", "replace"))
        files = {}
        for n in z.namelist():
            rel = n[len(prefix):]
            if not n.startswith(prefix) or n.endswith("/") or not rel:
                continue
            if rel.startswith("/") or ".." in Path(rel).parts:
                raise ValueError("podejrzana ścieżka w archiwum: %s" % rel)
            if rel.startswith("grafit/") or rel in ("install.sh", "README.md", "ROADMAP.md", "pyproject.toml"):
                files[rel] = z.read(n)
    for rel, data in files.items():
        if rel.endswith(".py"):
            compile(data, rel, "exec")            # never install a file that cannot even load
    if (app_root / "grafit").is_dir():
        shutil.rmtree(backup_dir, ignore_errors=True)
        shutil.copytree(app_root / "grafit", backup_dir)
    for rel, data in files.items():
        dst = app_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(dst.name + ".new")
        tmp.write_bytes(data)
        os.replace(tmp, dst)
    return version or "?"


class UpdateWorker(QThread):
    checked = pyqtSignal(str, str)           # latest version ("" on error), error
    installed = pyqtSignal(str, str)         # installed version ("" on error), error

    def __init__(self, do_install=False):
        super().__init__()
        self.do_install = do_install

    def run(self):
        try:
            if self.do_install:
                v = install(fetch(ZIP_URL), APP_ROOT, data_dir() / "backup")
                self.installed.emit(v, "")
            else:
                v = parse_version(fetch(VERSION_URL, 100_000).decode("utf-8", "replace"))
                self.checked.emit(v or "", "" if v else "brak numeru wersji w repozytorium")
        except Exception as e:  # noqa: BLE001
            msg = "w repozytorium nie ma jeszcze plików aplikacji" if "404" in str(e) else str(e)
            (self.installed if self.do_install else self.checked).emit("", msg)


_ACTIVE = set()


def start_worker(worker: UpdateWorker):
    _ACTIVE.add(worker)
    worker.finished.connect(lambda: _ACTIVE.discard(worker))
    worker.start()


class UpdatePanel(QWidget):
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Zainstalowana wersja: %s" % __version__))
        v.addWidget(QLabel("Źródło: github.com/%s (gałąź main)" % REPO))
        self.status = QLabel("")
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        self.btn_check = QPushButton("Sprawdź aktualizacje")
        self.btn_check.clicked.connect(self.check)
        self.btn_install = QPushButton("Pobierz i zainstaluj", objectName="primary")
        self.btn_install.clicked.connect(self.run_install)
        self.btn_install.hide()
        self.auto = QCheckBox("Sprawdzaj przy starcie (instalacja zawsze po kliknięciu)")
        self.auto.setChecked(bool(cfg.data.get("check_updates", True)))
        self.auto.toggled.connect(self._auto)
        for w in (self.btn_check, self.btn_install, self.auto):
            v.addWidget(w)
        v.addStretch(1)

    def _auto(self, on):
        self.cfg.data["check_updates"] = bool(on)
        self.cfg.save()

    def check(self):
        self.status.setText("Sprawdzam…")
        w = UpdateWorker()
        w.checked.connect(self._checked)
        start_worker(w)

    def _checked(self, latest, error):
        if error:
            self.status.setText("Nie udało się sprawdzić: " + error)
            return
        is_new = newer(latest, __version__)
        self.status.setText("Dostępna wersja %s." % latest if is_new else "Masz najnowszą wersję.")
        self.btn_install.setVisible(is_new)

    def run_install(self):
        self.btn_install.setEnabled(False)
        self.status.setText("Pobieram…")
        w = UpdateWorker(do_install=True)
        w.installed.connect(self._installed)
        start_worker(w)

    def _installed(self, version, error):
        self.btn_install.setEnabled(True)
        if error:
            self.status.setText("Nie zainstalowano: " + error)
        else:
            self.btn_install.hide()
            self.status.setText("Zainstalowano %s. Zamknij i uruchom Grafit ponownie." % version)
