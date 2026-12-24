"""Minimal GGUF header reader (metadata only, tensors are never loaded)."""
import io
import struct

_SIZES = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
_FMT = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<?", 10: "<Q", 11: "<q", 12: "<d"}
_STRING, _ARRAY = 8, 9


def _exact(f, n):
    if n > 64 * 1024 * 1024:
        raise ValueError("unreasonable length")
    b = f.read(n)
    if len(b) != n:
        raise ValueError("truncated file")
    return b


def _u(f, fmt):
    return struct.unpack(fmt, _exact(f, struct.calcsize(fmt)))[0]


def _string(f):
    return _exact(f, _u(f, "<Q")).decode("utf-8", "replace")


def _value(f, t):
    if t == _STRING:
        return _string(f)
    if t == _ARRAY:                       # arrays (token lists) are skipped, not kept
        sub, n = _u(f, "<I"), _u(f, "<Q")
        if sub in _SIZES:
            f.seek(_SIZES[sub] * n, io.SEEK_CUR)
        elif sub == _STRING:
            for _ in range(n):
                f.seek(_u(f, "<Q"), io.SEEK_CUR)
        else:
            raise ValueError("unsupported array type")
        return None
    return _u(f, _FMT[t])


def read_info(path) -> dict:
    """Architecture, layer count, context length, MoE experts and tool support. {} if unreadable."""
    kv = {}
    try:
        with open(path, "rb", buffering=1024 * 1024) as f:
            if f.read(4) != b"GGUF" or _u(f, "<I") < 2:
                return {}
            _u(f, "<Q")
            for _ in range(_u(f, "<Q")):
                key = _string(f)
                val = _value(f, _u(f, "<I"))
                if val is not None:
                    kv[key] = val
    except (OSError, ValueError, KeyError, struct.error, OverflowError):
        if not kv:
            return {}
    arch = kv.get("general.architecture", "")
    tmpl = kv.get("tokenizer.chat_template", "")
    return {"arch": arch, "layers": kv.get(arch + ".block_count", 0),
            "ctx_max": kv.get(arch + ".context_length", 0),
            "experts": kv.get(arch + ".expert_count", 0),
            "experts_used": kv.get(arch + ".expert_used_count", 0),
            "tools": "tool" in tmpl if tmpl else None}
