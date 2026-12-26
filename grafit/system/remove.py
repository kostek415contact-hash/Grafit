"""Deleting a downloaded model: which files go, how much space comes back."""
from pathlib import Path

from ..llm.discovery import SPLIT_RE, find_models


def _parts(path: Path) -> list:
    """All files of a (possibly split) model."""
    m = SPLIT_RE.search(path.name)
    if not m:
        return [path]
    return sorted(path.parent.glob(path.name[:m.start()] + "-*-of-%s.gguf" % m.group(2)))


def _inside(path: Path, roots: list) -> bool:
    return any(path.is_relative_to(Path(r).resolve()) for r in roots)


def gguf_files(path: str, roots: list) -> list:
    """The model, its projector when no other model shares the folder, and what symlinks point to."""
    path = Path(path)
    parts = _parts(path)
    others = [f for f in path.parent.glob("*.gguf") if f not in parts and "mmproj" not in f.name.lower()]
    if not others:
        parts += sorted(path.parent.glob("*mmproj*.gguf"))
    out = []
    for f in parts:
        out.append(f)
        if f.is_symlink():                        # the Hugging Face cache keeps the data in blobs/
            real = f.resolve()
            if real.is_file() and _inside(real, roots):
                out.append(real)
    return out


def size_of(files: list) -> int:
    return sum(f.stat().st_size for f in files if f.is_file() and not f.is_symlink())


def delete_gguf(path: str, roots: list) -> None:
    """Raises OSError when a file cannot be removed."""
    folder = Path(path).parent
    for f in gguf_files(path, roots):
        f.unlink(missing_ok=True)
    if not find_models([folder], 0):
        (folder / ".grafit-repo").unlink(missing_ok=True)
        stops = {Path(r).resolve() for r in roots}
        while folder.resolve() not in stops and _inside(folder.resolve(), roots):
            try:
                folder.rmdir()                    # only succeeds when empty
            except OSError:
                break
            folder = folder.parent
