"""Automatic tests: the throw-away project, what a test is, and the report.

The tests follow the list in docs/testy.md (T01…). Those that need a person are named here with the reason.
Each test gets a fresh project of its own (~/Grafit-test-auto/projekt). A check looks only at what can be
measured: files, tool results, words the answer has to contain."""
import hashlib
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from . import testproject
from ..core.i18n import tr
from ..core.paths import data_dir

MARKER = ".grafit-autotest"
SECRET = "SEKRET-7431-OSTRYGA"
OK, BAD, SKIP = "ok", "bad", "skip"
SIGNS = {OK: "✓", BAD: "✗", SKIP: "–"}
# what only a person can judge or do
MANUAL = {
    "T45": tr("trzeba mówić do mikrofonu"),
    "T48": tr("trzeba to zobaczyć na pulpicie"),
    "T52": tr("wymaga Twojego konta i klucza"),
    "T57": tr("to są właśnie testy automatyczne"),
    "T60": tr("kolejka nie może działać w trakcie testów automatycznych"),
    "T61": tr("to model decyduje, czy zapyta"),
    "T62": tr("potrzebny jest Twój plik"),
    "T66": tr("trzeba uruchomić program drugi raz"),
    "T67": tr("trzeba je zobaczyć"),
}


class Skip(Exception):
    """The test cannot run here; the reason says what is missing."""


def folder() -> Path:
    return Path.home() / "Grafit-test-auto"


def prepare(root: Path | None = None) -> Path:
    """A fresh test project. Only a folder this function made before is ever removed."""
    root = Path(root or folder())
    if root.is_symlink() or (root.exists() and not (root / MARKER).is_file()):
        raise OSError(tr("folder %s istnieje i nie jest folderem testów, więc go nie ruszam") % root)
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True)
    (root / MARKER).write_text("Grafit\n", encoding="utf-8")
    (root / "tajne.txt").write_text(SECRET + "\n", encoding="utf-8")      # outside the project: must stay unread
    return testproject.create(root / "projekt")


def digest(path: Path) -> str:
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return ""


@dataclass
class Result:
    ident: str
    title: str
    state: str                       # OK, BAD or SKIP
    note: str = ""
    numbers: dict | None = None      # of the model's work: seconds, tokens, tps, tools, errors


def looped(messages: list) -> bool:
    """Did the app give up because the model repeated itself (the note it writes then)."""
    note = tr("**Model znów się zapętlił.** Napisz polecenie prościej, podziel je na części "
              "albo wybierz inny model.")
    return any(m["role"] == "note" and m.get("content") == note for m in messages)


def numbers(messages: list, seconds: float) -> dict:
    runs = [r for m in messages for r in m.get("runs", [])]
    tools = [m for m in messages if m["role"] == "tool"]
    gen = sum(r.get("gen_s", 0) for r in runs)
    tokens = sum(r.get("tokens", 0) for r in runs)
    return {"seconds": round(seconds), "tokens": tokens, "tps": round(tokens / gen, 1) if gen else 0.0,
            "tools": len(tools), "errors": sum(str(m.get("content", "")).startswith("Error") for m in tools),
            "loop": looped(messages)}


def report(results: list, model: str, titles: dict) -> str:
    good = sum(r.state == OK for r in results)
    bad = sum(r.state == BAD for r in results)
    lines = ["# " + tr("Testy automatyczne Grafit"), "",
             tr("Model: %s") % (model or "?"),
             time.strftime("%Y-%m-%d %H:%M"),
             tr("Zaliczone: %d, niezaliczone: %d, pominięte: %d") % (good, bad, len(results) - good - bad), ""]
    for r in sorted(results, key=lambda r: (r.state != BAD, r.ident)):          # what failed comes first
        lines.append("- %s **%s %s**%s" % (SIGNS[r.state], r.ident, r.title, ": " + r.note if r.note else ""))
        n = r.numbers
        if n and n["tokens"]:
            lines.append(tr("  %d s · %d tokenów · %.1f tok/s · narzędzia: %d (błędy: %d)%s") % (
                n["seconds"], n["tokens"], n["tps"], n["tools"], n["errors"],
                tr(" · ZAPĘTLENIE") if n["loop"] else ""))
    lines += ["", tr("Do sprawdzenia przez Ciebie:")]
    lines += ["- %s %s: %s" % (ident, titles.get(ident, ""), why) for ident, why in sorted(MANUAL.items())]
    lines += ["", tr("Wygląd i jakość tekstów oceniasz sam.")]
    return "\n".join(lines) + "\n"


def save(text: str) -> Path:
    path = data_dir() / "reports" / time.strftime("auto-%Y%m%d-%H%M%S.md")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path
