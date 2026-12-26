"""File names in the chat that open the file in the editor."""
import html
import re
import time
from urllib.parse import quote, unquote

from ..workspace import attach
from ..workspace.project import Project, ToolError

NAME = re.compile(r"(?<![\w/@.:-])@?((?:[\w.\-]+/)*[\w.\-]*\w\.[A-Za-z][A-Za-z0-9]{0,7})(?::(\d{1,6}))?(?![\w/])")
TAG = re.compile(r"(<[^>]*>)")
KEEP = 15                                   # seconds the list of names is trusted
_names = {}                                 # project root -> (when, {file name: path, or "" when ambiguous})
_made = {}                                  # (project root, html) -> (when, html with links); the chat is redrawn often


def _by_name(project: Project, name: str) -> str:
    when, found = _names.get(str(project.root), (None, {}))
    if when is None or time.monotonic() - when > KEEP:      # the clock starts near 0 when the computer does
        found = {}
        for rel in attach.list_files(project, 20000):
            short = rel.rsplit("/", 1)[-1]
            found[short] = "" if short in found else rel
        _names[str(project.root)] = (time.monotonic(), found)
    return found.get(name, "")


def find(project: Project, name: str) -> str:
    """Path in the project of the file that `name` means, or "" (also when two files have that name)."""
    try:
        path = project.resolve(name)
        if path.is_file():
            return project.rel(path)
    except (ToolError, OSError, ValueError):
        return ""
    return "" if "/" in name else _by_name(project, name)


def link(rel: str, shown: str, line: str = "", css: str = "step") -> str:
    """`shown` is already HTML."""
    return '<a class="%s" href="file:%s:%s">%s</a>' % (css, quote(rel), line or "", shown)


def target(url: str):
    """(path, line) of a link made above."""
    rel, _, line = url[len("file:"):].rpartition(":")
    return unquote(rel), int(line or 0)


def linkify(project: Project, markup: str) -> str:
    """Turns names of existing files into links; code blocks and links stay as they are."""
    if not project:
        return markup
    key = (str(project.root), markup)
    kept = _made.get(key)
    if kept and time.monotonic() - kept[0] <= KEEP:
        return kept[1]
    out, skip = [], 0
    for part in TAG.split(markup):
        if part.startswith("<"):
            if part.startswith(("<pre", "<a ")):
                skip += 1
            elif part.startswith(("</pre", "</a>")):
                skip -= 1
        elif not skip:
            def made(m):
                rel = find(project, html.unescape(m.group(1)))
                return link(rel, m.group(0), m.group(2), "path") if rel else m.group(0)
            part = NAME.sub(made, part)
        out.append(part)
    if len(_made) > 600:
        _made.clear()
    _made[key] = (time.monotonic(), "".join(out))
    return _made[key][1]
