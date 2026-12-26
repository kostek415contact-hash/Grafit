"""Finding models on Hugging Face: language models and models for pictures."""
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from ..core.i18n import tr
from . import hubnet, model_download, plugins_hub

NOT_A_MODEL = re.compile(r"(?i)(^|/)(mmproj|mtp|dflash|imatrix|ggml-vocab)|(^|/)(mtp|draft|engram)/")
# ---------- models (Hugging Face)
TEXT_TASKS = ("", "text-generation", "image-text-to-text", "any-to-any")


def search_models(text: str, sort: str = "downloads", limit: int = 30, author: str = "") -> list:
    """GGUF repositories of models that can chat (picture and video generators are left out)."""
    query = {"filter": "gguf", "sort": sort, "limit": str(limit), "full": "true"}
    if text:
        query["search"] = text
    if author:
        query["author"] = author
    rows = json.loads(hubnet.fetch("%s/api/models?%s" % (hubnet.HF, urllib.parse.urlencode(query))))
    return [row for row in map(_row, rows) if row and row["task"] in TEXT_TASKS]


def search_images(text: str, sort: str = "downloads", limit: int = 80) -> list:
    """Repositories of picture generators; add-ons (LoRA) and formats ComfyUI cannot load as one file are out."""
    query = {"pipeline_tag": "text-to-image", "sort": sort, "limit": str(limit), "full": "true"}
    if text:
        query["search"] = text
    rows = json.loads(hubnet.fetch("%s/api/models?%s" % (hubnet.HF, urllib.parse.urlencode(query))))
    out = []
    for r in rows:
        tags = [str(t).lower() for t in r.get("tags") or []]
        if "lora" in tags or "gguf" in tags or plugins_hub.NOT_FULL.search(str(r.get("id", ""))):
            continue
        files = [str(s.get("rfilename", "")) for s in r.get("siblings") or []]
        if files and not any(_checkpoint_name(f) for f in files):
            continue
        row = _row(r)
        if row:
            out.append(row)
    return out


def _checkpoint_name(path: str) -> bool:
    return "/" not in path and path.lower().endswith((".safetensors", ".ckpt")) and not plugins_hub.NOT_FULL.search(path)


def checkpoint_files(repo: str) -> dict:
    """Whole checkpoints of one repository (the files ComfyUI loads on their own)."""
    if not plugins_hub.REPO.match(repo):
        raise ValueError(tr("zła nazwa repozytorium"))
    out = []
    for r in json.loads(hubnet.fetch("%s/api/models/%s/tree/main" % (hubnet.HF, repo))):
        path = str(r.get("path", ""))
        lfs = r.get("lfs") or {}
        size = int(lfs.get("size") or r.get("size") or 0)
        # smaller files are add-ons (LoRA, VAE), not models
        if r.get("type") == "file" and model_download._safe_path(path) and _checkpoint_name(path) and size >= 1_500_000_000:
            out.append({"label": path, "files": [{"path": path, "size": size, "sha": str(lfs.get("oid") or "")}],
                        "size": size})
    return {"models": sorted(out, key=lambda m: m["size"]), "mmproj": []}


def _row(r: dict):
    repo = str(r.get("id", ""))
    if not plugins_hub.REPO.match(repo):
        return None
    tags = [str(t) for t in r.get("tags") or []]
    base = next((t[11:] for t in tags if t.startswith("base_model:") and plugins_hub.REPO.match(t[11:])), "")
    return {"repo": repo, "downloads": int(r.get("downloads") or 0), "likes": int(r.get("likes") or 0),
            "task": str(r.get("pipeline_tag") or ""), "base": base,
            "updated": str(r.get("lastModified") or r.get("createdAt") or ""),
            "thinks": "reasoning" in tags, "gated": bool(r.get("gated"))}


def model_info(repo: str) -> dict:
    if not plugins_hub.REPO.match(repo):
        raise ValueError(tr("zła nazwa repozytorium"))
    row = _row(dict(json.loads(hubnet.fetch("%s/api/models/%s" % (hubnet.HF, repo))), id=repo))
    return row
