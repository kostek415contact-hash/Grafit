"""Plugin tokens in the desktop's secret store (KWallet and GNOME Keyring both serve secret-tool).

Without secret-tool the value stays in Grafit's settings file (readable only by the user), and the
plugin page says so.
"""
import shutil
import subprocess

MARK = "@keyring"


def available() -> bool:
    return bool(shutil.which("secret-tool"))


def _tool(*args, data: str = ""):
    try:
        return subprocess.run(["secret-tool", *args], input=data, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None


def _attrs(pid: str, var: str) -> list:
    return ["app", "grafit", "plugin", pid, "var", var]


def save(cfg, pid: str, var: str, value: str) -> str:
    """"wallet", "file" or "" (removed)."""
    store = cfg.data.setdefault("plugin_env", {}).setdefault(pid, {})
    if store.get(var) == MARK and available():
        _tool("clear", *_attrs(pid, var))
    if not value:
        store.pop(var, None)
        return ""
    if available():
        done = _tool("store", "--label=Grafit: %s %s" % (pid, var), *_attrs(pid, var), data=value)
        if done and done.returncode == 0:
            store[var] = MARK
            return "wallet"
    store[var] = value
    return "file"


def values(stored: dict, pid: str) -> dict:
    """Stored entries with the wallet ones read back (may wait for the wallet to be unlocked)."""
    out = {}
    for var, value in stored.items():
        if value == MARK:
            done = _tool("lookup", *_attrs(pid, var)) if available() else None
            value = done.stdout.rstrip("\n") if done and done.returncode == 0 else ""
        out[var] = value
    return out


def forget(cfg, pid: str):
    for var in list(cfg.data.get("plugin_env", {}).get(pid, {})):
        save(cfg, pid, var, "")
    cfg.data.get("plugin_env", {}).pop(pid, None)
