"""Compile errors Unity writes to Editor.log after the model changed scripts."""
import re
from pathlib import Path

from .project import find_unity_root

ERROR = re.compile(r"^((?:Assets|Packages)/[^\n(]+\.cs)\((\d+),(\d+)\): error (CS\d+): (.*)$", re.M)
FINISHED = re.compile(r"\*\*\* Tundra build (success|failed)")
MAX_READ = 2_000_000


def unity_folder(root: Path):
    """The Unity project of an opened folder: itself, a parent, or a folder directly inside it."""
    inside = sorted(Path(root).glob("*/ProjectSettings/ProjectVersion.txt"))
    return find_unity_root(Path(root)) or (inside[0].parents[1] if inside else None)


def log_path(configured: str = "", root=None) -> Path:
    """The log the running editor writes. A file you chose yourself wins; otherwise the newer of the project's
    Logs/Editor.log (newer Unity versions) and the common one in ~/.config."""
    default = Path.home() / ".config" / "unity3d" / "Editor.log"
    if configured and Path(configured) != default \
            and Path(configured).name.startswith("Editor") and configured.endswith(".log"):
        return Path(configured)
    unity = unity_folder(root) if root else None
    found = [p for p in (unity / "Logs" / "Editor.log" if unity else None, default) if p and p.is_file()]
    return max(found, key=lambda p: p.stat().st_mtime) if found else default


def all_errors(path: Path, root) -> list:
    """Every compile error in the log of one run without a window."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    base = unity_folder(root) or Path(root)
    return list(dict.fromkeys(m.group(0) for m in ERROR.finditer(text) if (base / m.group(1)).is_file()))[:30]


def current(path: Path, root) -> list:
    """The errors of the last compilation; empty when it succeeded."""
    return since(path, max(0, mark(path) - MAX_READ), root)[1]


def mark(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def since(path: Path, offset: int, root: Path) -> tuple:
    """(state, errors): state is "" while Unity has not compiled yet, else "success" or "failed"."""
    try:
        size = path.stat().st_size
        with open(path, "rb") as f:
            f.seek(offset if size >= offset else 0)       # a restarted editor starts the log again
            text = f.read(MAX_READ).decode("utf-8", "replace").replace("\r\n", "\n")
    except OSError:
        return "", []
    ends = list(FINISHED.finditer(text))
    if not ends:
        return "", []
    state = ends[-1].group(1)
    if state == "success":
        return state, []
    # only the last compilation counts: earlier errors may be fixed already
    start = ends[-2].end() if len(ends) > 1 else 0
    errors, base = [], unity_folder(root) or Path(root)
    for m in ERROR.finditer(text[start:]):
        line = m.group(0)
        if line not in errors and (base / m.group(1)).is_file():
            errors.append(line)
    return state, errors[:30]
