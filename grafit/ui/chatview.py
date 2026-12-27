"""The chat as HTML. Each answer shows what the model thought, which tools and plugins it used, where,
and what it changed; every such block folds behind an arrow."""
import difflib
import html
import json
import textwrap
from pathlib import Path

from PyQt6.QtCore import QUrl

from ..extensions import web
from .highlight import diff_line, lang_of
from .notesfold import rerun_prop_link
from .textfmt import copy_link, md_to_html
from .theme import c
from ..workspace.tool_schemas import describe_call
from ..workspace import attach
from . import filelinks, notesfold, pictures
from .chatstats import speed_of, stats_rows, thousands  # noqa: F401 - other modules take them from here
from ..core.i18n import tr

EDIT_TOOLS = ("edit_file", "create_file")
AUTO_OPEN = 6              # a longer list of steps folds by itself once the answer is finished
DETAIL_LINES = 25
DIFF_LINES = 80
LIVE_LINES = 9             # height of the box with the thought being written


def live_box(text: str, cols: int) -> str:
    """The last lines of a thought, always the same number of them. Lines are cut from the start of the
    text, so new words never re-flow the old ones: the box keeps its height and the chat does not jump."""
    lines = []
    for part in reversed(text.split("\n")):            # from the end, until the box is full
        lines[:0] = textwrap.wrap(part, cols) or [""]
        if len(lines) >= LIVE_LINES:
            break
    lines = lines[-LIVE_LINES:]
    lines += [""] * (LIVE_LINES - len(lines))
    return "<br>".join(html.escape(line) or "&nbsp;" for line in lines)


def args_of(call: dict) -> dict:
    try:
        args = json.loads(call["function"]["arguments"] or "{}")
    except ValueError:
        return {}
    return args if isinstance(args, dict) else {}


def diff_of(name: str, args: dict) -> list:
    """Changed lines of an edit, built from what the model asked for (kept with the chat)."""
    if name == "create_file":
        return ["+" + line for line in str(args.get("content", "")).splitlines()]
    old, new = str(args.get("old_str", "")).splitlines(), str(args.get("new_str", "")).splitlines()
    return [line for line in list(difflib.unified_diff(old, new, lineterm="", n=2))[2:]
            if not line.startswith("@@")]


def plural(n: int, one: str, few: str, many: str) -> str:
    if n == 1:
        word = one
    elif 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        word = few
    else:
        word = many
    return "%d %s" % (n, word)


def used_line(calls: list) -> str:
    """One line saying which tools and plugins an answer used."""
    names = [call["function"]["name"] for call in calls]
    out = []
    for label, group, forms in ((tr("czytał"), ("read_file", "read_log", "api_summary"), (tr("plik"), tr("pliki"), tr("plików"))),
                                (tr("szukał"), ("search", "find_code"), (tr("raz"), tr("razy"), tr("razy"))),
                                (tr("listował"), ("list_dir",), ("folder", tr("foldery"), tr("folderów"))),
                                (tr("zmieniał"), EDIT_TOOLS, (tr("plik"), tr("pliki"), tr("plików"))),
                                (tr("sprawdził piny"), ("kicad_pins",), (tr("raz"), tr("razy"), tr("razy"))),
                                ("internet", tuple(web.NAMES), (tr("raz"), tr("razy"), tr("razy")))):
        hits = [call for call in calls if call["function"]["name"] in group]
        if hits:
            n = len({args_of(x).get("path", "") for x in hits}) if forms[0] == tr("plik") else len(hits)
            out.append("%s %s" % (label, plural(n, *forms)))
    skills = [str(args_of(x).get("name", "")) for x in calls if x["function"]["name"] == "use_skill"]
    if skills:
        out.append(tr("plugin: %s") % ", ".join(dict.fromkeys(skills)))
    if "update_tasks" in names:
        out.append(tr("lista zadań"))
    return " · ".join(out)


