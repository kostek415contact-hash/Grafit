"""One text file that helps to find a fault: versions, settings, the server log, the app's own errors and
the test results. Chats and project files are not included; keys, tokens and passwords are blanked."""
import json
import re
import time
from pathlib import Path

from .. import __version__
from . import backup, health
from ..core.paths import data_dir
from ..core.i18n import tr

HIDDEN = "<ukryte>"
SECRET_KEY = re.compile(r"(?i)^(key|token|password|secret|plugin_env|authorization)$|api_?key|_token$")
SECRET_TEXT = (
    (re.compile(r"\b(hf_|ghp_|gho_|github_pat_|sk-|xox[abp]-)[A-Za-z0-9_\-]{6,}"), HIDDEN),
    (re.compile(r"(?i)(--api-key(?:-file)?[ =]+|bearer\s+)[^\s\"',]+"), r"\1" + HIDDEN),
    (re.compile(r"(?i)((?:api[-_ ]?key|token|password|passwd|secret|authorization)[\"']?\s*[:=]\s*[\"']?)"
                r"(?!bearer\b)[^\s\"',<]+"), r"\1" + HIDDEN),
    (re.compile(r"(\w+://)[^/\s:@]+:[^/\s@]+@"), r"\1" + HIDDEN + "@"),
)


def errors_path() -> Path:
    return data_dir() / "errors.log"


def scrub(text: str) -> str:
    for pattern, new in SECRET_TEXT:
        text = pattern.sub(new, text)
    return text.replace(str(Path.home()), "~")


def _clean(value):
    if isinstance(value, dict):
        return {k: (HIDDEN if SECRET_KEY.search(str(k)) and v else _clean(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    return value


def _tail(path: Path, limit: int = 20_000) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")[-limit:]
    except OSError:
        return ""


def build(settings: dict, server_lines, results: str, rows: list) -> str:
    parts = [("Grafit", "%s · %s" % (__version__, time.strftime("%Y-%m-%d %H:%M"))),
             (tr("Sprawdzenie programów"), health.text(rows)),
             (tr("Wyniki testów"), results or "-"),
             (tr("Błędy aplikacji"), _tail(errors_path()) or "-"),
             (tr("Log llama-server (ostatnie linie)"), "\n".join(list(server_lines)[-300:]) or "-"),
             (tr("Ustawienia"), json.dumps(_clean(settings), indent=1, ensure_ascii=False))]
    return scrub("\n\n".join("===== %s =====\n%s" % p for p in parts)) + "\n"


def folder() -> Path:
    return backup.folder().parent / "Raporty"


def save(content: str) -> Path:
    target = folder()
    target.mkdir(parents=True, exist_ok=True)
    path = target / ("grafit-raport-%s.txt" % time.strftime("%Y%m%d-%H%M%S"))
    path.write_text(content, encoding="utf-8")
    return path
