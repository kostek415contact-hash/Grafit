"""VRAM/RAM budgets mapped onto llama-server's --fit."""
import os
import subprocess
from ..core.i18n import tr

MIN_MARGIN = 256


def gpu_memory():
    """(total_mib, free_mib) of the first NVIDIA GPU, or None."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.total,memory.free",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3).stdout
        total, free = [int(float(x)) for x in out.strip().splitlines()[0].split(",")]
        return total, free
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None


def model_size(path) -> int:
    """Size of the model including all parts of a split GGUF."""
    from .discovery import SPLIT_RE
    path = os.path.expanduser(str(path))
    m = SPLIT_RE.search(path)
    paths = [path]
    if m:
        total = int(m.group(2))
        paths = ["%s-%05d-of-%05d.gguf" % (path[:m.start()], i, total) for i in range(1, total + 1)]
    size = 0
    for p in paths:
        try:
            size += os.path.getsize(p)
        except OSError:
            pass
    return size


def effective_profile(profile: dict, gpu, size_bytes: int = 0):
    """Return (profile to launch, list of Polish warnings)."""
    p = dict(profile)
    notes = []
    if p.get("memory_mode") != "budget":
        return p, notes
    budget = int(float(p.get("vram_budget_gb", 6.0)) * 1024)
    if gpu:
        free = gpu[1]
        margin = free - budget
        if margin < MIN_MARGIN:
            margin = MIN_MARGIN
            notes.append(tr("Wolne jest tylko %.1f GB VRAM, mniej niż limit %.1f GB. Zostawiam %d MiB zapasu.")
                         % (free / 1024, budget / 1024, MIN_MARGIN))
    else:
        margin = 1024
        notes.append(tr("Nie odczytałem VRAM (nvidia-smi). Zostawiam 1024 MiB zapasu, limit VRAM nie działa."))
    p.update(ngl=-1, n_cpu_moe=0, fit="on", fit_target=str(margin))
    ram = float(p.get("ram_budget_gb", 0) or 0)
    if size_bytes and ram:
        rest = max(0.0, size_bytes / 1024 ** 3 - min(budget, gpu[1] if gpu else budget) / 1024)
        if rest > ram:
            notes.append(tr("Model może potrzebować ok. %.0f GB RAM, a limit to %.0f GB (limit RAM to ostrzeżenie, "
                         "nie da się go wymusić).") % (rest, ram))
    return p, notes
