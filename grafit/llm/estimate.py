"""Where the model's memory goes: tensor sizes from the GGUF file plus the KV cache.

Weights are exact (read from the file), the KV cache is an estimate (hybrid models keep
extra state) and compute buffers are not included.
"""
import os
import re
import struct

from . import gguf
from .discovery import SPLIT_RE

BYTES_PER_VALUE = {"f16": 2.0, "q8_0": 34 / 32, "q4_0": 18 / 32}
_cache = {}


def _parts(path: str) -> list:
    m = SPLIT_RE.search(path)
    if not m:
        return [path]
    total = int(m.group(2))
    return ["%s-%05d-of-%05d.gguf" % (path[:m.start()], i, total) for i in range(1, total + 1)]


def _read(path: str):
    """(metadata, [(tensor name, bytes)]) of one file."""
    kv, tensors = {}, []
    with open(path, "rb", buffering=1024 * 1024) as f:
        if f.read(4) != b"GGUF" or gguf._u(f, "<I") < 2:
            raise ValueError("not a GGUF file")
        count, keys = gguf._u(f, "<Q"), gguf._u(f, "<Q")
        for _ in range(keys):
            key = gguf._string(f)
            val = gguf._value(f, gguf._u(f, "<I"))
            if val is not None:
                kv[key] = val
        infos = []
        for _ in range(count):
            name = gguf._string(f)
            dims = gguf._u(f, "<I")
            gguf._exact(f, 8 * dims + 4)
            infos.append((gguf._u(f, "<Q"), name))
        align = kv.get("general.alignment", 32)
        start = (f.tell() + align - 1) // align * align
    end = os.path.getsize(path) - start
    infos.sort()
    for i, (off, name) in enumerate(infos):
        nxt = infos[i + 1][0] if i + 1 < len(infos) else end
        tensors.append((name, max(0, nxt - off)))
    return kv, tensors


def model_tensors(path: str):
    """Cached (metadata, tensors) of a model including all split parts; None if unreadable."""
    path = os.path.expanduser(str(path or ""))
    try:
        key = (path, os.path.getmtime(path))
        if key not in _cache:
            kv, tensors = {}, []
            for part in _parts(path):
                k, t = _read(part)
                kv = {**k, **kv}
                tensors += t
            _cache[key] = (kv, tensors)
        return _cache[key]
    except (OSError, ValueError, KeyError, TypeError, struct.error, OverflowError):
        return None


def estimate(path: str, ctx: int, ngl: int, n_cpu_moe: int, cache_k: str, cache_v: str):
    """Bytes per place for a manual layer split. ngl < 0 means everything on the GPU."""
    data = model_tensors(path)
    if not data:
        return None
    kv, tensors = data
    arch = kv.get("general.architecture", "")

    def meta(name, default=0):
        return kv.get(arch + "." + name) or default

    layers = meta("block_count")
    if not layers:
        return None
    total = layers + 1                              # llama.cpp counts the output layer too
    ngl = total if ngl < 0 else min(ngl, total)
    first_gpu = total - ngl                         # the last layers go to the GPU
    r = dict.fromkeys(("gpu", "cpu", "tables", "kv_gpu", "kv_cpu"), 0)
    for name, size in tensors:
        m = re.match(r"blk\.(\d+)\.", name)
        if "engram" in name:
            place = "tables"
        elif m:
            i = int(m.group(1))
            place = "gpu" if i >= first_gpu and not ("_exps" in name and i < n_cpu_moe) else "cpu"
        elif name.startswith("token_embd"):
            place = "cpu"
        else:
            place = "gpu" if ngl > 0 else "cpu"
        r[place] += size
    heads = meta("attention.head_count")
    if heads:
        kv_heads = meta("attention.head_count_kv", heads)
        k_len = meta("attention.key_length", meta("embedding_length") // heads)
        v_len = meta("attention.value_length", meta("embedding_length") // heads)
        cells = ctx or meta("context_length")
        per_layer = cells * kv_heads * (k_len * BYTES_PER_VALUE.get(cache_k, 2.0)
                                        + v_len * BYTES_PER_VALUE.get(cache_v, 2.0))
        for i in range(layers):
            r["kv_gpu" if i >= first_gpu else "kv_cpu"] += int(per_layer)
    r.update(layers_gpu=min(ngl, total), layers_total=total, ctx_max=meta("context_length"))
    return r


def process_memory(pid: int):
    """(VRAM bytes or None, RAM bytes or None) used by a running llama-server."""
    import subprocess
    vram = ram = None
    try:
        with open("/proc/%d/status" % pid, encoding="ascii", errors="replace") as f:
            ram = next(int(line.split()[1]) * 1024 for line in f if line.startswith("VmRSS:"))
    except (OSError, StopIteration, ValueError, IndexError):
        pass
    try:
        out = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3).stdout
        for line in out.splitlines():
            p, used = line.split(",")
            if int(p) == pid:
                vram = int(float(used)) * 1024 * 1024
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return vram, ram
