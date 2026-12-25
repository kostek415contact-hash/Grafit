"""A copy of your settings, model profiles and chats in one zip file, and bringing it back.

Left out on purpose: tokens, the network key, and which plugin programs may run."""
import copy
import json
import re
import time
import zipfile
from pathlib import Path

from .config import atomic_write_json
from .i18n import tr

SKIP = ("plugin_env", "plugin_run", "mcp_tools")
MAX_FILE = 20_000_000
CHAT = re.compile(r"^sessions/([\w-]{1,80})\.json$")


def folder() -> Path:
    base = next((Path.home() / n for n in ("Dokumenty", "Documents") if (Path.home() / n).is_dir()),
                Path.home() / "Documents")
    return base / "Grafit" / "Kopie"


def _clean(data: dict) -> dict:
    out = {k: copy.deepcopy(v) for k, v in data.items() if k not in SKIP}
    if isinstance(out.get("remote"), dict):
        out["remote"].pop("key", None)
    return out


def make(cfg, store) -> Path:
    target = folder()
    target.mkdir(parents=True, exist_ok=True)
    path, i = target / time.strftime("grafit-%Y-%m-%d-%H%M.zip"), 1
    while path.exists():
        i += 1
        path = target / (time.strftime("grafit-%Y-%m-%d-%H%M") + "-%d.zip" % i)
    with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as z:
        z.writestr("config.json", json.dumps(_clean(cfg.data), ensure_ascii=False, indent=1))
        for chat in sorted(store.dir.glob("*.json")):
            z.write(chat, "sessions/" + chat.name)
    path.chmod(0o600)                                          # chats are private
    return path


def copies() -> list:
    return sorted(folder().glob("grafit-*.zip"), reverse=True)


def restore(cfg, store, path: Path) -> int:
    """Settings and profiles are replaced; only chats you no longer have are added. Returns their number."""
    added = 0
    with zipfile.ZipFile(path) as z:
        infos = [i for i in z.infolist() if i.file_size <= MAX_FILE]
        by_name = {i.filename: i for i in infos}
        if "config.json" not in by_name:
            raise ValueError(tr("to nie jest kopia Grafit"))
        saved = json.loads(z.read(by_name["config.json"]).decode("utf-8"))
        if not isinstance(saved, dict) or not isinstance(saved.get("profiles"), list):
            raise ValueError(tr("uszkodzona kopia"))
        for name, info in by_name.items():
            m = CHAT.match(name)
            if not m or (store.dir / (m.group(1) + ".json")).exists():
                continue
            chat = json.loads(z.read(info).decode("utf-8"))
            if isinstance(chat, dict) and chat.get("id") == m.group(1) and isinstance(chat.get("messages"), list):
                atomic_write_json(store.dir / (m.group(1) + ".json"), chat)
                added += 1
    key = cfg.data.get("remote", {}).get("key", "")
    saved = _clean(saved)
    cfg.data.update({k: v for k, v in saved.items() if k in cfg.data})
    cfg.data["remote"]["key"] = key
    cfg.save()
    cfg.load()                                                 # fill what an older copy did not have
    return added
