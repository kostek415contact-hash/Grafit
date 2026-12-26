"""The plugin catalog: reading marketplaces, installing, describing and removing plugins."""
import io
import json
import re
import shutil
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from . import plugins, ext_config
from ..core.paths import data_dir
from .plugins import installed_dir
from ..core.i18n import tr
from . import hubnet, model_download, model_pages

MARKETS = ("anthropics/claude-plugins-official", "anthropics/skills")
REPO = re.compile(r"\A[A-Za-z0-9][\w.-]*/[\w.-]+\Z")
MAX_ZIP = 80_000_000
MAX_PART, MAX_TOTAL = 2_000_000, 20_000_000     # a plugin with programs: one file, all of them
MAX_FILES = 200
NOT_FULL = re.compile(r"(?i)lora|lycoris|controlnet|inpaint|refiner|(^|[-_/])(vae|unet)([-_.]|$)")
# ---------- plugins (marketplaces in the Claude Code format)
_zips = {}


def repo_zip(repo: str, ref: str = "") -> zipfile.ZipFile:
    ref = ref or "HEAD"
    if not REPO.match(repo) or not re.fullmatch(r"[\w./-]+", ref) or ".." in ref:
        raise ValueError(tr("zły adres repozytorium"))
    key = (repo, ref)
    if key not in _zips:
        data = hubnet.fetch("%s/%s/zip/%s" % (hubnet.CODELOAD, repo, ref), MAX_ZIP)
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
    if not model_download._safe_path(path):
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
        listing = json.loads(hubnet.fetch("%s/%s/HEAD/.claude-plugin/marketplace.json" % (hubnet.RAW, market)))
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
        if not model_download._safe_path(rel) or z.getinfo(name).file_size > model_pages.MAX_TEXT:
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
        if not name or z.getinfo(name).file_size > model_pages.MAX_TEXT:
            return {}
        try:
            data = json.loads(z.read(name).decode("utf-8", "replace"))
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    manifest = read(".claude-plugin/plugin.json")
    servers = ext_config.servers_from(entry.get("mcpServers"), read(".mcp.json"),
                               manifest.get("mcpServers") if isinstance(manifest.get("mcpServers"), dict) else None)
    hooks = ext_config.hooks_from(read("hooks/hooks.json"),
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
        if not model_download._safe_path(rel) or size > MAX_PART:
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
    return model_pages.clean_markdown(z.read(name).decode("utf-8", "replace"), "%s/%s" % (hubnet.RAW, where))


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
                mcp={n: ext_config.command_line(v) for n, v in servers.items()},
                hooks=[(e, c) for e, rows in hooks.items() for _m, c, _t in rows],
                url="https://github.com/%s/tree/%s/%s" % (repo, ref, folder))


def describe_installed(pid: str) -> dict:
    """The same for an installed plugin, read from disk."""
    root = installed_dir() / pid
    meta = json.loads((root / "plugin.json").read_text(encoding="utf-8"))
    files = [(f.relative_to(root).as_posix(), f.read_text(encoding="utf-8", errors="replace"))
             for f in root.rglob("*.md")]
    readme_file = root / "README.md"
    info = ext_config.declared(pid)
    return dict(_front_lines([(r, t) for r, t in files if not r.startswith("files/")]),
                mcp={n: ext_config.command_line(v) for n, v in info["servers"].items()},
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
