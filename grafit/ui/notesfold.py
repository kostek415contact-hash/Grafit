"""The step that brings ROADMAP.md and CLAUDE.md up to date is shown folded, apart from the answer."""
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
