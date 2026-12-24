"""API_SUMMARY.md: symbols of every source file, built by the app (no model, no tokens).

Python is parsed with ast. Brace languages are scanned for declarations that sit directly
in a file, namespace, class, struct, enum, interface or impl block (locals are skipped).
"""
import ast
import os
import re
from pathlib import Path

START, END = "<!-- auto:start -->", "<!-- auto:end -->"
BRACE_EXT = {".cs", ".c", ".h", ".cpp", ".hpp", ".cc", ".ino", ".js", ".jsx", ".ts", ".tsx", ".java",
             ".kt", ".rs", ".go", ".php", ".shader", ".hlsl", ".swift", ".dart"}
EXTS = BRACE_EXT | {".py", ".gd"}
MAX_FILE = 400_000
MAX_FILES = 500
MAX_PER_FILE = 120
MAX_TOTAL = 200_000
_CONTAINER = re.compile(r"\b(namespace|class|struct|interface|enum|record|impl|trait|extern|object|mod|union)\b")
_SKIP = re.compile(r"^(using\b|import\b|package\b|#include\b|#pragma\b|#if|#endif|#else|#region|#endregion|use\s|return\b)")
_NOT_DECL = re.compile(r"^(if|for|foreach|while|switch|else|do|try|catch|finally|lock|get|set|case)\b")


