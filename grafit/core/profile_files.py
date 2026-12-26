"""Model profiles as files, to keep or to give to somebody else (Documents/Grafit/Profile).

A file never carries anything that reaches outside the model's settings: no extra llama-server arguments,
no address or port and no paths of this computer. So a file from somebody else cannot change them."""
import json
import re
from pathlib import Path

from .config import DEFAULT_PROFILE, atomic_write_json
from .paths import documents_dir

LOCAL = ("name", "model_path", "host", "port", "extra_args", "lora", "mmproj", "chat_template")
MAX_SIZE = 200_000


def folder() -> Path:
    return documents_dir() / "Grafit" / "Profile"


def export(profile: dict, model_name: str) -> Path:
    target = folder()
    target.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^\w .-]+", "_", "%s - %s" % (model_name, profile.get("name", ""))).strip(" .-")[:120]
    path = target / ((stem or "profil") + ".json")
    atomic_write_json(path, {"grafit_profile": 1, "name": profile.get("name", ""), "model": model_name,
                             "settings": {k: v for k, v in profile.items() if k in DEFAULT_PROFILE and k not in LOCAL}})
    return path


def files() -> list:
    return sorted(folder().glob("*.json"), key=lambda p: p.name.lower())[:100]


def _fits(value, default) -> bool:
    if isinstance(default, bool) or isinstance(value, bool):
        return isinstance(default, bool) and isinstance(value, bool)
    if isinstance(default, (int, float)):
        return isinstance(value, (int, float)) and -1e9 < value < 1e9
    return isinstance(value, type(default))


def read(path: Path) -> tuple:
    """(name, settings) of a file. ValueError when it is not a profile; unknown or odd values are skipped."""
    path = Path(path)
    if path.stat().st_size > MAX_SIZE:
        raise ValueError("too big")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("grafit_profile") != 1 or not isinstance(data.get("settings"), dict):
        raise ValueError("not a Grafit profile")
    settings = {k: v for k, v in data["settings"].items()
                if k in DEFAULT_PROFILE and k not in LOCAL and _fits(v, DEFAULT_PROFILE[k])}
    return str(data.get("name") or path.stem)[:60], settings
