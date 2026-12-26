"""Updates from the GitHub repository (main branch). Nothing is installed without a click."""
import io
import os
import re
import shutil
import subprocess
import urllib.request
import zipfile
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

from .. import __version__
from ..core.paths import data_dir
from ..core.i18n import LANG, tr

REPO = "kostek415contact-hash/Grafit"
VERSION_URL = "https://raw.githubusercontent.com/%s/main/grafit/__init__.py" % REPO
ZIP_URL = "https://github.com/%s/archive/refs/heads/main.zip" % REPO
CHANGELOG_URL = "https://raw.githubusercontent.com/%s/main/%s" % (REPO, "CHANGELOG.en.md" if LANG == "en" else "CHANGELOG.md")
APP_ROOT = Path(__file__).resolve().parents[2]
RPM_URL = "https://github.com/%s/releases/download/v{v}/grafit-{v}-1.noarch.rpm" % REPO


def is_system_install() -> bool:
    """Installed by RPM: files are not ours to overwrite, updates come as a new RPM."""
    return not os.access(APP_ROOT, os.W_OK)


def download_rpm(version: str, folder: Path) -> Path:
    if not re.fullmatch(r"\d+(\.\d+)*", version):
        raise ValueError(tr("zły numer wersji"))
    data = fetch(RPM_URL.format(v=version))
    if data[:4] != b"\xed\xab\xee\xdb":
        raise ValueError(tr("pobrany plik nie jest paczką RPM"))
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / ("grafit-%s-1.noarch.rpm" % version)
    path.write_bytes(data)
    return path


def install_rpm(path: Path) -> str:
    """Install with the system's password prompt. Returns "" or why it did not happen."""
    if not shutil.which("pkexec"):
        return tr("brak pkexec")
    try:
        r = subprocess.run(["pkexec", "dnf", "install", "-y", str(path)], capture_output=True, text=True,
                           timeout=900)
    except (OSError, subprocess.TimeoutExpired) as e:
        return str(e)
    if r.returncode in (126, 127):
        return tr("nie podano hasła")
    if r.returncode:
        return "dnf: " + ((r.stderr or r.stdout).strip().splitlines() or [tr("błąd %d") % r.returncode])[-1][:200]
    return ""


def downloads_dir() -> Path:
    for name in ("Pobrane", "Downloads"):
        if (Path.home() / name).is_dir():
            return Path.home() / name
    return Path.home() / "Downloads"


def parse_version(text: str):
    m = re.search(r'__version__\s*=\s*"(\d+(?:\.\d+)*)"', text)
    return m.group(1) if m else None


def newer(a: str, b: str) -> bool:
    return tuple(map(int, a.split("."))) > tuple(map(int, b.split(".")))


def fetch(url: str, limit: int = 30_000_000) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Grafit"}), timeout=30) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError(tr("plik aktualizacji jest zbyt duży"))
    return data


def install(zip_bytes: bytes, app_root: Path, backup_dir: Path) -> str:
    """Replace the application files with the archive's. Returns the installed version."""
    app_root = Path(app_root)
    if (app_root / ".git").exists():
        raise ValueError(tr("to katalog git, zaktualizuj przez „git pull”"))
    if not os.access(app_root, os.W_OK):
        raise ValueError(tr("brak prawa zapisu w %s") % app_root)
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        marker = [n for n in z.namelist() if n.endswith("grafit/__init__.py") and n.count("/") <= 2]
        if not marker:
            raise ValueError(tr("w archiwum nie ma aplikacji Grafit"))
        prefix = marker[0][:-len("grafit/__init__.py")]
        version = parse_version(z.read(marker[0]).decode("utf-8", "replace"))
        files = {}
        for n in z.namelist():
            rel = n[len(prefix):]
            if not n.startswith(prefix) or n.endswith("/") or not rel:
                continue
            if rel.startswith("/") or ".." in Path(rel).parts:
                raise ValueError(tr("podejrzana ścieżka w archiwum: %s") % rel)
            if rel.startswith("grafit/") or rel in ("install.sh", "README.md", "README.pl.md", "ROADMAP.md", "LICENSE", "CHANGELOG.md", "CHANGELOG.en.md",
                                                      "pyproject.toml") \
                    or rel.startswith("docs/") and rel.endswith((".md", ".png")):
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
    checked = pyqtSignal(str, str, str)      # latest version ("" on error), error, changelog
    installed = pyqtSignal(str, str)         # installed version ("" on error), error
    manual = pyqtSignal(str, str)            # command to run by hand, why

    def __init__(self, do_install=False, rpm_version=""):
        super().__init__()
        self.do_install = do_install
        self.rpm_version = rpm_version

    def run(self):
        try:
            if self.rpm_version:
                path = download_rpm(self.rpm_version, downloads_dir())
                problem = install_rpm(path)
                if problem:
                    self.manual.emit('sudo dnf install "%s"' % path, problem)
                else:
                    self.installed.emit(self.rpm_version, "")
            elif self.do_install:
                v = install(fetch(ZIP_URL), APP_ROOT, data_dir() / "backup")
                self.installed.emit(v, "")
            else:
                v = parse_version(fetch(VERSION_URL, 100_000).decode("utf-8", "replace"))
                changelog = ""
                if v and newer(v, __version__):
                    try:
                        changelog = fetch(CHANGELOG_URL, 200_000).decode("utf-8", "replace")
                    except Exception:  # noqa: BLE001 - the list of changes is extra
                        pass
                self.checked.emit(v or "", "" if v else tr("brak numeru wersji w repozytorium"), changelog)
        except Exception as e:  # noqa: BLE001
            missing = (tr("paczka RPM nie jest jeszcze zbudowana, sprawdź zakładkę Actions") if self.rpm_version
                       else tr("w repozytorium nie ma jeszcze plików aplikacji"))
            msg = missing if "404" in str(e) else str(e)
            if self.do_install or self.rpm_version:
                self.installed.emit("", msg)
            else:
                self.checked.emit("", msg, "")


_ACTIVE = set()


def start_worker(worker: UpdateWorker):
    _ACTIVE.add(worker)
    worker.finished.connect(lambda: _ACTIVE.discard(worker))
    worker.start()