def _strip(src: str) -> str:
    """Blank out comments and string contents, keeping line numbers."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        two = src[i:i + 2]
        if two == "//":
            j = src.find("\n", i)
            i = n if j < 0 else j
        elif two == "/*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("\n" * src.count("\n", i, j))
            i = j
        elif c in "\"`" or (c == "'" and re.match(r"'(\\.[^'\n]{0,6}|[^'\\\n])'", src[i:i + 10])):
            j = i + 1
            while j < n and src[j] != c and (c == "`" or src[j] != "\n"):
                j += 2 if src[j] == "\\" else 1
            out.append(c + c + "\n" * src.count("\n", i, min(j, n)))
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _brace_symbols(src: str) -> list:
    out, stack, buf, line, start, paren = [], [], [], 1, 0, 0

    def flush(opening: bool):
        text = " ".join("".join(buf).split())
        text = re.sub(r"^(\[[^\]]*\]\s*)+", lambda m: "[SerializeField] " if "SerializeField" in m.group(0) else "", text)
        if not text or not all(stack) or _SKIP.match(text) or _NOT_DECL.match(text):
            return False
        if not re.search(r"[A-Za-z_]\w*", text):
            return False
        if not opening and "(" in text.split("=")[0] and not re.match(r"^[\w<>\[\],.?*&:\s]+\(", text):
            return False                      # a call statement, not a declaration
        if not opening and len(text.split()) < 2:
            return False
        if len(text) > 160:
            text = text[:157] + "..."
        out.append((start or line, len(stack), text))
        return True

    for raw in _strip(src).split("\n"):
        s = raw.strip()
        if s.startswith("#define") and all(stack):
            out.append((line, len(stack), s[:120]))
        if s.startswith("#"):
            line += 1
            continue
        for ch in raw:
            if ch == "(":
                paren += 1
            elif ch == ")":
                paren = max(0, paren - 1)
            if ch == "{" and not paren:
                head = " ".join("".join(buf).split())
                flush(True)
                stack.append(bool(_CONTAINER.search(head.split("(")[0])))
                buf, start = [], 0
            elif ch == "}" and not paren:
                if stack and stack[-1] and buf:
                    flush(False)              # last enum members
                if stack:
                    stack.pop()
                buf, start = [], 0
            elif ch == ";" and not paren:
                flush(False)
                buf, start = [], 0
            else:
                if not buf and ch.isspace():
                    continue
                if not buf:
                    start = line
                buf.append(ch)
        if buf:
            buf.append(" ")
        line += 1
    return out


def _py_symbols(src: str) -> list:
    out = []
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return [(1, 0, "(syntax error, not parsed)")]

    def func(node, depth):
        ret = " -> " + ast.unparse(node.returns) if node.returns else ""
        out.append((node.lineno, depth, "def %s(%s)%s" % (node.name, ast.unparse(node.args), ret)))

    def assigns(node, depth):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        ann = ": " + ast.unparse(node.annotation) if isinstance(node, ast.AnnAssign) else ""
        for t in targets:
            if isinstance(t, ast.Name):
                out.append((node.lineno, depth, t.id + ann))

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func(node, 0)
        elif isinstance(node, ast.ClassDef):
            bases = ", ".join(ast.unparse(b) for b in node.bases)
            out.append((node.lineno, 0, "class %s%s" % (node.name, "(%s)" % bases if bases else "")))
            attrs = {}
            for sub in node.body:
                if isinstance(sub, (ast.Assign, ast.AnnAssign)):
                    assigns(sub, 1)
                elif isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    func(sub, 1)
                    if sub.name == "__init__":
                        for x in ast.walk(sub):
                            if isinstance(x, ast.Attribute) and isinstance(x.ctx, ast.Store) \
                                    and isinstance(x.value, ast.Name) and x.value.id == "self":
                                attrs.setdefault(x.attr, x.lineno)
            out.extend((ln, 1, "self." + a) for a, ln in attrs.items())
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            assigns(node, 0)
    return out


def _gd_symbols(src: str) -> list:
    rx = re.compile(r"^(?:@\w+(?:\([^)]*\))?\s+)*(func|var|const|signal|class_name|extends|class|enum)\b.*")
    return [(n, 0, l.rstrip(":")[:160]) for n, l in enumerate(src.splitlines(), 1) if rx.match(l)]


def file_symbols(path: Path) -> list:
    ext = path.suffix.lower()
    if ext not in EXTS:
        return []
    try:
        if path.stat().st_size > MAX_FILE:
            return []
        src = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    if ext == ".py":
        return _py_symbols(src)
    if ext == ".gd":
        return _gd_symbols(src)
    return _brace_symbols(src)


def render_file(rel: str, symbols: list) -> str:
    lines = ["### " + rel]
    for ln, depth, text in symbols[:MAX_PER_FILE]:
        lines.append("%s- %d: `%s`" % ("  " * min(depth, 3), ln, text.replace("`", "'")))
    if len(symbols) > MAX_PER_FILE:
        lines.append("- … %d more" % (len(symbols) - MAX_PER_FILE))
    return "\n".join(lines)


class Summarizer:
    """Builds the summary of a project, re-parsing only files that changed."""

    def __init__(self, project):
        self.project = project
        self.cache = {}

    def files(self, base: Path):
        if base.is_file():
            yield base
            return
        count = 0
        for dp, dn, fn in os.walk(base):
            dn[:] = sorted(d for d in dn if not self.project.is_ignored_dir(d))
            for f in sorted(fn):
                p = Path(dp) / f
                if p.suffix.lower() in EXTS and not p.is_symlink():
                    yield p
                    count += 1
                    if count >= MAX_FILES:
                        return

    def text(self, base: Path, limit: int = MAX_TOTAL) -> str:
        parts, size = [], 0
        for p in self.files(base):
            try:
                st = p.stat()
            except OSError:
                continue
            key = (st.st_mtime_ns, st.st_size)
            hit = self.cache.get(p)
            if not hit or hit[0] != key:
                syms = file_symbols(p)
                hit = self.cache[p] = (key, render_file(self.project.rel(p), syms) if syms else "")
            if not hit[1]:
                continue
            if size + len(hit[1]) > limit:
                parts.append("… summary truncated, ask for a narrower path")
                break
            parts.append(hit[1])
            size += len(hit[1])
        return "\n\n".join(parts)

    def write_file(self) -> Path:
        """Update the generated block of API_SUMMARY.md; hand-written text around it is kept."""
        path = self.project.root / "API_SUMMARY.md"
        if path.is_symlink():
            raise OSError("API_SUMMARY.md is a symlink, not writing")
        block = "%s\n_Generated by the app after every change. Do not edit inside this block._\n\n%s\n%s" % (
            START, self.text(self.project.root), END)
        try:
            old = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            old = "# API summary\n\n"
        if START in old and END in old:
            new = old[:old.index(START)] + block + old[old.index(END) + len(END):]
        else:
            new = old.rstrip() + "\n\n" + block + "\n"
        if new != old or not path.exists():
            path.write_text(new, encoding="utf-8")
        return path
