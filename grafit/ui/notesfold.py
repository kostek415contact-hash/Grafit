"""The step that brings ROADMAP.md and CLAUDE.md up to date is shown folded, apart from the answer."""
import html
import re

from ..core.i18n import tr


def is_notes(m: dict) -> bool:
    """The request for that step (older chats have only its label)."""
    return bool(m.get("notes")) or m.get("auto") == tr("Aktualizacja ROADMAP.md i CLAUDE.md")


def steps(msgs: list) -> set:
    """Which messages of a turn belong to that step."""
    found, inside = set(), False
    for i, m in msgs:
        if m["role"] == "user":
            inside = is_notes(m)
        elif inside:
            found.add(i)
    return found


def rerun_prop_link(note: str) -> str:
    """Under a note about a finished prop: run its script again, without asking the model."""
    model = re.search(r"([^/\n]+)\.fbx$", note, re.M)
    if not model:
        return ""
    return ('<div class="row"><a class="step" href="prop:%s">%s</a></div>'
            % (html.escape(model.group(1)), tr("↻ wygeneruj ten prop jeszcze raz")))
