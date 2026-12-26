"""The text of a PDF (a datasheet, a manual), so that the model can read it like any file."""
import shutil
import subprocess
from pathlib import Path

from .tool_types import ToolError

MAX_SIZE = 40_000_000
TIMEOUT = 90
_cache = {}                       # (path, time, size) -> text; only the last few


def _pages(path: Path) -> list:
    exe = shutil.which("pdftotext")
    if exe:
        done = subprocess.run([exe, "-layout", "-enc", "UTF-8", str(path), "-"], capture_output=True, timeout=TIMEOUT)
        if done.returncode:
            raise ToolError("Cannot read this PDF (damaged or protected by a password).")
        return done.stdout.decode("utf-8", "replace").split("\f")
    try:
        from pypdf import PdfReader
    except ImportError:
        raise ToolError("No PDF reader: install poppler-utils (sudo dnf install poppler-utils).") from None
    return [page.extract_text() or "" for page in PdfReader(str(path)).pages]


def extract(path: Path) -> str:
    stat = path.stat()
    if stat.st_size > MAX_SIZE:
        raise ToolError("PDF too large (over %d MB)." % (MAX_SIZE // 1_000_000))
    key = (str(path), stat.st_mtime_ns, stat.st_size)
    if key not in _cache:
        try:
            pages = _pages(path)
        except ToolError:
            raise
        except Exception as e:  # noqa: BLE001 - a broken file must not end the program
            raise ToolError("Cannot read this PDF (%s)." % e) from None
        if not any(p.strip() for p in pages):
            raise ToolError("This PDF has no text, only pictures (a scan). Attach a screenshot of the page instead.")
        while len(_cache) >= 4:
            _cache.pop(next(iter(_cache)))
        _cache[key] = "\n".join("--- page %d ---\n%s" % (n, p.rstrip())
                                for n, p in enumerate(pages, 1) if p.strip())
    return _cache[key]