class ChatView:
    def __init__(self, session, opened: dict, live: bool, awaiting: str, mode: str = "auto",
                 thinking: bool = False, project=None, cols: int = 90, readonly: bool = False, progress: str = ""):
        self.progress = progress
        self.project = project
        self.cols, self.readonly = cols, readonly          # readonly: another chat is being worked on
        self.session, self.opened = session, opened
        self.live, self.awaiting = live, awaiting          # awaiting: id of the edit waiting for a decision
        self.mode, self.thinking = mode, thinking

    # ---------- pieces
    def is_open(self, key: str, default: bool) -> bool:
        return self.opened.get(key, default)

    def arrow(self, key: str, opened: bool, label: str, css: str = "head") -> str:
        return '<a class="%s" href="open:%s:%d">%s&nbsp; %s</a>' % (css, key, not opened,
                                                                    "▾" if opened else "▸", label)

    def named_arrow(self, key: str, opened: bool, label: str, path: str, css: str) -> str:
        """An arrow that folds, with the file name in its label opening the file."""
        rel = filelinks.find(self.project, path) if self.project and path else ""
        if not rel or path not in label:
            return self.arrow(key, opened, html.escape(label), css)
        before, _, after = label.partition(path)
        return (self.arrow(key, opened, html.escape(before), css) + filelinks.link(rel, html.escape(path))
                + html.escape(after))

    @staticmethod
    def card(inner: str, color: str = "#222222") -> str:
        return ('<table width="100%%" cellspacing="0" cellpadding="8" style="margin-top:4px; margin-bottom:4px">'
                '<tr><td bgcolor="%s">%s</td></tr></table>' % (c(color), inner))

    def status(self, call: dict) -> str:
        res = self.session.tool_result_for(call["id"])
        if res:
            return res.get("ui", "")
        return tr("czeka na decyzję") if self.awaiting == call["id"] else "…"

    def mark(self, status: str) -> str:
        bad = status.startswith((tr("błąd"), tr("ZABLOKOWANE"), tr("odrzucono"), tr("odmow"), tr("odmów"), tr("pętla"), tr("domena"), tr("wyszukiwarka odmawia")))
        color = "#d4a5a5" if bad else "#e3c58a" if status in ("…", tr("czeka na decyzję")) else "#8fb89a"
        return '<span style="color:%s">%s</span>' % (c(color), html.escape(status))

    def thought(self, i: int, text: str, live: bool) -> str:
        key = "t%d" % i
        opened = self.is_open(key, live or self.thinking)
        label = tr("✻ Myśli teraz…") if live else tr("✻ Myślenie (%d znaków)") % len(text)
        out = '<div class="row">%s</div>' % self.arrow(key, opened, label)
        if opened:
            if live:
                out += '<div class="think">%s</div>' % live_box(text, self.cols)
            else:
                tail = text[-6000:]
                out += '<div class="think">%s%s</div>' % ("…" if len(tail) < len(text) else "",
                                                          html.escape(tail).replace("\n", "<br>"))
        return out

    def step(self, call: dict) -> str:
        name, args = call["function"]["name"], args_of(call)
        key = "s" + call["id"]
        opened = self.is_open(key, False)
        if name == "use_skill":
            what = tr("◆ plugin (skill) %s") % args.get("name", "")
        elif name in web.NAMES:
            what = "⊕ internet: %s" % (args.get("query") or args.get("url") or name)
        elif name in EDIT_TOOLS:
            what = "✎ " + describe_call(name, args)
        elif name == "search":
            what = "⌕ " + describe_call(name, args)
        else:
            what = "▪ " + describe_call(name, args)
        out = '<div class="row">%s <span class="dim">·</span> %s</div>' % (
            self.named_arrow(key, opened, what, str(args.get("path", "")), "step"), self.mark(self.status(call)))
        if opened:
            res = self.session.tool_result_for(call["id"])
            lines = res.get("content", "").splitlines() if res else []
            more = tr("\n… (jeszcze %s)") % plural(len(lines) - DETAIL_LINES, tr("wiersz"), tr("wiersze"), tr("wierszy")) \
                if len(lines) > DETAIL_LINES else ""
            out += '<pre class="code">%s</pre>' % html.escape(
                "\n".join(lines[:DETAIL_LINES])[:4000] + more if res else tr("Jeszcze bez wyniku."))
        return out

    def work(self, i: int, items: list, current: bool = False) -> str:
        """Thinking and tool steps between two pieces of text."""
        calls = [x for kind, x in items if kind == "call"]
        if not calls:
            return self.card("".join(self.thought(*x) for _, x in items))
        key = "g%d" % i
        running = self.live and any(not self.session.tool_result_for(x["id"]) for x in calls) \
            or any(kind == "think" and x[2] for kind, x in items)
        default = {"open": True, "closed": False}.get(self.mode, running or current or len(calls) <= AUTO_OPEN)
        opened = self.is_open(key, default)
        inner = '<div>%s <span class="dim">· %s</span></div>' % (
            self.arrow(key, opened, tr("⚙ Praca: %s") % plural(len(calls), tr("krok"), tr("kroki"), tr("kroków")), "title"),
            html.escape(used_line(calls)))
        if opened:
            inner += "".join(self.step(x) if kind == "call" else self.thought(*x) for kind, x in items)
        return self.card(inner)

    def stats(self, i: int, runs: list) -> str:
        """A small button with the speed under an answer; the numbers open on a card over the chat."""
        speed = speed_of(runs)
        label = "%.1f tok/s" % speed if speed else tr("statystyki")
        return ('<table cellspacing="0" cellpadding="6" style="margin-top:6px"><tr><td bgcolor="%s">'
                '<a class="step" href="stats:%d">&nbsp;%s&nbsp;</a></td></tr></table>' % (c("#262626"), i, label))

    def changes(self, i: int, calls: list, current: bool = False) -> str:
        key = "f%d" % i
        opened = self.is_open(key, current or len(calls) <= AUTO_OPEN or any(x["id"] == self.awaiting for x in calls))
        rows, plus, minus = [], 0, 0
        for call in calls:
            name, args = call["function"]["name"], args_of(call)
            diff = diff_of(name, args)
            add = sum(line.startswith("+") for line in diff)
            cut = sum(line.startswith("-") for line in diff)
            status = self.status(call)
            if status in (tr("zapisano"), tr("zatwierdzono"), tr("czeka na decyzję")):
                plus, minus = plus + add, minus + cut
            rkey = "d" + call["id"]
            shown = self.is_open(rkey, self.awaiting == call["id"])
            row = (tr('<div class="row">%s &nbsp;<span style="color:%s">+%d</span> <span style="color:%s">−%d</span>'
                   ' <span class="dim">·</span> %s <span class="dim">·</span> <a href="edit:%s">w panelu</a></div>') % (
                       self.named_arrow(rkey, shown, str(args.get("path", "?")), str(args.get("path", "")), "step"),
                       c("#8fb89a"), add, c("#d4a5a5"), cut, self.mark(status), call["id"]))
            if shown:
                lang = lang_of(str(args.get("path", "")))
                out = [diff_line(line, lang) or " " for line in diff[:DIFF_LINES]]
                if len(diff) > DIFF_LINES:
                    out.append(tr("… reszta w panelu"))
                row += '<pre class="code">%s</pre>' % "\n".join(out)
            rows.append(row)
        files = len({args_of(x).get("path", "") for x in calls})
        head = self.arrow(key, opened, tr("✎ Zmiany: %s") % plural(files, tr("plik"), tr("pliki"), tr("plików")), "title")
        inner = '<div>%s &nbsp;<span style="color:%s">+%d</span> <span style="color:%s">−%d</span></div>' % (
            head, c("#8fb89a"), plus, c("#d4a5a5"), minus)
        return self.card(inner + ("".join(rows) if opened else ""), "#252a30")

    # ---------- whole chat
    def turn(self, start: int, msgs: list) -> str:
        """All assistant steps that answer one request."""
        # after an automatic check the model goes on with the same answer, so no second heading
        out = [] if start and self.session.messages[start - 1].get("auto") else ['<div class="who">Grafit</div>']
        work, work_at, edits = [], start, []

        current = self.live and bool(msgs) and msgs[-1][0] == len(self.session.messages) - 1

        into, notes_at, notes, answer_at = out, None, notesfold.steps(msgs), None
        side, noted = "", []

        def flush():
            if work:
                into.append(self.work(work_at, work, current))
                work.clear()
        total = len(self.session.messages)
        redo = max((i for i, m in msgs if m.get("retry") and not notesfold.is_notes(m)), default=-1)  # older is out of date
        said = [i for i, m in msgs if m["role"] == "assistant" and m.get("content") and i not in notes]
        redo = min(redo, said[-1] if said else -1)          # the last words stay, when nothing came after them
        for i, m in msgs:
            if m["role"] != "assistant":                 # a failed check and its notes, inside the same answer
                flush()
                if notesfold.is_notes(m):
                    into, notes_at, side = noted, i, m["auto"]
                    continue
                if m.get("retry"):
                    into = out
                into.append(self.aside(i, m))
                continue
            live = self.live and i == total - 1
            if m.get("reasoning"):
                if not work:
                    work_at = i
                work.append(("think", (i, m["reasoning"], live and not m.get("content"))))
            if m.get("content"):
                flush()
                text = md_to_html(m["content"])
                said = '<div class="a">%s%s</div>' % (text if live else filelinks.linkify(self.project, text),
                                                       " ▍" if live else "")
                if i < redo and i not in notes:
                    shown = self.is_open("o%d" % i, False)
                    label = self.arrow("o%d" % i, shown, tr("Opis sprzed sprawdzenia"))
                    said = '<div class="row">%s</div>%s' % (label, said if shown else "")
                if i not in notes and i >= redo:
                    answer_at = len(into)
                into.append(said)
            for call in m.get("tool_calls") or []:
                if not work:
                    work_at = i
                work.append(("call", call))
                if call["function"]["name"] in EDIT_TOOLS:
                    edits.append(call)
            if m.get("partial") and not self.live:
                into.append(tr('<div class="note">[odpowiedź przerwana]</div>'))
        flush()
        if notes_at is not None:                        # folded, above the answer: the answer stays last
            shown = self.is_open("u%d" % notes_at, False)
            block = '<div class="row">%s</div>' % self.arrow("u%d" % notes_at, shown, html.escape(side))
            at = len(out) if answer_at is None else answer_at
            out.insert(at, block + ("".join(noted) if shown else ""))
        if edits:
            out.append(self.changes(start, edits, current))
        if not current:
            runs = [r for _i, m in msgs for r in m.get("runs") or []]
            if runs:
                out.append(self.stats(start, runs))
            spoke = [(i, m["content"]) for i, m in msgs if m.get("content")
                     and (m["role"] == "note" or m["role"] == "assistant" and i >= redo)]
            text = "\n\n".join([t for i, t in spoke if i not in notes] or [t for _i, t in spoke])
            if text and not current:          # while it grows, each version would be kept in memory
                out.append(copy_link(text, tr("⧉ kopiuj odpowiedź")))
        return "".join(out)

    def aside(self, i: int, m: dict) -> str:
        """A note of the program, or what it sent to the model by itself."""
        if m["role"] == "note":
            img = ('<br><img src="%s" width="480">' % QUrl.fromLocalFile(m["image"]).toString()
                   if m.get("image") and Path(m["image"]).is_file() else "")
            copy = copy_link(m["content"]) if len(m["content"]) > 200 else ""          # a report
            return '<div class="a">%s%s</div>%s%s' % (md_to_html(m["content"]), img, rerun_prop_link(m["content"]), copy)
        key = "u%d" % i
        shown = self.is_open(key, False)
        out = '<div class="row">%s</div>' % self.arrow(key, shown, html.escape(m["auto"]))
        return out + ('<div class="think">%s</div>' % md_to_html(m["content"]) if shown else "")

    def activity(self) -> str:
        """What is happening right now."""
        last = self.session.messages[-1]
        if self.awaiting:
            text = tr("Czeka na Twoją decyzję: zmiana w prawym panelu")
        elif not self.live:
            return ""
        elif last.get("content"):
            text = tr("Pisze odpowiedź…")
        elif last.get("reasoning"):
            text = tr("Myśli…")
        else:
            text = html.escape(self.progress) or tr("Przetwarzam prompt…")
        return '<div class="now">● %s</div>' % text

    def pictures(self, i: int, m: dict) -> str:
        """Small previews above the text; a click opens the picture."""
        if not self.project:
            return ""
        out = []
        for n, path in enumerate(attach.pictures_of(m, self.project)):
            small = pictures.thumb(path)
            if small:
                out.append('<a href="img:%d:%d"><img src="%s"></a>' % (i, n, QUrl.fromLocalFile(small).toString()))
        return "<p>%s</p>" % "&nbsp; ".join(out) if out else ""

    @staticmethod
    def carries_on(msgs: list, i: int) -> bool:
        """Is this a failed check after which the model goes on, or a note on the way to one."""
        for m in msgs[i:]:
            if m["role"] != "note":
                return bool(m.get("retry"))
        return False

    def html(self) -> str:
        return "".join(self.parts())

    def parts(self) -> tuple:
        """(finished turns, the last turn): while the model writes only the second one changes."""
        msgs = self.session.messages
        parts, turn = [], []
        summary = self.session.data.get("summary")

        def close():
            if turn:
                parts.append(self.turn(turn[0][0], turn))
                turn.clear()
        for i, m in enumerate(msgs):
            if summary and i == summary["upto"]:
                close()
                shown = self.is_open("summary", False)
                parts.append(tr('<div class="row">── starsza część streszczona dla modelu · <a href="open:summary:%d">%s</a>'
                             ' · <a href="uncompact">cofnij</a> ──</div>') % (not shown, tr("ukryj") if shown else tr("pokaż")))
                if shown:
                    parts.append('<div class="think">%s</div>' % md_to_html(summary["text"]))
            role = m["role"]
            if role == "assistant":
                turn.append((i, m))
                continue
            if role == "tool":
                continue
            if turn and self.carries_on(msgs, i):        # one answer, with one ending and one set of numbers
                turn.append((i, m))
                continue
            close()
            if role == "note" or m.get("auto"):
                parts.append(self.aside(i, m))
            else:
                edit = "" if self.live or self.readonly else (tr('<div align="right"><a class="step" href="msg:%d">✎ edytuj</a></div>') % i)
                chips = "".join('<br><span class="note">%s %s</span>' %
                                ("◆" if f.startswith(tr("komenda ")) else "+", html.escape(f))
                                for f in m.get("files", []))
                parts.append('<table width="100%%" cellspacing="0" cellpadding="10" style="margin-top:10px">'
                             '<tr><td width="24%%"></td><td bgcolor="%s">%s%s%s</td></tr></table>' %
                             (c("#2a2a2a"), self.pictures(i, m),
                              filelinks.linkify(self.project, md_to_html(m.get("display") or m["content"])), chips) + edit)
        done = len(parts)
        close()
        if not (self.live or self.readonly or self.awaiting) and msgs and msgs[-1]["role"] in ("assistant", "tool"):
            parts.append(tr('<div class="row"><a class="step" href="regen:">↻ odpowiedz jeszcze raz</a></div>'))
        parts.append(self.activity())
        return "".join(parts[:done]), "".join(parts[done:])
