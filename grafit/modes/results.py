"""What the automatic tests made: every test starts with a fresh project, so its files are copied aside."""
import shutil
import time
import zipfile
from pathlib import Path

from . import catalog

MARK = ".grafit-results"          # a folder of one run: a subfolder per test, each a small project
# worth sending to someone: the design the model wrote, the board, its pictures, prop scripts and meshes
SEND = ("Tools", "pcb", "props", "generated", ".grafit/previews")


def home(test_folder: Path) -> Path:
    return test_folder.with_name(test_folder.name + "-wyniki")


def new_run(test_folder: Path) -> Path:
    return home(test_folder) / time.strftime("%Y%m%d-%H%M%S")


def latest(test_folder: Path) -> Path | None:
    try:
        runs = sorted(p for p in home(test_folder).iterdir() if (p / MARK).is_file())
    except OSError:
        return None
    return runs[-1] if runs else None


def clear(test_folder: Path) -> None:
    """Remove the kept files of earlier runs and their zips. Only folders that keep() marked."""
    try:
        runs = [p for p in home(test_folder).iterdir() if (p / MARK).is_file() and not p.is_symlink()]
    except OSError:
        return
    for run in runs:
        shutil.rmtree(run, ignore_errors=True)
        run.with_suffix(".zip").unlink(missing_ok=True)


def keep(project: Path, run: Path, ident: str) -> bool:
    """Copy the test's project into the run when it made something (also a design that gave no board)."""
    made = bool(catalog.items(project)) or any(
        p.is_file() for name in ("Tools", "pcb", "props") for p in (project / name).rglob("*"))
    if not made:
        return False
    run.mkdir(parents=True, exist_ok=True)
    (run / MARK).write_text("Grafit\n", encoding="utf-8")
    shutil.copytree(project, run / ident, symlinks=True, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns(".git", "__pycache__", "backups"))
    return True


def pack(run: Path) -> Path:
    """One zip next to the run, small enough to attach to a message."""
    target = run.with_suffix(".zip")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for test in sorted(p for p in run.iterdir() if p.is_dir()):
            for name in SEND:
                for f in sorted((test / name).rglob("*")):
                    if f.is_file() and not f.is_symlink():
                        z.write(f, f.relative_to(run))
    return target
