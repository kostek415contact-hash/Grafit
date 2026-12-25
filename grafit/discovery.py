"""Auto-detection of llama-server binaries and GGUF models."""
import os
import re
import shutil
import subprocess
from pathlib import Path

SPLIT_RE = re.compile(r"-(\d{5})-of-(\d{5})\.gguf$", re.I)
SKIP_DIRS = {"build", ".git", "node_modules", "blobs", "__pycache__"}
MIN_MODEL_BYTES = 50 * 1024 * 1024


def _is_exec(p: Path) -> bool:
    return p.is_file() and os.access(p, os.X_OK)


def find_binaries(extra=()) -> list:
    """Candidate llama-server paths (ollama's internal copy is skipped)."""
    home = Path.home()
    cands = []
    w = shutil.which("llama-server")
    if w:
        cands.append(Path(w))
    cands += [home / ".unsloth/llama.cpp/build/bin/llama-server",
              home / "llama.cpp/build/bin/llama-server",
              Path("/usr/local/bin/llama-server"), Path("/usr/bin/llama-server"),
              Path("/opt/llama.cpp/build/bin/llama-server")]
    cands += [Path(x) for x in extra if x]
    for pat in ("*/llama.cpp/build/bin/llama-server", ".*/llama.cpp/build/bin/llama-server",
                "*/build/bin/llama-server"):
        try:
            cands += list(home.glob(pat))
        except OSError:
            pass
    seen, out = set(), []
    for c in cands:
        try:
            real = str(c.resolve())
        except OSError:
            continue
        if "ollama" in real.lower() or real in seen or not _is_exec(Path(real)):
            continue
        seen.add(real)
        out.append(str(c))
    return out


def _run(cmd, timeout) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, errors="replace")
        return (r.stdout or "") + "\n" + (r.stderr or "")
    except (OSError, subprocess.TimeoutExpired):
        return ""


def probe_binary(path: str, timeout: int = 20) -> dict:
    """Version, visible GPUs and supported options of a llama-server binary."""
    ver = _run([path, "--version"], timeout)
    m = re.search(r"version:\s*(.+)", ver)
    dev = _run([path, "--list-devices"], timeout)
    devices = [l.strip() for l in dev.splitlines() if re.match(r"^\s+\S+:\s+.+\(\d+ MiB", l)]
    helptxt = _run([path, "--help"], timeout)
    return {"path": path, "version": m.group(1).strip() if m else "",
            "devices": devices, "gpu": bool(devices),
            "ok": bool(m or helptxt.strip()),
            "n_cpu_moe": "--n-cpu-moe" in helptxt, "fit": "--fit" in helptxt,
            "flash_attn": "--flash-attn" in helptxt}


def default_model_roots(models_dir=None) -> list:
    home = Path.home()
    hf = os.environ.get("HF_HUB_CACHE") or str(
        Path(os.environ.get("HF_HOME") or home / ".cache/huggingface") / "hub")
    roots = [Path(hf)]
    if models_dir:
        roots.append(Path(models_dir).expanduser())
    roots.append(home / ".unsloth")
    return [r for r in roots if r.is_dir()]


def _repo_of(path: Path) -> str:
    for part in path.parts:
        if part.startswith("models--"):
            return part[len("models--"):].replace("--", "/")
    try:                                   # downloaded by Grafit: the folder says where from
        repo = (path.parent / ".grafit-repo").read_text(encoding="utf-8").strip()
        if re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            return repo
    except OSError:
        pass
    owner, name = path.parent.parent.name, path.parent.name       # owner/Name-GGUF/file.gguf
    return "%s/%s" % (owner, name) if name.upper().endswith("-GGUF") and owner else ""


def find_models(roots, max_depth: int = 7) -> list:
    """GGUF files: first part of split models only; mmproj and draft models are labelled."""
    found = {}
    for root in roots:
        root = Path(root)
        base = len(root.parts)
        for dp, dn, fn in os.walk(root):
            depth = len(Path(dp).parts) - base
            dn[:] = [d for d in dn if d not in SKIP_DIRS] if depth < max_depth else []
            for f in fn:
                if not f.lower().endswith(".gguf") or f.lower().startswith("ggml-vocab"):
                    continue
                m = SPLIT_RE.search(f)
                if m and m.group(1) != "00001":
                    continue
                full = Path(dp) / f
                try:
                    size = full.stat().st_size
                except OSError:
                    continue
                parts, name = 1, f[:-5]
                if m:
                    parts, name = int(m.group(2)), f[:m.start()]
                    for sib in Path(dp).glob(name + "-*-of-*.gguf"):
                        if sib != full:
                            try:
                                size += sib.stat().st_size
                            except OSError:
                                pass
                if size < MIN_MODEL_BYTES:
                    continue
                low = str(full).lower()
                if "mmproj" in f.lower():
                    kind = "mmproj"
                elif any(k in low for k in ("dflash", "/mtp/", "draft")):
                    kind = "draft"
                else:
                    kind = "model"
                try:
                    key = str(full.resolve())
                except OSError:
                    key = str(full)
                found[key] = {"path": str(full), "name": name, "size": size, "parts": parts,
                              "kind": kind, "repo": _repo_of(full)}
    order = {"model": 0, "draft": 1, "mmproj": 2}
    return sorted(found.values(), key=lambda m: (order[m["kind"]], m["name"].lower()))


def find_mmproj(model_path: str) -> str:
    """The vision projector next to a model ("" if there is none)."""
    folder = Path(model_path).expanduser().parent
    found = sorted(folder.glob("*mmproj*.gguf")) if folder.is_dir() else []
    return str(found[0]) if found else ""
