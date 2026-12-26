"""Two models, one task: each works on its own copy of the project, and the results are put side by side."""
import shutil
import time
from pathlib import Path

from ..core.i18n import tr
from ..core.paths import data_dir

SKIP_DIRS = (".git", ".grafit", ".kod", "node_modules", "__pycache__", ".venv", "venv",
             "Library", "Temp", "Obj", "Logs", "build", "dist")
MAX_BYTES = 500 * 1024 * 1024
MAX_FILES = 20000
KEEP_RUNS = 5


def base() -> Path:
    return data_dir() / "compare"


def _size(root: Path) -> None:
    """Refuse a project too big to copy, before anything is written."""
    total = count = 0
    todo = [root]
    while todo:
        for p in todo.pop().iterdir():
            if p.is_symlink():
                continue
            if p.is_dir():
                if p.name not in SKIP_DIRS:
                    todo.append(p)
                continue
            total, count = total + p.stat().st_size, count + 1
            if total > MAX_BYTES or count > MAX_FILES:
                raise OSError(tr("projekt jest za duży do porównania (ponad 500 MB albo 20 000 plików)"))


def copies(project: Path, n: int = 2) -> list:
    """Fresh copies of the project. Older runs are removed, the last few are kept."""
    project = Path(project)
    _size(project)
    base().mkdir(parents=True, exist_ok=True)
    old = sorted(p for p in base().iterdir() if p.is_dir() and not p.is_symlink())
    for folder in old[:max(len(old) - KEEP_RUNS + 1, 0)]:
        shutil.rmtree(folder, ignore_errors=True)
    run = base() / time.strftime("%Y%m%d-%H%M%S")
    out = []
    for i in range(1, n + 1):
        target = run / str(i) / project.name
        shutil.copytree(project, target, symlinks=True, ignore=shutil.ignore_patterns(*SKIP_DIRS),
                        dirs_exist_ok=True)
        out.append(target)
    return out


def report(task: str, rows: list) -> str:
    """rows: {"name", "numbers", "files", "answer", "folder", "note"} for each model."""
    lines = [tr("## Porównanie modeli"), "", "> " + " ".join(task.split())[:300], ""]
    for row in rows:
        lines.append("### " + row["name"])
        if row.get("note"):
            lines.append("- " + row["note"])
        n = row.get("numbers")
        if n:
            lines.append(tr("- czas: %d s, tokeny: %d, %.1f tok/s, narzędzia: %d, błędy narzędzi: %d")
                         % (n["seconds"], n["tokens"], n["tps"], n["tools"], n["errors"]))
        lines.append(tr("- zmienione pliki: %s") % (", ".join(row.get("files") or []) or tr("brak")))
        if row.get("folder"):
            lines.append(tr("- kopia projektu: %s") % row["folder"])
        if row.get("answer"):
            lines += ["", " ".join(row["answer"].split())[:600]]
        lines.append("")
    lines.append(tr("Szybkość widać w liczbach. Jakość oceń sam, porównując kopie projektu."))
    return "\n".join(lines)
