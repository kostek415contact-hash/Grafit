"""Talking to Hugging Face and GitHub: fetching, readable errors and a background task."""
import urllib.error
import urllib.parse
import urllib.request
from PyQt6.QtCore import QThread, pyqtSignal

from ..core.i18n import tr

HF = "https://huggingface.co"
CODELOAD = "https://codeload.github.com"
RAW = "https://raw.githubusercontent.com"


def _open(url: str, headers=None, timeout: int = 30):
    req = urllib.request.Request(url, headers=dict({"User-Agent": "Grafit"}, **(headers or {})))
    return urllib.request.urlopen(req, timeout=timeout)


def fetch(url: str, limit: int = 8_000_000) -> bytes:
    with _open(url) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError(tr("odpowiedź jest zbyt duża"))
    return data


def reason(e: Exception) -> str:
    code = getattr(e, "code", None)
    if code in (401, 403):
        return tr("serwer odmówił (model wymaga konta albo przyjęcia licencji)")
    if code == 404:
        return tr("nie znaleziono")
    if code == 429:
        return tr("za dużo zapytań, spróbuj za chwilę")
    if isinstance(e, urllib.error.URLError):
        return tr("brak połączenia (%s)") % e.reason
    return str(e) or type(e).__name__


class Task(QThread):
    """One function in the background; done(result, error)."""
    done = pyqtSignal(object, str)
    _active = set()

    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args
        Task._active.add(self)
        self.finished.connect(lambda: Task._active.discard(self))

    def run(self):
        try:
            self.done.emit(self.fn(*self.args), "")
        except Exception as e:  # noqa: BLE001 - shown to the user
            self.done.emit(None, reason(e))
