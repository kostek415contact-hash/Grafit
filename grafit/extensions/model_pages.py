"""What a model's page shows: its README without markup, pictures and the author's avatar."""
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from ..core.paths import data_dir
from ..core.i18n import tr
from . import hubnet, plugins_hub

MAX_TEXT = 100_000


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
    if not url.startswith(("https://", hubnet.HF + "/", hubnet.RAW + "/")):
        raise ValueError(tr("adres obrazka musi być https"))
    return hubnet.fetch(url, 6_000_000)


def readme(repo: str) -> str:
    """The model card."""
    if not plugins_hub.REPO.match(repo):
        raise ValueError(tr("zła nazwa repozytorium"))
    text = hubnet.fetch("%s/%s/raw/main/README.md" % (hubnet.HF, repo), 1_000_000).decode("utf-8", "replace")
    return clean_markdown(text, "%s/%s/resolve/main/" % (hubnet.HF, repo))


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
                url = json.loads(hubnet.fetch("%s/api/%s/%s/avatar" % (hubnet.HF, kind, org), 100_000)).get("avatarUrl", "")
            except urllib.error.HTTPError:
                continue
            if url.startswith("/"):
                url = hubnet.HF + url
            if url.startswith(("https://", hubnet.HF)):
                data = hubnet.fetch(url, 3_000_000)
            break
    except urllib.error.URLError:
        return ""                          # no network now: ask again another time
    target.write_bytes(data)
    return str(target) if data else ""
