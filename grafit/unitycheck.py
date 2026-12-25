"""Compile errors Unity writes to Editor.log after the model changed scripts."""
import re
from pathlib import Path

ERROR = re.compile(r"^((?:Assets|Packages)/[^\n(]+\.cs)\((\d+),(\d+)\): error (CS\d+): (.*)$", re.M)
FINISHED = re.compile(r"\*\*\* Tundra build (success|failed)")
MAX_READ = 2_000_000


def log_path(configured: str = "") -> Path:
    if configured and Path(configured).name.startswith("Editor") and configured.endswith(".log"):
        return Path(configured)
    return Path.home() / ".config" / "unity3d" / "Editor.log"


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
    errors = []
    for m in ERROR.finditer(text[start:]):
        line = m.group(0)
        if line not in errors and (Path(root) / m.group(1)).is_file():
            errors.append(line)
    return state, errors[:30]
