"""Tasks to be done while you are away: the list on disk and the report of a run."""
import json
import time
import uuid

from ..core.config import atomic_write_json
from ..core.i18n import tr
from ..core.paths import data_dir

WAITING, RUNNING, DONE, FAILED = "waiting", "running", "done", "failed"
MARKS = {WAITING: "·", RUNNING: "▶", DONE: "✓", FAILED: "✗"}


def path():
    return data_dir() / "queue.json"


def load() -> list:
    try:
        rows = json.loads(path().read_text(encoding="utf-8"))
        rows = [r for r in rows if isinstance(r, dict) and isinstance(r.get("text"), str) and r.get("id")]
    except (OSError, ValueError, TypeError):
        return []
    for r in rows:
        r.setdefault("project", "")
        r.setdefault("result", "")
        if r.get("state") not in MARKS:
            r["state"] = WAITING
    return rows


def save(rows: list):
    atomic_write_json(path(), rows)


def add(text: str, project: str) -> list:
    rows = load()
    rows.append({"id": uuid.uuid4().hex[:12], "project": project, "text": text.strip(), "state": WAITING, "result": ""})
    save(rows)
    return rows


def update(ident: str, **changes) -> list:
    rows = load()
    for r in rows:
        if r["id"] == ident:
            r.update(changes)
    save(rows)
    return rows


def remove(ident: str) -> list:
    rows = [r for r in load() if r["id"] != ident]
    save(rows)
    return rows


def move(ident: str, step: int) -> list:
    rows = load()
    i = next((n for n, r in enumerate(rows) if r["id"] == ident), None)
    if i is not None and 0 <= i + step < len(rows):
        rows[i], rows[i + step] = rows[i + step], rows[i]
        save(rows)
    return rows


def report(done: list, waiting: int) -> str:
    """done: [(text, ok, seconds, changed files, note)]"""
    lines = ["# " + tr("Kolejka zadań"), "", time.strftime("%Y-%m-%d %H:%M"),
             tr("Zrobione: %d, nieudane: %d, nie ruszone: %d") % (
                 sum(ok for _t, ok, *_ in done), sum(not ok for _t, ok, *_ in done), waiting), ""]
    for text, ok, seconds, files, note in done:
        lines.append("- %s %s (%d s)%s" % ("✓" if ok else "✗", " ".join(text.split())[:120], seconds,
                                           ": " + note if note else ""))
        if files:
            lines.append("  " + tr("zmienione pliki: %s") % ", ".join(files))
    lines += ["", tr("Sprawdź zmiany w Git. Całe zadanie cofniesz w Ustawienia → Punkty przywracania.")]
    return "\n".join(lines) + "\n"


def save_report(text: str):
    target = data_dir() / "reports" / time.strftime("kolejka-%Y%m%d-%H%M%S.md")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target
