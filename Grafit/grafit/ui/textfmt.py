"""Tiny markdown-to-HTML converter for the chat view (code fences, `code`, **bold**)."""
import html
import re

from ..core.i18n import tr
from .highlight import colorize

_FENCE = re.compile(r"```[^\n]*\n.*?(?:```|\Z)", re.S)
SNIPPETS = {}          # code of the finished blocks on screen, by the id in their "copy:" link


def copy_link(code: str, label: str = "") -> str:
    key = "%x" % (hash(code) & 0xffffffffffff)
    SNIPPETS[key] = code
    return '<div align="right"><a class="step" href="copy:%s">%s</a></div>' % (key, label or tr("⧉ kopiuj"))


def _inline(t: str) -> str:
    t = html.escape(t)
    t = re.sub(r"(?m)^#{1,6} +(.+)$", r"<b>\1</b>", t)
    t = re.sub(r"(?m)^( *)[-*] +", lambda m: "&nbsp;" * (2 + len(m.group(1))) + "• ", t)
    t = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*\n]+)\*\*", r"<b>\1</b>", t)
    return t.replace("\n", "<br>")


def md_to_html(text: str) -> str:
    out, pos = [], 0
    for m in _FENCE.finditer(text):
        out.append(_inline(text[pos:m.start()].strip("\n")))
        first, body = m.group(0).split("\n", 1)
        if body.endswith("```"):           # a block still being written gets no button yet
            body = body[:-3]
            out.append(copy_link(body.rstrip("\n")))
        out.append('<pre class="code">%s</pre>' % colorize(body.rstrip("\n"), first[3:].strip().split(" ")[0]))
        pos = m.end()
    out.append(_inline(text[pos:].lstrip("\n") if pos else text))
    return "".join(out)
