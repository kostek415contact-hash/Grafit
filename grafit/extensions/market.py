"""Where plugins and models come from: plugin marketplaces on GitHub and GGUF files on Hugging Face.
Network code only, no windows."""
import hashlib
import io
import json
import os
import re
import shutil
import threading
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

from . import ext, plugins
from ..core.paths import data_dir
from .plugins import installed_dir
from ..core.i18n import tr

HF = "https://huggingface.co"
CODELOAD = "https://codeload.github.com"
RAW = "https://raw.githubusercontent.com"
MARKETS = ("anthropics/claude-plugins-official", "anthropics/skills")
REPO = re.compile(r"\A[A-Za-z0-9][\w.-]*/[\w.-]+\Z")
MAX_ZIP = 80_000_000
MAX_TEXT = 100_000
MAX_PART, MAX_TOTAL = 2_000_000, 20_000_000     # a plugin with programs: one file, all of them
MAX_FILES = 200
NOT_FULL = re.compile(r"(?i)lora|lycoris|controlnet|inpaint|refiner|(^|[-_/])(vae|unet)([-_.]|$)")
NOT_A_MODEL = re.compile(r"(?i)(^|/)(mmproj|mtp|dflash|imatrix|ggml-vocab)|(^|/)(mtp|draft|engram)/")


def _open(url: str, headers=None, timeout: int = 30):
    req = urllib.request.Request(url, headers=dict({"User-Agent": "Grafit"}, **(headers or {})))
    return urllib.request.urlopen(req, timeout=timeout)


def fetch(url: str, limit: int = 8_000_000) -> bytes:
    with _open(url) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError(tr("odpowiedź jest zbyt duża"))
    return data


def reason(e: Exception) -> str:
    code = getattr(e, "code", None)
    if code in (401, 403):
        return tr("serwer odmówił (model wymaga konta albo przyjęcia licencji)")
    if code == 404:
        return tr("nie znaleziono")
    if code == 429:
        return tr("za dużo zapytań, spróbuj za chwilę")
    if isinstance(e, urllib.error.URLError):
        return tr("brak połączenia (%s)") % e.reason
    return str(e) or type(e).__name__


class Task(QThread):
    """One function in the background; done(result, error)."""
    done = pyqtSignal(object, str)
    _active = set()

    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args
        Task._active.add(self)
        self.finished.connect(lambda: Task._active.discard(self))

    def run(self):
        try:
            self.done.emit(self.fn(*self.args), "")
        except Exception as e:  # noqa: BLE001 - shown to the user
            self.done.emit(None, reason(e))


# ---------- models (Hugging Face)
TEXT_TASKS = ("", "text-generation", "image-text-to-text", "any-to-any")


def search_models(text: str, sort: str = "downloads", limit: int = 30, author: str = "") -> list:
    """GGUF repositories of models that can chat (picture and video generators are left out)."""
    query = {"filter": "gguf", "sort": sort, "limit": str(limit), "full": "true"}
    if text:
        query["search"] = text
    if author:
        query["author"] = author
    rows = json.loads(fetch("%s/api/models?%s" % (HF, urllib.parse.urlencode(query))))
    return [row for row in map(_row, rows) if row and row["task"] in TEXT_TASKS]


def search_images(text: str, sort: str = "downloads", limit: int = 80) -> list:
    """Repositories of picture generators; add-ons (LoRA) and formats ComfyUI cannot load as one file are out."""
    query = {"pipeline_tag": "text-to-image", "sort": sort, "limit": str(limit), "full": "true"}
    if text:
        query["search"] = text
    rows = json.loads(fetch("%s/api/models?%s" % (HF, urllib.parse.urlencode(query))))
    out = []
    for r in rows:
        tags = [str(t).lower() for t in r.get("tags") or []]
        if "lora" in tags or "gguf" in tags or NOT_FULL.search(str(r.get("id", ""))):
            continue
        files = [str(s.get("rfilename", "")) for s in r.get("siblings") or []]
        if files and not any(_checkpoint_name(f) for f in files):
            continue
        row = _row(r)
        if row:
            out.append(row)
    return out


def _checkpoint_name(path: str) -> bool:
    return "/" not in path and path.lower().endswith((".safetensors", ".ckpt")) and not NOT_FULL.search(path)


