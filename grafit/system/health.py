"""One look at everything Grafit can use: what is there, what is missing and how to get it."""
import os
import platform
import shutil
import subprocess
from pathlib import Path

from ..modes import comfy, props, uimode
from ..llm import discovery
from ..modes.pcb import check as kicad
from ..extensions import keyring
from ..workspace import unitycheck
from . import voice
from ..core.i18n import tr

OK, WARN, MISSING = "ok", "warn", "missing"
MARK = {OK: "✓", WARN: "!", MISSING: "✗"}


def _out(cmd) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=15, errors="replace")
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _llama(cfg: dict) -> tuple:
    wanted = os.path.expanduser(cfg.get("server_binary", ""))
    path = shutil.which(wanted) if wanted else None
    if not path:
        found = discovery.find_binaries()
        if not found:
            return MISSING, "llama-server", tr("Nie znaleziono. Wskaż go w Ustawieniach.")
        return WARN, "llama-server", tr("W ustawieniach jest zła ścieżka, a znaleziony to: %s") % found[0]
    info = discovery._run([path, "--version"], 15)
    version = next((x for x in info.splitlines() if x.startswith("version")), "")
    if not version:
        return WARN, "llama-server", tr("Jest, ale się nie uruchamia: %s") % path
    return OK, "llama-server", "%s · %s" % (path, version)


def _models(cfg: dict) -> tuple:
    found = discovery.find_models(discovery.default_model_roots(cfg.get("models_dir")))
    if not found:
        return MISSING, tr("Modele GGUF"), tr("Brak. Pobierz w Centrum modeli.")
    return OK, tr("Modele GGUF"), tr("znaleziono: %d") % len(found)


def _gpu() -> tuple:
    line = _out(["nvidia-smi", "--query-gpu=name,memory.total,memory.used,driver_version", "--format=csv,noheader"])
    if not line:
        return WARN, tr("Karta graficzna"), tr("nvidia-smi nie odpowiada (model będzie liczony inaczej lub wolniej)")
    return OK, tr("Karta graficzna"), line


def _memory() -> tuple:
    values = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, _, rest = line.partition(":")
            values[key] = int(rest.split()[0]) / 1024 / 1024
    except (OSError, ValueError, IndexError):
        return WARN, "RAM", tr("nie udało się odczytać")
    free = shutil.disk_usage(Path.home()).free / 1024 ** 3
    text = tr("RAM wolne %.1f z %.1f GB, dysk wolne %.0f GB") % (values.get("MemAvailable", 0),
                                                             values.get("MemTotal", 0), free)
    return (WARN if free < 10 or values.get("MemAvailable", 0) < 4 else OK), tr("Pamięć i dysk"), text


def _program(name: str, found, install: str, what: str) -> tuple:
    if found:
        return OK, name, what
    return MISSING, name, "%s: %s" % (what, install)


def check(cfg: dict) -> list:
    """[(state, name, detail)]. Slow enough (it starts programs) to run outside the window thread."""
    rows = [(OK, "Python", "%s · %s" % (platform.python_version(), platform.platform())),
            _llama(cfg), _models(cfg), _gpu(), _memory()]
    rows.append(_program("git", shutil.which("git"), "sudo dnf install git", tr("strona Git")))
    sandbox = props.sandbox_works()
    rows.append(_program("bubblewrap", sandbox, "sudo dnf install bubblewrap", tr("piaskownica dla pluginów i propów")))
    rows.append(_program(tr("portfel haseł"), keyring.available(), "sudo dnf install libsecret", tr("tokeny pluginów")))
    rows.append(_program("KiCad", kicad.find_cli(), "sudo dnf install kicad", "ERC/DRC"))
    rows.append(_program("Blender", props.find_blender(cfg.get("blender", "")), "sudo dnf install blender", tr("propy 3D")))
    folder = comfy.find_comfy(cfg.get("comfy_dir", ""))
    if comfy.alive():
        rows.append((OK, "ComfyUI", tr("działa")))
    else:
        rows.append(_program("ComfyUI", folder, tr("wskaż folder w Ustawieniach"), tr("obrazy")))
    rows.append(_program("WebEngine", uimode.engine_available(), uimode.INSTALL_HINT, tr("podgląd makiet UI")))
    rows.append(_program(tr("nagrywanie"), voice.recorder(), "sudo dnf install pipewire-utils", tr("mikrofon")))
    rows.append(_program("whisper.cpp", voice.engine(), "sudo dnf install python3-pywhispercpp", tr("dyktowanie")))
    rows.append(_program(tr("model mowy"), voice.model(cfg.get("voice", {}).get("model", "")),
                         tr("Ustawienia → Dyktowanie → Pobierz"), tr("dyktowanie")))
    log = unitycheck.log_path("")
    rows.append(_program("Unity Editor.log", log and Path(log).is_file(), tr("otwórz raz projekt w Unity"),
                         tr("błędy z Unity")))
    return rows


def text(rows: list) -> str:
    return "\n".join("%s %s — %s" % (MARK[state], name, detail) for state, name, detail in rows)
