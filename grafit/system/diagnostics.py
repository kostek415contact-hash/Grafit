"""System readouts, GPU processes and usage statistics (no Qt)."""
import json
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

from ..core.config import atomic_write_json


def _run(args, timeout=4) -> str:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _mib(text) -> int:
    try:
        return int(float(str(text).split()[0]))
    except (ValueError, IndexError):
        return 0


def parse_gpu_processes(xml: str) -> list:
    """[{pid, name, path, mib}] from `nvidia-smi -q -x` (graphics and compute), biggest first."""
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return []
    out = {}
    for p in root.iter("process_info"):
        path = (p.findtext("process_name") or "").strip()
        try:
            pid = int(p.findtext("pid"))
        except (TypeError, ValueError):
            continue
        exe = path.split(" ")[0]
        out[pid] = {"pid": pid, "path": path, "name": exe.rsplit("/", 1)[-1] or path,
                    "mib": _mib(p.findtext("used_memory"))}
    return sorted(out.values(), key=lambda x: -x["mib"])


def gpu_processes() -> list:
    return parse_gpu_processes(_run(["nvidia-smi", "-q", "-x"]))


def watched_running(procs: list, names: list) -> set:
    """Which of the watched program names (exact executable name) use the GPU."""
    wanted = {n.strip().casefold() for n in names if n.strip()}
    return {p["name"] for p in procs if p["name"].casefold() in wanted}


def gpu_status():
    out = _run(["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu,power.draw,memory.used,memory.total",
                "--format=csv,noheader,nounits"])
    try:
        v = [x.strip() for x in out.splitlines()[0].split(",")]
    except IndexError:
        return None

    def num(x):
        try:
            return float(x)
        except ValueError:
            return 0.0
    return {"util": num(v[0]), "temp": num(v[1]), "power": num(v[2]), "used": num(v[3]) / 1024,
            "total": num(v[4]) / 1024}


class CpuMeter:
    def __init__(self, path="/proc/stat"):
        self.path, self.prev = path, None

    def percent(self) -> float:
        try:
            with open(self.path) as f:
                v = [int(x) for x in f.readline().split()[1:9]]
        except (OSError, ValueError):
            return 0.0
        total, idle = sum(v), v[3] + v[4]
        prev, self.prev = self.prev, (total, idle)
        if not prev or total <= prev[0]:
            return 0.0
        return 100.0 * (1 - (idle - prev[1]) / (total - prev[0]))


def swap_used_gb(path="/proc/meminfo") -> float:
    try:
        info = dict((l.split(":")[0], int(l.split()[1])) for l in open(path))
        return (info["SwapTotal"] - info["SwapFree"]) / 1048576
    except (OSError, KeyError, ValueError, IndexError):
        return 0.0


def disk_free_gb(path: str):
    p = Path(os.path.expanduser(path or "~"))
    while not p.exists() and p != p.parent:
        p = p.parent
    try:
        return shutil.disk_usage(p).free / 1024 ** 3
    except OSError:
        return None


class Stats:
    """Per-day counters kept in one small JSON file."""
    KEYS = ("answers", "tokens", "seconds", "edits_ok", "edits_no", "checks_ok", "checks_fail", "hibernations")

    def __init__(self, path: Path):
        self.path = Path(path)
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.days = data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            self.days = {}

    def add(self, **values):
        day = self.days.setdefault(date.today().isoformat(), {})
        for k, v in values.items():
            day[k] = day.get(k, 0) + v
        for old in sorted(self.days)[:-90]:
            del self.days[old]
        try:
            atomic_write_json(self.path, self.days)
        except OSError:
            pass

    def total(self, days: int) -> dict:
        first = (date.today() - timedelta(days=days - 1)).isoformat()
        out = dict.fromkeys(self.KEYS, 0)
        for d, values in self.days.items():
            if d >= first:
                for k in self.KEYS:
                    out[k] += values.get(k, 0)
        return out

    def series(self, key: str, days: int = 7) -> list:
        today = date.today()
        return [self.days.get((today - timedelta(days=i)).isoformat(), {}).get(key, 0)
                for i in range(days - 1, -1, -1)]