def checkpoint_files(repo: str) -> dict:
    """Whole checkpoints of one repository (the files ComfyUI loads on their own)."""
    if not REPO.match(repo):
        raise ValueError(tr("zła nazwa repozytorium"))
    out = []
    for r in json.loads(fetch("%s/api/models/%s/tree/main" % (HF, repo))):
        path = str(r.get("path", ""))
        lfs = r.get("lfs") or {}
        size = int(lfs.get("size") or r.get("size") or 0)
        # smaller files are add-ons (LoRA, VAE), not models
        if r.get("type") == "file" and _safe_path(path) and _checkpoint_name(path) and size >= 1_500_000_000:
            out.append({"label": path, "files": [{"path": path, "size": size, "sha": str(lfs.get("oid") or "")}],
                        "size": size})
    return {"models": sorted(out, key=lambda m: m["size"]), "mmproj": []}


def _row(r: dict):
    repo = str(r.get("id", ""))
    if not REPO.match(repo):
        return None
    tags = [str(t) for t in r.get("tags") or []]
    base = next((t[11:] for t in tags if t.startswith("base_model:") and REPO.match(t[11:])), "")
    return {"repo": repo, "downloads": int(r.get("downloads") or 0), "likes": int(r.get("likes") or 0),
            "task": str(r.get("pipeline_tag") or ""), "base": base,
            "updated": str(r.get("lastModified") or r.get("createdAt") or ""),
            "thinks": "reasoning" in tags, "gated": bool(r.get("gated"))}


def model_info(repo: str) -> dict:
    if not REPO.match(repo):
        raise ValueError(tr("zła nazwa repozytorium"))
    row = _row(dict(json.loads(fetch("%s/api/models/%s" % (HF, repo))), id=repo))
    return row


