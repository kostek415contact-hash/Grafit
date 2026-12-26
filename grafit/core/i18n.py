"""The interface in Polish (as written in the code) or English. The language is read once at start,
so changing it needs a restart."""
import json
import os
from pathlib import Path


def configured() -> str:
    env = os.environ.get("GRAFIT_LANG")
    if env:
        return env
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    try:
        return json.loads((base / "grafit" / "config.json").read_text(encoding="utf-8")).get("language", "pl")
    except (OSError, ValueError, AttributeError):
        return "pl"


LANG = configured()
if LANG == "en":
    from .en import EN
else:
    EN = {}


def tr(text: str) -> str:
    return EN.get(text, text)
