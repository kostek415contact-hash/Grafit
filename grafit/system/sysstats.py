"""Readouts for the monitor page, straight from /proc and /sys (no Qt)."""
import glob
import os
import re
import shutil
from pathlib import Path

DISK_RE = re.compile(r"^(sd[a-z]+|vd[a-z]+|nvme\d+n\d+|mmcblk\d+)$")   # whole disks, not partitions


def _read(path) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def cpu_times(text=None) -> list:
    """[(total, idle)] for the whole processor first, then for every logical core."""
    out = []
    for line in (_read("/proc/stat") if text is None else text).splitlines():
        if not line.startswith("cpu"):
            break
        v = [int(x) for x in line.split()[1:9]]
        out.append((sum(v), v[3] + v[4]))
    return out


def cpu_percent(prev, now) -> list:
    out = []
    for (t0, i0), (t1, i1) in zip(prev or [], now):
        out.append(max(0.0, min(100.0, 100.0 * (1 - (i1 - i0) / (t1 - t0)))) if t1 > t0 else 0.0)
    return out


def cpu_temp(root="/sys/class/hwmon"):
    for d in glob.glob(os.path.join(root, "hwmon*")):
        if _read(os.path.join(d, "name")).strip() in ("k10temp", "coretemp", "zenpower"):
            try:
                return int(_read(os.path.join(d, "temp1_input"))) / 1000
            except ValueError:
                return None
    return None


def cpu_name(text=None) -> str:
    for line in (_read("/proc/cpuinfo") if text is None else text).splitlines():
        if line.startswith("model name"):
            return line.split(":", 1)[1].strip()
    return ""


def memory(text=None) -> dict:
    """GiB: total, used, available, swap_total, swap_used."""
    kb = {}
    for line in (_read("/proc/meminfo") if text is None else text).splitlines():
        k, _, v = line.partition(":")
        if v.split():
            kb[k] = int(v.split()[0])
    gib = 1048576
    total, free = kb.get("MemTotal", 0), kb.get("MemAvailable", 0)
    return {"total": total / gib, "used": (total - free) / gib, "available": free / gib,
            "swap_total": kb.get("SwapTotal", 0) / gib,
            "swap_used": (kb.get("SwapTotal", 0) - kb.get("SwapFree", 0)) / gib}


def process_rss(pid) -> float:
    """Resident memory of a process in GiB, 0 when it is gone."""
    for line in _read("/proc/%d/status" % pid).splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1]) / 1048576
    return 0.0


def net_bytes(text=None) -> tuple:
    """(received, sent) over all interfaces except loopback."""
    rx = tx = 0
    for line in (_read("/proc/net/dev") if text is None else text).splitlines()[2:]:
        name, _, data = line.partition(":")
        v = data.split()
        if name.strip() != "lo" and len(v) >= 9:
            rx, tx = rx + int(v[0]), tx + int(v[8])
    return rx, tx


def disk_bytes(text=None) -> tuple:
    """(read, written) over all physical disks."""
    r = w = 0
    for line in (_read("/proc/diskstats") if text is None else text).splitlines():
        v = line.split()
        if len(v) > 9 and DISK_RE.match(v[2]):
            r, w = r + int(v[5]) * 512, w + int(v[9]) * 512
    return r, w


def drive(path: str):
    """(free GB, total GB) of the drive holding the folder."""
    p = Path(os.path.expanduser(path or "~"))
    while not p.exists() and p != p.parent:
        p = p.parent
    try:
        u = shutil.disk_usage(p)
    except OSError:
        return None
    return u.free / 1e9, u.total / 1e9


def rate(value: float) -> str:
    for unit in ("B/s", "KB/s", "MB/s"):
        if value < 1000:
            return "%.0f %s" % (value, unit) if unit == "B/s" else "%.1f %s" % (value, unit)
        value /= 1000
    return "%.1f GB/s" % value