def clean_markdown(text: str, base: str) -> str:
    """A README as plain Markdown: no front matter or HTML, pictures and links with full addresses."""
    def full(address: str) -> str:
        address = address.strip()
        if address.startswith(("http://", "https://", "#", "mailto:")):
            return address
        return base + urllib.parse.quote(address.lstrip("./"), safe="/?=&%#")

    def html_tags(line: str) -> str:
        if "<" not in line:
            return line
        line = re.sub(r"<img\b[^>]*?\bsrc\s*=\s*[\"']([^\"']+)[\"'][^>]*>", lambda m: "![](%s)" % m.group(1).strip().replace(" ", "%20"), line, flags=re.I)
        line = re.sub(r"<a\b[^>]*?\bhref\s*=\s*[\"']([^\"']+)[\"'][^>]*>([^<]*)</a>", r"[\2](\1)", line, flags=re.I)
        return re.sub(r"</?[A-Za-z][^>\n]*>", "", line).strip()        # indented HTML is not a code block

    text = re.sub(r"\A---\s*\n.*?\n---\s*\n", "", text, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    parts = re.split(r"(```.*?```)", text, flags=re.S)          # code stays as it is
    for i in range(0, len(parts), 2):
        part = "\n".join(html_tags(line) for line in parts[i].split("\n"))
        part = re.sub(r"\]\(\s*([^)\s]+)(\s+\"[^\"]*\")?\s*\)", lambda m: "](%s)" % full(m.group(1)), part)
        parts[i] = re.sub(r"(?<!!)\[\s*\]\([^)]*\)", "", part)
    return re.sub(r"\n{3,}", "\n\n", "".join(parts)).strip()[:40000]


def pictures(markdown: str) -> list:
    """Addresses of the pictures a cleaned README shows."""
    return list(dict.fromkeys(re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", markdown)))[:24]


def picture(url: str) -> bytes:
    if not url.startswith(("https://", HF + "/", RAW + "/")):
        raise ValueError(tr("adres obrazka musi być https"))
    return fetch(url, 6_000_000)


def readme(repo: str) -> str:
    """The model card."""
    if not REPO.match(repo):
        raise ValueError(tr("zła nazwa repozytorium"))
    text = fetch("%s/%s/raw/main/README.md" % (HF, repo), 1_000_000).decode("utf-8", "replace")
    return clean_markdown(text, "%s/%s/resolve/main/" % (HF, repo))


def avatar(org: str) -> str:
    """Path of the organisation's picture, downloaded once ("" if it has none)."""
    if not re.fullmatch(r"[A-Za-z0-9][\w.-]*", org):
        return ""
    target = data_dir() / "avatars" / org
    if target.is_file():
        return str(target) if target.stat().st_size else ""
    target.parent.mkdir(parents=True, exist_ok=True)
    data = b""
    try:
        for kind in ("organizations", "users"):
            try:
                url = json.loads(fetch("%s/api/%s/%s/avatar" % (HF, kind, org), 100_000)).get("avatarUrl", "")
            except urllib.error.HTTPError:
                continue
            if url.startswith("/"):
                url = HF + url
            if url.startswith(("https://", HF)):
                data = fetch(url, 3_000_000)
            break
    except urllib.error.URLError:
        return ""                          # no network now: ask again another time
    target.write_bytes(data)
    return str(target) if data else ""


def _safe_path(path: str) -> bool:
    return bool(path) and not path.startswith("/") and "\\" not in path \
        and all(part not in ("", ".", "..") for part in path.split("/"))


def model_files(repo: str) -> dict:
    """{"models": [{label, files, size}], "mmproj": [{label, files, size}]} of one repository."""
    if not REPO.match(repo):
        raise ValueError(tr("zła nazwa repozytorium"))
    rows = json.loads(fetch("%s/api/models/%s/tree/main?recursive=true" % (HF, repo)))
    models, vision = {}, []
    for r in rows:
        path = str(r.get("path", ""))
        if r.get("type") != "file" or not path.lower().endswith(".gguf") or not _safe_path(path):
            continue
        lfs = r.get("lfs") or {}
        f = {"path": path, "size": int(lfs.get("size") or r.get("size") or 0), "sha": str(lfs.get("oid") or "")}
        name = path.rsplit("/", 1)[-1][:-5]
        if "mmproj" in name.lower():
            vision.append({"label": name, "files": [f], "size": f["size"]})
        elif not NOT_A_MODEL.search(path):
            key = re.sub(r"-\d{5}-of-\d{5}$", "", name)
            m = models.setdefault(key, {"label": key, "files": [], "size": 0})
            m["files"].append(f)
            m["size"] += f["size"]
    for m in models.values():
        m["files"].sort(key=lambda f: f["path"])
    return {"models": sorted(models.values(), key=lambda m: m["size"]),
            "mmproj": sorted(vision, key=lambda m: m["size"])}


def model_folder(models_dir: str, repo: str) -> Path:
    if not REPO.match(repo):
        raise ValueError(tr("zła nazwa repozytorium"))
    owner, name = repo.split("/")
    return Path(models_dir).expanduser() / owner / name


class Download(QThread):
    """Files of one model, continued where an earlier attempt stopped and checked against their hash."""
    progress = pyqtSignal(object, object)     # bytes done, bytes of everything
    done = pyqtSignal(str, str)               # first model file ("" if not finished), error

    def __init__(self, repo: str, files: list, folder: Path):
        super().__init__()
        self.repo, self.files, self.folder = repo, files, Path(folder)
        self.total = sum(f["size"] for f in files)
        self.current = 0
        self.stop = threading.Event()

    def target(self, f: dict) -> Path:
        return self.folder / f["path"].rsplit("/", 1)[-1]

    def missing(self) -> int:
        out = 0
        for f in self.files:
            t = self.target(f)
            if not t.is_file():
                part = t.with_name(t.name + ".part")
                out += f["size"] - (part.stat().st_size if part.is_file() else 0)
        return max(0, out)

    def run(self):
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            (self.folder / ".grafit-repo").write_text(self.repo, encoding="utf-8")
            free = shutil.disk_usage(self.folder).free
            if self.missing() + 500_000_000 > free and self.total > 10_000_000:
                raise ValueError(tr("za mało miejsca na dysku: trzeba %.1f GB, wolne %.1f GB")
                                 % (self.missing() / 1024 ** 3, free / 1024 ** 3))
            for f in self.files:
                if not self._one(f):
                    self.done.emit("", "")
                    return
            self.done.emit(str(self.target(self.files[0])), "")
        except Exception as e:  # noqa: BLE001
            self.done.emit("", reason(e))

    def _one(self, f: dict) -> bool:
        target = self.target(f)
        if target.is_file() and target.stat().st_size == f["size"]:
            self.current += f["size"]
            return True
        part = target.with_name(target.name + ".part")
        have = part.stat().st_size if part.is_file() else 0
        if have > f["size"]:
            have = 0
        digest = hashlib.sha256()
        if have:
            with open(part, "rb") as old:
                while chunk := old.read(4 << 20):
                    digest.update(chunk)
                    if self.stop.is_set():
                        return False
        if have < f["size"]:
            url = "%s/%s/resolve/main/%s" % (HF, self.repo, urllib.parse.quote(f["path"]))
            with _open(url, {"Range": "bytes=%d-" % have} if have else None, 60) as r:
                if have and r.status != 206:              # the server starts from the beginning
                    have, digest = 0, hashlib.sha256()
                with open(part, "ab" if have else "wb") as out:
                    shown = 0
                    while chunk := r.read(1 << 20):
                        out.write(chunk)
                        digest.update(chunk)
                        have += len(chunk)
                        if have - shown >= 8 << 20 or have == f["size"]:
                            shown = have
                            self.progress.emit(self.current + have, self.total)
                        if self.stop.is_set():
                            return False
                        if have > f["size"]:
                            raise ValueError(tr("serwer wysłał więcej danych, niż zapowiedział"))
        if have != f["size"]:
            raise ValueError(tr("pobieranie przerwane; kliknij „Pobierz” jeszcze raz, żeby dokończyć"))
        if f.get("sha") and digest.hexdigest() != f["sha"]:
            part.unlink()
            raise ValueError(tr("plik jest uszkodzony (inna suma kontrolna); pobierz jeszcze raz"))
        os.replace(part, target)
        self.current += f["size"]
        return True


# ---------- plugins (marketplaces in the Claude Code format)
_zips = {}


def repo_zip(repo: str, ref: str = "") -> zipfile.ZipFile:
    ref = ref or "HEAD"
    if not REPO.match(repo) or not re.fullmatch(r"[\w./-]+", ref) or ".." in ref:
        raise ValueError(tr("zły adres repozytorium"))
    key = (repo, ref)
    if key not in _zips:
        data = fetch("%s/%s/zip/%s" % (CODELOAD, repo, ref), MAX_ZIP)
        if len(_zips) >= 3:
            _zips.pop(next(iter(_zips)))
        _zips[key] = data
    return zipfile.ZipFile(io.BytesIO(_zips[key]))


def _prefix(z: zipfile.ZipFile) -> str:
    names = z.namelist()
    return names[0].split("/")[0] + "/" if names else ""


def _clean(path: str) -> str:
    """"./a/b/" -> "a/b"; refuses to leave the repository."""
    path = str(path).strip()
    while path.startswith("./"):
        path = path[2:]
    path = path.strip("/")
    if path in ("", "."):
        return ""
    if not _safe_path(path):
        raise ValueError(tr("podejrzana ścieżka w katalogu: %s") % path)
    return path


def source_of(entry: dict, market: str) -> tuple:
    """(repository, ref, folder) holding a catalog entry, or None when it cannot be fetched."""
    src = entry.get("source")
    if isinstance(src, str):
        return market, "", _clean(src)
    if not isinstance(src, dict):
        return None
    address = str(src.get("repo") or src.get("url") or "")
    m = re.fullmatch(r"(?:https://github\.com/|git@github\.com:)?([\w.-]+/[\w.-]+?)(?:\.git)?/?", address)
    if not m:
        return None
    return m.group(1), str(src.get("sha") or src.get("ref") or ""), _clean(src.get("path", ""))


def _cache(market: str) -> Path:
    return data_dir() / "markets" / (market.replace("/", "__") + ".json")


def catalog(market: str, refresh: bool = False) -> list:
    """Entries of one marketplace; kept on disk until refreshed."""
    if not REPO.match(market):
        raise ValueError(tr("podaj repozytorium jako właściciel/nazwa"))
    cache = _cache(market)
    if not refresh and cache.is_file():
        try:
            return json.loads(cache.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    # only the listing itself, not the whole repository
    try:
        listing = json.loads(fetch("%s/%s/HEAD/.claude-plugin/marketplace.json" % (RAW, market)))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError(tr("to repozytorium nie jest katalogiem pluginów")) from None
        raise
    out = []
    for e in listing.get("plugins", []):
        if isinstance(e, dict) and e.get("name") and source_of(e, market):
            out.append({"name": str(e["name"]), "description": str(e.get("description", "")),
                        "category": str(e.get("category", "")), "source": e["source"],
                        "skills": e.get("skills"), "mcpServers": e.get("mcpServers"), "market": market})
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def plugin_id(entry: dict) -> str:
    return re.sub(r"[^\w.-]", "-", "%s--%s" % (entry["market"].split("/")[0], entry["name"])).lstrip(".")


def _collect(entry: dict) -> tuple:
    """(archive, {file in Grafit: name in the archive}, left out, README name, address of the folder)."""
    found = source_of(entry, entry["market"])
    if not found:
        raise ValueError(tr("tego źródła nie umiem pobrać"))
    repo, ref, folder = found
    z = repo_zip(repo, ref)
    root = _prefix(z) + (folder + "/" if folder else "")
    inside = {n[len(root):]: n for n in z.namelist() if n.startswith(root) and not n.endswith("/")}
    skill_dirs = None
    if isinstance(entry.get("skills"), list):
        skill_dirs = [_clean(s) for s in entry["skills"]]
    files, skipped = {}, set()
    for rel, name in inside.items():
        if not _safe_path(rel) or z.getinfo(name).file_size > MAX_TEXT:
            continue
        parts = rel.split("/")
        if parts[0] in ("hooks", "agents") or parts[-1] in (".mcp.json", "hooks.json"):
            if parts[0] == "agents" and len(parts) == 2 and rel.endswith(".md") and skill_dirs is None:
                files["agents/" + parts[1]] = name
        elif parts[0] == "commands" and rel.endswith(".md") and skill_dirs is None:
            files["commands/" + parts[-1]] = name
        elif parts[-1] == "SKILL.md":
            where = "/".join(parts[:-1])
            wanted = where in skill_dirs if skill_dirs is not None else (parts[0] == "skills" or not where)
            if wanted:
                skill = re.sub(r"[^\w.-]", "-", parts[-2] if len(parts) > 1 else entry["name"]).lstrip(".")
                files["skills/%s/SKILL.md" % (skill or "skill")] = name
    readme_name = inside.get("README.md")
    if readme_name and z.getinfo(readme_name).file_size > 1_000_000:
        readme_name = None
    where = "%s/%s/%s" % (repo, ref or "HEAD", folder + "/" if folder else "")
    return z, files, sorted(skipped), readme_name, where, inside


def _runnable(z, entry: dict, inside: dict) -> tuple:
    """(MCP servers, hooks) the plugin declares."""
    def read(rel: str) -> dict:
        name = inside.get(rel)
        if not name or z.getinfo(name).file_size > MAX_TEXT:
            return {}
        try:
            data = json.loads(z.read(name).decode("utf-8", "replace"))
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    manifest = read(".claude-plugin/plugin.json")
    servers = ext.servers_from(entry.get("mcpServers"), read(".mcp.json"),
                               manifest.get("mcpServers") if isinstance(manifest.get("mcpServers"), dict) else None)
    hooks = ext.hooks_from(read("hooks/hooks.json"),
                           manifest.get("hooks") if isinstance(manifest.get("hooks"), dict) else None)
    return servers, hooks


def _left_out(skipped: list, inside: dict, servers: dict, hooks: dict) -> list:
    """Also name MCP and hook files that hold nothing Grafit can run."""
    out = set(skipped)
    if not servers and any(r.split("/")[-1] == ".mcp.json" for r in inside):
        out.add("MCP")
    if not hooks and any(r.startswith("hooks/") for r in inside):
        out.add(tr("hooki"))
    return sorted(out)


def _copy_files(z, inside: dict, out: Path):
    """The whole plugin folder, needed by its servers and hooks."""
    total = count = 0
    for rel, name in inside.items():
        size = z.getinfo(name).file_size
        if not _safe_path(rel) or size > MAX_PART:
            continue
        total, count = total + size, count + 1
        if total > MAX_TOTAL or count > 600:
            raise ValueError(tr("plugin jest za duży, żeby go bezpiecznie zainstalować"))
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(z.read(name))


def _readme_of(z, name: str, where: str) -> str:
    if not name:
        return ""
    return clean_markdown(z.read(name).decode("utf-8", "replace"), "%s/%s" % (RAW, where))


def _front_lines(files: list) -> dict:
    """{"commands": [(name, description)], "skills": [...]} from (path in Grafit, text) pairs."""
    out = {"commands": [], "skills": [], "agents": []}
    for rel, text in sorted(files):
        meta, body = plugins._front(text)
        kind = rel.split("/")[0]
        if kind not in out:
            continue
        name = (Path(rel).stem if kind == "commands"
                else meta.get("name") or (Path(rel).stem if kind == "agents" else rel.split("/")[1]))
        first = next((x.strip("# ") for x in body.splitlines() if x.strip()), "")
        out[kind].append((name, (meta.get("description") or first)[:300]))
    return out


def describe_plugin(entry: dict) -> dict:
    """What a catalog entry would add, without installing it."""
    z, files, skipped, readme_name, where, inside = _collect(entry)
    servers, hooks = _runnable(z, entry, inside)
    skipped = _left_out(skipped, inside, servers, hooks)
    out = _front_lines([(rel, z.read(name).decode("utf-8", "replace")) for rel, name in files.items()])
    repo, ref, folder = where.split("/")[0] + "/" + where.split("/")[1], where.split("/")[2], where.split("/", 3)[3]
    return dict(out, skipped=skipped, readme=_readme_of(z, readme_name, where),
                mcp={n: ext.command_line(v) for n, v in servers.items()},
                hooks=[(e, c) for e, rows in hooks.items() for _m, c, _t in rows],
                url="https://github.com/%s/tree/%s/%s" % (repo, ref, folder))


def describe_installed(pid: str) -> dict:
    """The same for an installed plugin, read from disk."""
    root = installed_dir() / pid
    meta = json.loads((root / "plugin.json").read_text(encoding="utf-8"))
    files = [(f.relative_to(root).as_posix(), f.read_text(encoding="utf-8", errors="replace"))
             for f in root.rglob("*.md")]
    readme_file = root / "README.md"
    info = ext.declared(pid)
    return dict(_front_lines([(r, t) for r, t in files if not r.startswith("files/")]),
                mcp={n: ext.command_line(v) for n, v in info["servers"].items()},
                hooks=[(e, c) for e, rows in info["hooks"].items() for _m, c, _t in rows],
                skipped=meta.get("skipped", []), url=meta.get("url", ""),
                readme=readme_file.read_text(encoding="utf-8") if readme_file.is_file() else "")


def install_plugin(entry: dict) -> dict:
    """Copy the text parts (commands and skills) of a plugin. Hooks, MCP servers and programs stay out."""
    z, files, skipped, readme_name, where, inside = _collect(entry)
    servers, hooks = _runnable(z, entry, inside)
    skipped = _left_out(skipped, inside, servers, hooks)
    if not files and not servers and not hooks:
        what = ", ".join(skipped) or tr("programy")
        raise ValueError(tr("nie ma tu komend ani umiejętności (%s), Grafit tego nie obsługuje") % what)
    if len(files) > MAX_FILES:
        raise ValueError(tr("plugin ma zbyt wiele plików"))
    target = installed_dir() / plugin_id(entry)
    fresh = target.with_name("." + target.name)
    shutil.rmtree(fresh, ignore_errors=True)
    fresh.mkdir(parents=True)
    for rel, name in files.items():
        out = fresh / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(z.read(name))
    if servers or hooks:
        _copy_files(z, inside, fresh / "files")
    owner, repo, ref, folder = where.split("/", 3)
    text = _readme_of(z, readme_name, where)
    if text:
        (fresh / "README.md").write_text(text, encoding="utf-8")
    meta = {"url": "https://github.com/%s/%s/tree/%s/%s" % (owner, repo, ref, folder),
            "name": entry["name"], "description": entry.get("description", ""), "market": entry["market"],
            "commands": sum(r.startswith("commands/") for r in files),
            "skills": sum(r.startswith("skills/") for r in files), "skipped": skipped,
            "agents": sum(r.startswith("agents/") for r in files),
            "mcp": sorted(servers), "hooks": sorted(hooks)}
    if isinstance(entry.get("mcpServers"), dict):
        meta["mcpServers"] = entry["mcpServers"]
    (fresh / "plugin.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    shutil.rmtree(target, ignore_errors=True)
    fresh.rename(target)
    return meta


def installed() -> list:
    out = []
    for d in sorted(installed_dir().glob("*")):
        try:
            meta = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not d.name.startswith("."):
            out.append(dict(meta, id=d.name, enabled=not (d / "disabled").exists()))
    return out


def set_enabled(pid: str, on: bool):
    mark = installed_dir() / pid / "disabled"
    if on:
        mark.unlink(missing_ok=True)
    elif mark.parent.is_dir():
        mark.touch()


def remove_plugin(pid: str):
    if pid and pid == Path(pid).name and not pid.startswith("."):
        shutil.rmtree(installed_dir() / pid, ignore_errors=True)
