"""Errors of the running game (Play mode) from Unity's Editor.log."""
import re
from pathlib import Path

MAX_READ = 1_000_000
EXCEPTION = re.compile(r"^(?:[\w.]+\.)?\w*Exception\b.*$")
LOG_ERROR = re.compile(r"^UnityEngine\.Debug:(?:LogError|LogException|LogAssertion)")
FRAME = re.compile(r"Assets/[^\n:]+\.cs:\d+")


def errors(path: Path, offset: int = 0) -> tuple:
    """(found, size): found is [(message, where, count)], newest last; size is where to read from next time."""
    try:
        size = path.stat().st_size
        with open(path, "rb") as f:
            start = offset if size >= offset else 0          # a restarted editor starts the log again
            f.seek(max(start, size - MAX_READ))
            lines = f.read(MAX_READ).decode("utf-8", "replace").replace("\r\n", "\n").split("\n")
    except OSError:
        return [], offset
    found = {}

    def add(message, frames):
        key = (message.strip()[:300], tuple(frames[:6]))
        count = found.pop(key, 0)
        found[key] = count + 1                                # the latest goes to the end

    for i, line in enumerate(lines):
        if EXCEPTION.match(line):
            frames = []
            for more in lines[i + 1:i + 30]:
                if not more.strip() or EXCEPTION.match(more):
                    break
                if FRAME.search(more):
                    frames.append(more.strip())
            add(line, frames)
        elif LOG_ERROR.match(line):
            first = i
            while first > 0 and lines[first - 1].strip() and i - first < 10:
                first -= 1
            frames = []
            for more in lines[i + 1:i + 30]:
                if not more.strip():
                    break
                if FRAME.search(more):
                    frames.append(more.strip())
            add(lines[first] if first < i else "Debug.LogError", frames)
    return [(m, list(f), n) for (m, f), n in found.items()][-10:], size


def text(found: list) -> str:
    out = []
    for message, frames, count in found:
        out.append(message + ("  (×%d)" % count if count > 1 else ""))
        out += ["  " + f for f in frames]
    return "\n".join(out)
