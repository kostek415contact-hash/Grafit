"""File tools exposed to the model. Edits are proposals applied only after approval."""
import difflib
import fnmatch
import os
import re
import shutil
import tempfile
import time
from pathlib import Path

from . import unitycheck
from . import pdftext
from . import tasks
from .apisummary import Summarizer
from .codeindex import CodeIndex
from .project import Project, ToolError, glob_to_regex
from ..core.i18n import tr
from . import tool_schemas, tool_types


MEMORY_FILES = ("CLAUDE.md", "AGENTS.md")     # the files docs.context() puts into the prompt
MEMORY_HEAD = "## Ustalenia"


class ToolBox:
    def __init__(self, project: Project):
        self.project = project
        self.session_id = "session"
        self.summary = Summarizer(project)
        self.index = CodeIndex()

    def schemas(self) -> list:
        out = list(tool_schemas.SCHEMAS)
        if not self.project.rules.get("log_path"):
            out = [s for s in out if s["function"]["name"] != "read_log"]
        return out

    def execute(self, name: str, args: dict):
        fn = getattr(self, "_t_" + name, None)
        if fn is None or name.startswith("_"):
            raise ToolError("Unknown tool '%s'." % name)
        return fn(args)

    # ---- helpers
    def _walk(self, base: Path):
        if base.is_file():
            yield base
            return
        for dp, dn, fn in os.walk(base):
            dn[:] = sorted(d for d in dn if not self.project.hidden(dp, d))
            for f in sorted(fn):
                yield Path(dp) / f

    @staticmethod
    def _glob_ok(rel: str, glob: str) -> bool:
        if "/" in glob:
            return bool(glob_to_regex(glob).match(rel))
        return fnmatch.fnmatch(rel.rsplit("/", 1)[-1], glob)

    @staticmethod
    def _read_text(p: Path, limit: int = 2_000_000) -> str:
        if p.stat().st_size > limit:
            raise ToolError("File too large (over %d MB)." % (limit // 1_000_000))
        data = p.read_bytes()
        if b"\0" in data[:8192]:
            raise ToolError("Binary file.")
        return data.decode("utf-8", "replace")

    # ---- read-only tools
    def _t_list_dir(self, a):
        base = self.project.resolve(a.get("path") or ".")
        if not base.is_dir():
            raise ToolError("Not a directory: %s" % a.get("path"))
        depth = min(max(tool_types._int(a, "depth", 1), 1), 3)
        lines, cap = [], 150

        def rec(d: Path, level: int, prefix: str):
            try:
                entries = sorted(d.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower()))
            except OSError:
                return
            for e in entries:
                if len(lines) >= cap:
                    return
                if e.is_dir():
                    if self.project.hidden(d, e.name):
                        continue
                    lines.append("%s%s/" % (prefix, e.name))
                    if level < depth:
                        rec(e, level + 1, prefix + "  ")
                else:
                    try:
                        size = e.stat().st_size
                    except OSError:
                        size = 0
                    lines.append("%s%s (%d B)" % (prefix, e.name, size))
        rec(base, 1, "")
        more = "\n[list truncated]" if len(lines) >= cap else ""
        rel = self.project.rel(base)
        return tool_types.ToolResult("%s:\n%s%s" % (rel, "\n".join(lines) or "(empty)", more), tr("%d pozycji") % len(lines))

    def _t_find_code(self, a):
        query = tool_types._str(a, "query")

        def readable():
            for f in self._walk(self.project.root):
                try:
                    real = self.project.resolve(str(f))
                except ToolError:
                    continue
                yield self.project.rel(real), real
        self.index.update(readable())
        found = self.index.search(query)
        text = "\n".join("%s:%d-%d  %s" % row for row in found) or "Nothing found. Try other words or use search."
        return tool_types.ToolResult(text, tr("miejsc: %d") % len(found))

    def _t_api_summary(self, a):
        base = self.project.resolve(a.get("path") or ".")
        if not base.exists():
            raise ToolError("No such file or folder: %s" % a.get("path"))
        text = self.summary.text(base, tool_types.MAX_OUT)
        if not text:
            return tool_types.ToolResult("No symbols found (unsupported file type or empty).", tr("brak symboli"))
        return tool_types.ToolResult(text, tr("%d plików") % text.count("### "))

    def roadmap_edit(self, change) -> tool_types.PendingEdit:
        p = self.project.resolve("ROADMAP.md")
        if not p.is_file():
            raise ToolError("There is no ROADMAP.md in this project.")
        raw = p.read_bytes()
        text = raw.decode("utf-8")
        new = change(text)
        if new == text:
            raise ToolError("Nothing to change in the task list (check the exact task titles).")
        return tool_types.PendingEdit("ROADMAP.md", p, "edit", raw, new.encode("utf-8"), self._diff("ROADMAP.md", text, new),
                           auto=True)

    def _t_update_tasks(self, a):
        add, done = a.get("add") or [], a.get("done") or []
        if not isinstance(add, list) or not isinstance(done, list):
            raise ToolError("'add' and 'done' must be lists of strings.")
        return self.roadmap_edit(lambda t: tasks.update(t, add[:20], done[:20]))

    def _t_read_file(self, a):
        rel = tool_types._str(a, "path")
        p = self.project.resolve(rel)
        if not p.is_file():
            raise ToolError("Not a file: %s" % rel)
        text = pdftext.extract(p) if p.suffix.lower() == ".pdf" else self._read_text(p)
        lines = text.splitlines()
        total = len(lines)
        start = max(1, tool_types._int(a, "start_line", 1))
        end = min(total, tool_types._int(a, "end_line", start + tool_types.DEFAULT_LINES - 1))
        if start > max(total, 1):
            raise ToolError("start_line is beyond the end of the file (%d lines)." % total)
        body = "\n".join("%d\t%s" % (i, lines[i - 1]) for i in range(start, end + 1))
        note = ""
        if len(body) > tool_types.MAX_OUT:
            body = body[:tool_types.MAX_OUT]
            shown = body.count("\n") + 1
            end = start + shown - 1
            note = "\n[truncated, read on with start_line=%d]" % (end + 1)
        elif end < total:
            note = "\n[file continues, %d more lines]" % (total - end)
        head = "%s lines %d-%d of %d" % (self.project.rel(p), start, end, total)
        return tool_types.ToolResult(head + "\n" + body + note, tr("wiersze %d–%d z %d") % (start, end, total))

    def _t_search(self, a):
        pat = tool_types._str(a, "pattern")
        try:
            rx = re.compile(pat, re.I if a.get("ignore_case") else 0)
        except re.error as e:
            raise ToolError("Invalid regular expression: %s" % e)
        base = self.project.resolve(a.get("path") or ".")
        glob = a.get("glob") or ""
        cap = 40
        res = []
        for fp in self._walk(base):
            rel = self.project.rel(fp)
            if glob and not self._glob_ok(rel, glob):
                continue
            if rel == "API_SUMMARY.md" and base == self.project.root:
                continue                      # generated copy of the symbols, would double every hit
            try:
                if fp.stat().st_size > 1_000_000:
                    continue
                data = fp.read_bytes()
            except OSError:
                continue
            if b"\0" in data[:8192]:
                continue
            for n, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
                if rx.search(line):
                    res.append("%s:%d: %s" % (rel, n, line.strip()[:200]))
                    if len(res) >= cap:
                        break
            if len(res) >= cap:
                break
        if not res:
            return tool_types.ToolResult("No matches.", tr("brak trafień"))
        more = "\n[limit of %d results reached, narrow the search]" % cap if len(res) >= cap else ""
        return tool_types.ToolResult("\n".join(res) + more, tr("%d trafień") % len(res))

    def _t_read_log(self, a):
        log = self.project.rules.get("log_path") or ""
        if log:
            log = str(unitycheck.log_path(log, self.project.root)) if Path(log).name.startswith("Editor") else log
        if not log or not Path(log).is_file():
            raise ToolError("No log file is configured for this project.")
        n = min(max(tool_types._int(a, "lines", 80), 1), 400)
        pat = a.get("pattern") or ""
        try:
            rx = re.compile(pat, re.I) if pat else None
        except re.error as e:
            raise ToolError("Invalid regular expression: %s" % e)
        with open(log, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - 2_000_000))
            text = f.read().decode("utf-8", "replace")
        lines = text.splitlines()
        if rx:
            lines = [l for l in lines if rx.search(l)]
        lines = [l[:300] for l in lines[-n:]]
        out = "\n".join(lines) or "(no matching lines)"
        if len(out) > tool_types.MAX_OUT:
            out = out[-tool_types.MAX_OUT:]
        return tool_types.ToolResult(out, tr("%d wierszy logu") % len(lines))

    def _t_remember(self, a):
        fact = " ".join(tool_types._str(a, "fact").split())[:300]
        if not fact:
            raise ToolError("The fact is empty.")
        rel = next((n for n in MEMORY_FILES if (self.project.root / n).is_file()), MEMORY_FILES[0])
        p = self.project.resolve(rel)
        self.project.check_write(rel)
        raw = p.read_bytes() if p.is_file() else None
        text = raw.decode("utf-8") if raw is not None else ""
        if "- %s\n" % fact in text + "\n":
            return tool_types.ToolResult("Already noted.", tr("już zapisane"))
        head = MEMORY_HEAD
        if head in text:
            before, after = text.split(head, 1)
            new = "%s%s\n- %s\n%s" % (before, head, fact, after.lstrip("\n"))
        else:
            new = "%s\n\n%s\n- %s\n" % (text.rstrip(), head, fact) if text.strip() else "%s\n- %s\n" % (head, fact)
        return tool_types.PendingEdit(rel, p, "create" if raw is None else "edit", raw, new.encode("utf-8"),
                                      self._diff(rel, text, new), ask=True)

    # ---- proposals
    def _diff(self, rel, old: str, new: str) -> str:
        return "\n".join(difflib.unified_diff(old.splitlines(), new.splitlines(),
                                               "a/" + rel, "b/" + rel, lineterm="", n=3))

    def _t_edit_file(self, a):
        rel_in = tool_types._str(a, "path")
        old, new = tool_types._str(a, "old_str"), tool_types._str(a, "new_str", required=False)
        if not old:
            raise ToolError("old_str must not be empty (use create_file for new files).")
        p = self.project.resolve(rel_in)
        rel = self.project.rel(p)
        self.project.check_write(rel)
        if not p.is_file():
            raise ToolError("File does not exist: %s" % rel_in)
        raw = p.read_bytes()
        if b"\0" in raw[:8192]:
            raise ToolError("Binary file.")
        text_raw = raw.decode("utf-8")
        crlf = "\r\n" in text_raw
        text = text_raw.replace("\r\n", "\n")
        old, new = old.replace("\r\n", "\n"), new.replace("\r\n", "\n")
        if old == new:
            raise ToolError("old_str and new_str are identical.")
        count = text.count(old)
        if count == 0:
            first = old.strip().splitlines()[0].strip() if old.strip() else ""
            hint = ""
            if first:
                for i, line in enumerate(text.splitlines(), 1):
                    if first in line:
                        hint = " The first line of old_str appears at line %d; re-read that part and copy the text exactly." % i
                        break
            raise ToolError("old_str was not found in %s.%s" % (rel, hint or " Re-read the file and copy the text exactly, including whitespace."))
        if count > 1 and not a.get("replace_all"):
            raise ToolError("old_str occurs %d times in %s. Add surrounding lines to make it unique, or set replace_all." % (count, rel))
        out = text.replace(old, new)
        new_raw = (out.replace("\n", "\r\n") if crlf else out).encode("utf-8")
        return tool_types.PendingEdit(rel, p, "edit", raw, new_raw, self._diff(rel, text, out))

    def _t_create_file(self, a):
        rel_in = tool_types._str(a, "path")
        content = tool_types._str(a, "content", required=False)
        p = self.project.resolve(rel_in)
        rel = self.project.rel(p)
        self.project.check_write(rel)
        if p.exists():
            raise ToolError("%s already exists; use edit_file." % rel)
        return tool_types.PendingEdit(rel, p, "create", None, content.encode("utf-8"), self._diff(rel, "", content))

    # ---- applying
    def apply_edit(self, e: tool_types.PendingEdit) -> None:
        self.project.check_write(self.project.rel(self.project.resolve(e.rel)))
        p = e.abs
        cur = p.read_bytes() if p.exists() else None
        if (cur is None) != (e.old_raw is None) or (cur is not None and tool_types._sha(cur) != tool_types._sha(e.old_raw)):
            raise ToolError("The file changed since the edit was proposed. Re-read it and try again.")
        if cur is not None:
            d = self.project.ensure_kod() / "backups" / self.session_id
            d.mkdir(parents=True, exist_ok=True)
            e.backup = d / ("%d-%s" % (int(time.time() * 1000), e.rel.replace("/", "__")))
            e.backup.write_bytes(cur)
        self._atomic_write(p, e.new_raw, p if cur is not None else None)
        e.new_sha = tool_types._sha(e.new_raw)
        e.status = "applied"

    def undo_edit(self, e: tool_types.PendingEdit) -> None:
        if e.status != "applied":
            raise ToolError("This edit is not applied.")
        cur = e.abs.read_bytes() if e.abs.exists() else None
        if cur is None or tool_types._sha(cur) != e.new_sha:
            raise ToolError(tr("Plik zmienił się od czasu zatwierdzenia, nie można bezpiecznie cofnąć."))
        if e.backup is not None:
            self._atomic_write(e.abs, e.backup.read_bytes(), e.abs)
        else:
            e.abs.unlink()
        e.status = "undone"

    @staticmethod
    def _atomic_write(path: Path, data: bytes, mode_from) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".kod-", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            if mode_from is not None and Path(mode_from).exists():
                shutil.copymode(str(mode_from), tmp)
            os.replace(tmp, path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
