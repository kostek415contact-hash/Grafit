"""Chat sessions stored as one JSON file each. The assistant message that is
still being generated is flagged "partial" and flushed to disk as it grows, so
an interrupted answer can always be continued."""
import json
import time
import uuid
from datetime import datetime
from pathlib import Path

from ..core.config import atomic_write_json
from ..core.paths import sessions_dir
from ..core.i18n import tr


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Session:
    def __init__(self, data: dict):
        self.notes = None                  # see project_notes()
        self.data = data

    @classmethod
    def new(cls, project: str = "") -> "Session":
        return cls({"id": time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6],
                    "title": tr("Nowa sesja"), "project": project, "created": _now(),
                    "updated": _now(), "messages": []})

    @property
    def id(self) -> str:
        return self.data["id"]

    @property
    def title(self) -> str:
        return self.data.get("title", "")

    @property
    def messages(self) -> list:
        return self.data["messages"]

    @property
    def has_partial(self) -> bool:
        return bool(self.messages) and bool(self.messages[-1].get("partial"))

    def add_user(self, text: str, full: str | None = None, files: list | None = None,
                 images: list | None = None) -> None:
        if not self.data.get("named") and not any(m["role"] == "user" for m in self.messages):
            line = text.strip().splitlines()[0] if text.strip() else tr("Nowa sesja")
            self.data["title"] = line[:48]
        m = {"role": "user", "content": full if full is not None else text}
        if files:
            m["display"], m["files"] = text, files
        if images:
            m["images"] = list(images)
        self.messages.append(m)

    def rename(self, title: str) -> None:
        self.data["title"], self.data["named"] = title.strip()[:80], True

    def truncate(self, index: int) -> None:
        """Forget this message and everything after it."""
        del self.messages[index:]
        summary = self.data.get("summary")
        if summary and summary.get("upto", 0) >= index:
            self.data.pop("summary")

    def start_assistant(self) -> None:
        self.messages.append({"role": "assistant", "content": "", "partial": True})

    def append_assistant(self, kind: str, text: str) -> None:
        m = self.messages[-1]
        key = "reasoning" if kind == "reasoning" else "content"
        m[key] = m.get(key, "") + text

    def finish(self) -> None:
        if self.messages and self.messages[-1].get("partial"):
            self.messages[-1].pop("partial", None)

    def drop_empty_partial(self) -> None:
        m = self.messages[-1] if self.messages else None
        if m and m.get("partial") and not m.get("content") and not m.get("reasoning"):
            self.messages.pop()

    def partial_answer(self) -> dict:
        m = self.messages[-1] if self.has_partial else {}
        return {"content": m.get("content", ""), "reasoning": m.get("reasoning", "")}

    def set_tool_calls(self, calls: list) -> None:
        """Store the calls with ids that are unique in the whole session (models often reuse ids)."""
        idx = len(self.messages)
        fixed = []
        for k, c in enumerate(calls):
            c = dict(c)
            c["id"] = "call_%d_%d" % (idx, k)
            fixed.append(c)
        self.messages[-1]["tool_calls"] = fixed
        self.finish()

    def add_tool_result(self, call_id: str, name: str, content: str, ui: str) -> None:
        self.messages.append({"role": "tool", "tool_call_id": call_id, "name": name,
                              "content": content, "ui": ui})

    def tool_result_for(self, call_id: str):
        for m in self.messages:
            if m["role"] == "tool" and m.get("tool_call_id") == call_id:
                return m
        return None

    def repair(self) -> None:
        """After a crash the last tool calls may have no results; add stubs so the history stays valid."""
        for i in range(len(self.messages) - 1, -1, -1):
            m = self.messages[i]
            if m["role"] == "assistant" and m.get("tool_calls"):
                have = {x.get("tool_call_id") for x in self.messages[i + 1:] if x["role"] == "tool"}
                for c in m["tool_calls"]:
                    if c["id"] not in have:
                        self.add_tool_result(c["id"], c["function"]["name"],
                                             "Error: interrupted, the app was closed before this finished.",
                                             tr("przerwano"))
                return
            if m["role"] == "user":
                return

    # --- compaction: older messages stay on disk and on screen, the model gets a summary
    def compact_point(self):
        """Index of the last message the user typed; everything before it can be summarized."""
        done = (self.data.get("summary") or {}).get("upto", 0)
        for i in range(len(self.messages) - 1, 0, -1):
            m = self.messages[i]
            if m["role"] == "user" and not m.get("auto"):
                return i if i > done else None
        return None

    def transcript(self, upto: int, max_chars: int) -> str:
        summary = self.data.get("summary") or {}
        lines = []
        if summary:
            lines.append("Earlier summary: " + summary["text"])
        for m in self.messages[summary.get("upto", 0):upto]:
            if m["role"] == "note":
                continue
            text = (m.get("display") or m.get("content") or "")[:1500]
            calls = ", ".join("%s %s" % (c["function"]["name"], c["function"]["arguments"][:120])
                              for c in m.get("tool_calls") or [])
            if calls:
                text += " [called: %s]" % calls
            lines.append("%s: %s" % (m["role"], text))
        return "\n".join(lines)[-max_chars:]

    def set_summary(self, text: str, upto: int) -> None:
        self.data["summary"] = {"text": text, "upto": upto}

    def drop_summary(self) -> None:
        self.data.pop("summary", None)

    def project_notes(self, root, current: str) -> str:
        """ROADMAP.md and the other notes as they were when this chat started to use them. They sit at
        the start of the prompt: a changed line there makes the server read the whole chat again.
        Taken anew for another project, after compaction and when the chat is opened again."""
        key = (str(root), (self.data.get("summary") or {}).get("upto", 0))
        if self.notes is None or self.notes[0] != key:
            self.notes = (key, current)
        return self.notes[1]

    def api_messages(self, max_chars: int = 0, keep_thinking: bool = False, upto: int | None = None) -> list:
        """Messages for the API, without the unfinished assistant message."""
        msgs = self.messages[:-1] if self.has_partial else self.messages
        msgs = msgs[:upto]
        summary = self.data.get("summary")
        if summary and 0 < summary["upto"] < len(msgs):
            msgs = msgs[summary["upto"]:]
        else:
            summary = None
        out = []
        last_user = max((i for i, m in enumerate(msgs) if m["role"] == "user"), default=-1)
        turn = 0                 # where the request being worked on starts in what is sent
        for i, m in enumerate(msgs):
            if m["role"] == "user" and not m.get("auto"):
                turn = len(out)
            if m["role"] == "note":          # shown to the user only (e.g. a prop preview)
                continue
            d = {"role": m["role"], "content": m.get("content", "")}
            if m.get("tool_calls"):
                d["tool_calls"] = [_safe_call(c) for c in m["tool_calls"]]
            # without keep_thinking only the current turn's tool loop; the start of the prompt then changes
            # with every new message and the server reads the last task again
            if (keep_thinking or i > last_user) and m.get("reasoning"):
                d["reasoning_content"] = m["reasoning"]
            if m["role"] == "tool":
                d["tool_call_id"] = m["tool_call_id"]
            out.append(d)
        if summary:          # merged into the first kept message: some templates forbid two user turns
            out[0] = dict(out[0], content="Summary of the earlier conversation:\n%s\n\n%s"
                          % (summary["text"], out[0]["content"]))
        if max_chars:
            trim_tool_results(out, max_chars, turn)
        return out


