"""App configuration and model profiles (JSON, written atomically)."""
import copy
import json
import os
import tempfile
from pathlib import Path

from .paths import config_dir

DEFAULT_SYSTEM = (
    "You are a concise coding assistant. Answer in the language the user writes in. "
    "Put code in fenced blocks with the language name."
)

DEFAULT_PROFILE = {
    "name": "Kodowanie",
    "model_path": "",
    "ctx": 16384,
    "ngl": 99,
    "n_cpu_moe": 0,
    "memory_mode": "manual",
    "vram_budget_gb": 6.0,
    "ram_budget_gb": 20.0,
    "fit": "default",
    "fit_target": "",
    "fit_ctx": 0,
    "flash_attn": "on",
    "cache_k": "q8_0",
    "cache_v": "q8_0",
    "threads": 0,
    "batch": 2048,
    "ubatch": 512,
    "host": "127.0.0.1",
    "port": 8080,
    "jinja": True,
    "extra_args": "",
    "temperature": 0.2,
    "top_p": 0.95,
    "top_k": 40,
    "min_p": 0.05,
    "max_tokens": 0,
    "repeat_penalty": 1.0,           # 1 = off
    "presence_penalty": 0.0,         # 0 = off
    "seed": -1,                      # -1 = random
    "parallel": 0,                   # 0 = one slot
    "spec": "off",                   # off | ngram
    "tensor_split": False,
    "vision": False,
    "mmproj": "",                    # empty = the mmproj file next to the model
    "reasoning_budget": -1,          # -1 = no limit
    "reasoning_message": "",
    "chat_template": "",             # empty = the model's own
    "load_mode": "auto",
    "ctx_checkpoints": -1,           # -1 = server default
    "cache_ram": -1,                 # MiB, -1 = server default
    "lora": "",
    "remember": True,
    "system_prompt": DEFAULT_SYSTEM,
}


def atomic_write_json(path: Path, obj) -> None:
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# settings that belong to a model (remembered after a successful answer)
MEMORY_KEYS = ("ctx", "ngl", "n_cpu_moe", "memory_mode", "vram_budget_gb", "ram_budget_gb", "fit",
               "fit_target", "fit_ctx", "flash_attn", "cache_k", "cache_v", "threads", "batch",
               "ubatch", "extra_args", "temperature", "top_p", "top_k", "min_p",
               "max_tokens", "repeat_penalty", "presence_penalty", "seed", "parallel", "spec",
               "tensor_split", "vision", "mmproj", "reasoning_budget", "reasoning_message",
               "chat_template", "load_mode", "ctx_checkpoints", "cache_ram", "lora")


class Config:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else config_dir() / "config.json"
        self.data = {
            "server_binary": "llama-server",
            "models_dir": str(Path.home() / "modele"),
            "profiles": [copy.deepcopy(DEFAULT_PROFILE)],
            "active_profile": 0,
            "recent_projects": [],
            "last_project": "",
            "favorites": [],
            "model_columns": 2,
            "tools_on": True,
            "right_panel": None,             # None = shown when there is a project
            "model_memory": {},
            "commands": {},
            "check_updates": True,
            "watch_programs": "Unity, blender",
            "auto_hibernate": False,
            "auto_wake": False,
            "benchmarks": [],
            "compact_mode": "auto",
            "compact_at": 80,
            "blender": "",
            "comfy_dir": "",
            "image": {},
            "web": {"mode": "off", "allowed": [], "searx": ""},
            "remote": {"url": "", "key": "", "model": "", "context": 32768},
            "notify": True,
            "close_to_tray": False,
        }
        self.load()

    def load(self) -> None:
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(loaded, dict):
            return
        self.data.update({k: v for k, v in loaded.items() if k in self.data})
        # fill missing keys of every profile with defaults
        profiles = []
        for p in self.data.get("profiles") or []:
            merged = copy.deepcopy(DEFAULT_PROFILE)
            if isinstance(p, dict):
                merged.update(p)
            profiles.append(merged)
        self.data["profiles"] = profiles or [copy.deepcopy(DEFAULT_PROFILE)]
        self.data["active_profile"] = min(max(int(self.data.get("active_profile", 0)), 0),
                                          len(self.data["profiles"]) - 1)

    def save(self) -> None:
        atomic_write_json(self.path, self.data)

    @property
    def profiles(self) -> list:
        return self.data["profiles"]

    @property
    def active_index(self) -> int:
        return self.data["active_profile"]

    @active_index.setter
    def active_index(self, i: int) -> None:
        self.data["active_profile"] = i

    def remember_model(self, profile: dict, tps: float | None, stamp: str) -> None:
        path = profile.get("model_path")
        if path and profile.get("remember", True):
            if tps is None:                      # saved in settings: keep the measured speed
                old = self.data["model_memory"].get(path) or {}
                tps, stamp = old.get("tps", 0.0), old.get("date", stamp)
            self.data["model_memory"][path] = {
                "settings": {k: profile[k] for k in MEMORY_KEYS if k in profile},
                "tps": round(float(tps), 1), "date": stamp}

    def recall_model(self, path: str):
        return self.data["model_memory"].get(path)

    def active_profile(self) -> dict:
        return self.profiles[self.active_index]
