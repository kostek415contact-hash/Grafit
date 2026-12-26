"""What a tool returns, a change waiting for your decision, and reading arguments."""
import hashlib
from dataclasses import dataclass, field
from pathlib import Path

from .project import ToolError

MAX_OUT = 10000
DEFAULT_LINES = 200


@dataclass
class ToolResult:
    text: str
    ui: str


@dataclass
class PendingEdit:
    rel: str
    abs: Path
    kind: str                     # "edit" | "create"
    old_raw: bytes | None
    new_raw: bytes
    diff: str
    status: str = "pending"       # pending | applied | rejected | undone | failed
    new_sha: str = ""
    backup: Path | None = None
    note: str = ""
    call_id: str = field(default="")
    task: int = 0                  # which user request produced it (undo of a whole task)
    auto: bool = False             # applied without asking (task checkboxes only)
    ask: bool = False              # waits for you even in automatic mode (notes about the project)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _int(a: dict, key: str, default: int) -> int:
    try:
        return int(a.get(key, default))
    except (TypeError, ValueError):
        return default


def _str(a: dict, key: str, required: bool = True) -> str:
    v = a.get(key)
    if v is None or not isinstance(v, str):
        if required:
            raise ToolError("Missing or invalid argument '%s'." % key)
        return ""
    return v