def _safe_call(call: dict) -> dict:
    """llama-server answers HTTP 500 to a history with broken arguments, which would block the chat
    for good. The tool result already tells the model what was wrong, so send an empty object."""
    fn = call.get("function") or {}
    try:
        if isinstance(json.loads(fn.get("arguments") or ""), dict):
            return call
    except ValueError:
        pass
    return dict(call, function=dict(fn, arguments="{}"))


TRIMMED = "[older result removed to save context; call the tool again if you need it]"


def trim_tool_results(messages: list, max_chars: int, turn: int = 0, keep_last: int = 2) -> int:
    """Blank old parts of the history until it fits. The stored session is not changed.

    First what belongs to earlier requests (results, then the arguments of their calls). In the request
    being worked on (from index `turn`) the newest results stay: a model that loses what it has just
    read only reads it again, for ever.
    The amount to remove grows in big steps, not with every message: the server keeps what it has
    already read only while the start of the history stays the same."""
    size = sum(len(m.get("content") or "") + len(m.get("reasoning_content") or "")
               + len(str(m.get("tool_calls", ""))) for m in messages)
    if size <= max_chars:
        return 0
    step = max(1, max_chars // 4)
    target = size - -(-(size - max_chars) // step) * step       # the excess, rounded up to whole steps
    results = [i for i, m in enumerate(messages) if m["role"] == "tool"]
    kept, chars = set(results[-keep_last:]), 0
    for i in reversed(results):
        chars += len(messages[i]["content"])
        if i < turn or chars > max_chars * 0.4:
            break
        kept.add(i)
    removed = 0
    old_results = [i for i in results if i < turn and i not in kept]
    old_calls = [i for i, m in enumerate(messages[:turn]) if m.get("tool_calls")]
    now_results = [i for i in results if i >= turn and i not in kept]
    old_thoughts = [i for i, m in enumerate(messages[:turn]) if m.get("reasoning_content")]
    for i in old_thoughts:                      # the cheapest thing to lose goes first
        if size <= target:
            break
        size -= len(messages[i]["reasoning_content"])
        messages[i] = {k: v for k, v in messages[i].items() if k != "reasoning_content"}
        removed += 1
    for i in old_results + old_calls + now_results:
        if size <= target:
            break
        m = messages[i]
        if m["role"] == "tool":
            if len(m["content"]) <= len(TRIMMED):
                continue
            size -= len(m["content"]) - len(TRIMMED)
            messages[i] = dict(m, content=TRIMMED)
        else:
            short = [dict(c, function=dict(c.get("function") or {}, arguments="{}")) for c in m["tool_calls"]]
            size -= len(str(m["tool_calls"])) - len(str(short))
            messages[i] = dict(m, tool_calls=short)
        removed += 1
    return removed


class SessionStore:
    def __init__(self, directory: Path | None = None):
        self.dir = Path(directory) if directory else sessions_dir()
        self.dir.mkdir(parents=True, exist_ok=True)
        self._meta = {}                              # path -> (file stamp, what the chat list shows)

    def _path(self, sid: str) -> Path:
        return self.dir / (sid + ".json")

    def save(self, s: Session) -> None:
        s.data["updated"] = _now()
        atomic_write_json(self._path(s.id), s.data)

    def load(self, sid: str) -> Session:
        s = Session(json.loads(self._path(sid).read_text(encoding="utf-8")))
        s.repair()
        return s

    def search(self, needle: str) -> set:
        """Ids of chats whose title or messages (yours and the model's) contain the text."""
        needle, out = needle.casefold(), set()
        for p in self.dir.glob("*.json"):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                texts = [d.get("title", "")] + [str(m.get("display", m.get("content", "")))
                                                for m in d["messages"] if m.get("role") in ("user", "assistant")]
                if any(needle in t.casefold() for t in texts):
                    out.add(d["id"])
            except (OSError, ValueError, KeyError, AttributeError):
                continue
        return out

    def delete(self, sid: str) -> None:
        try:
            self._path(sid).unlink()
        except OSError:
            pass

    def list_meta(self) -> list:
        out, seen = [], {}
        for p in self.dir.glob("*.json"):
            try:
                st = p.stat()
                stamp = (st.st_mtime_ns, st.st_size, st.st_ino)     # a save replaces the file
                kept = self._meta.get(p)
                if kept and kept[0] == stamp:        # reading every long chat again made the list slow
                    meta = kept[1]
                else:
                    d = json.loads(p.read_text(encoding="utf-8"))
                    meta = {"id": d["id"], "title": d.get("title", ""), "project": d.get("project", ""),
                            "updated": d.get("updated", ""),
                            "partial": bool(d["messages"] and d["messages"][-1].get("partial"))}
                seen[p] = (stamp, meta)
                out.append(dict(meta))
            except (OSError, ValueError, KeyError):
                continue
        self._meta = seen
        out.sort(key=lambda m: m["updated"], reverse=True)
        return out


def markdown(session: "Session") -> str:
    """The chat as a readable file: what you wrote, what the model answered, which tools it used."""
    out = ["# %s" % (session.title or tr("Czat")), ""]
    for m in session.messages:
        role = m.get("role")
        text = str(m.get("display", m.get("content", "")) or "").strip()
        if role == "user":
            out += ["## Ty", "", text, ""]
        elif role == "assistant" and text:
            out += ["## Model", "", text, ""]
        elif role == "tool":
            out += [tr("- narzędzie %s: %s") % (m.get("name", ""), m.get("ui", "")), ""]
        elif role == "note" and text:
            out += [text, ""]
    return "\n".join(out)
