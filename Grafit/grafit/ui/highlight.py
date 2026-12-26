"""Colours for code in the chat and in diffs. A small tokenizer: comments, strings, numbers, keywords."""
import html
import re

from .theme import c

_WORDS = set("""
abstract as async await base bool break byte case catch char class const continue def default del delegate do double
elif else enum event except explicit export extends extern false finally fixed float fn for foreach from func function
global goto if implicit import in int interface internal is lambda let lock long match mut namespace new nil None not
null object operator or out override package params pass private protected public raise readonly ref return sbyte sealed
self short signal sizeof static string struct super switch this throw true True False try type typedef typeof uint ulong
unsigned use using var virtual void volatile when where while with yield and auto then fi done echo local elsif
""".split())
_HASH = ("py", "python", "sh", "bash", "shell", "gd", "gdscript", "yaml", "yml", "toml", "cmake", "ruby", "rb")
_C_LIKE = ("c", "h", "cpp", "hpp", "cc", "cs", "csharp", "c#", "java", "js", "javascript", "ts", "typescript", "json",
           "rs", "rust", "go", "kt", "kotlin", "swift", "php", "css", "shader", "hlsl", "glsl", "ino", "qml")

_STRING = r'(?P<s>"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\')'
_REST = r"|(?P<n>\b\d+(?:\.\d+)?[fFdDuUlL]?\b)|(?P<w>\b[A-Za-z_]\w*\b)"
_PATTERNS = {
    "hash": re.compile(r'(?P<c>#[^\n]*)|(?P<t>"""[\s\S]*?(?:"""|\Z))|' + _STRING + _REST),
    "c": re.compile(r"(?P<c>//[^\n]*|/\*[\s\S]*?(?:\*/|\Z))|" + _STRING + _REST),
}
COLORS = {"c": "#7f8c99", "s": "#a6cdb0", "t": "#a6cdb0", "n": "#e3c58a", "w": "#9db6d0", "type": "#c3b1d9"}


def lang_of(path: str) -> str:
    return path.rsplit(".", 1)[-1].lower() if "." in path else ""


def pattern_for(lang: str):
    lang = lang.strip().lower()
    return _PATTERNS["hash"] if lang in _HASH else _PATTERNS["c"] if lang in _C_LIKE else None


def spans(pattern, code: str):
    """(start, length, kind) of everything that gets a colour."""
    for m in pattern.finditer(code):
        kind, text = m.lastgroup, m.group(0)
        if kind == "w" and text not in _WORDS:
            if not (len(text) > 1 and text[0].isupper() and any(x.islower() for x in text)):
                continue
            kind = "type"
        yield m.start(), len(text), kind


def colorize(code: str, lang: str) -> str:
    """The code as HTML; an unknown language stays one colour."""
    pattern = pattern_for(lang)
    if pattern is None or len(code) > 60_000:
        return html.escape(code)
    out, pos = [], 0
    for start, length, kind in spans(pattern, code):
        out.append(html.escape(code[pos:start]))
        out.append('<span style="color:%s">%s</span>' % (c(COLORS[kind]), html.escape(code[start:start + length])))
        pos = start + length
    out.append(html.escape(code[pos:]))
    return "".join(out)


def diff_line(line: str, lang: str) -> str:
    """One line of a diff: the sign shows what happened, the background too, the code keeps its colours."""
    if line.startswith(("@@", "+++", "---", "diff ", "index ")):
        return '<span style="color:%s">%s</span>' % (c("#9db6d0"), html.escape(line))
    sign, rest = line[:1], line[1:]
    if sign == "+":
        return '<span style="background-color:%s"><span style="color:%s">+</span>%s</span>' % (
            c("#26372d"), c("#a6cdb0"), colorize(rest, lang))
    if sign == "-":
        return '<span style="background-color:%s"><span style="color:%s">-</span>%s</span>' % (
            c("#3a2a2e"), c("#d4a5a5"), colorize(rest, lang))
    return html.escape(sign) + colorize(rest, lang)
