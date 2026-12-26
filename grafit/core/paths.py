"""XDG-based locations for config and data."""
import os
import shutil
from pathlib import Path

APP = "grafit"
OLD_APP = "kod-lokalny"


def _app_dir(env: str, default: Path, marker: str) -> Path:
    base = Path(os.environ.get(env) or default)
    d, old = base / APP, base / OLD_APP
    if not (d / marker).exists() and (old / marker).exists():   # from before the rename
        shutil.copytree(old, d, dirs_exist_ok=True)
    d.mkdir(parents=True, exist_ok=True)
    return d


def config_dir() -> Path:
    return _app_dir("XDG_CONFIG_HOME", Path.home() / ".config", "config.json")


def data_dir() -> Path:
    return _app_dir("XDG_DATA_HOME", Path.home() / ".local" / "share", "sessions")


def sessions_dir() -> Path:
    d = data_dir() / "sessions"
    d.mkdir(parents=True, exist_ok=True)
    return d


def documents_dir() -> Path:
    """The user's documents folder, in Polish or English."""
    return next((Path.home() / n for n in ("Dokumenty", "Documents") if (Path.home() / n).is_dir()),
                Path.home() / "Documents")
