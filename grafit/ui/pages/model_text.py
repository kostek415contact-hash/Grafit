"""Short texts about a model: its name, size, age and whether it fits this computer."""
import datetime
import re

from ...core.i18n import tr
from ...extensions.downloads import GIB
from ..modelcards import SIZE

TASKS = {"text-generation": tr("Tekst"), "image-text-to-text": tr("Obraz i tekst"), "any-to-any": tr("Wszystko do wszystkiego")}


def fit_note(size: int, vram: float, ram: float) -> str:
    """A rough answer to "will it run here"; `size` in bytes, memory in GiB."""
    need = size / GIB + 1.0                      # weights plus buffers and a modest context
    if vram and need <= vram:
        return tr("mieści się w VRAM")
    if need <= vram + ram - 6:                   # leave room for the system and an editor
        return tr("VRAM + RAM (wolniej)")
    return tr("za duży na ten komputer")


def best_choice(models: list, vram: float, ram: float) -> int:
    """The file to offer first: a good 4-bit one that fits, else the largest that fits, else the smallest."""
    fits = [i for i, m in enumerate(models) if not fit_note(m["size"], vram, ram).startswith(tr("za duży"))]
    good = [i for i in fits if re.search(r"(IQ4_XS|Q4_K_M)", models[i]["label"])]
    return (good or fits[-1:] or [0])[0]


def short_name(repo: str) -> str:
    return re.sub(r"(?i)-GGUF$", "", repo.partition("/")[2])


def size_tag(name: str) -> str:
    m = SIZE.search(name)
    return m.group(1).upper() if m else ""


def ago(stamp: str) -> str:
    try:
        then = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return ""
    days = (datetime.datetime.now(datetime.timezone.utc) - then).days
    if days < 1:
        return tr("dzisiaj")
    if days < 31:
        return tr("1 dzień temu") if days == 1 else tr("%d dni temu") % days
    return tr("%d mies. temu") % (days // 30) if days < 365 else tr("ponad rok temu")


def short_count(n: int) -> str:
    return "%.1fM" % (n / 1e6) if n >= 1e6 else "%.1fK" % (n / 1e3) if n >= 1000 else str(n)
