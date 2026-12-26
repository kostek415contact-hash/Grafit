"""The download queue and history (no network: the download thread is replaced)."""
from PyQt6.QtCore import QObject, pyqtSignal

from grafit.extensions import model_download
from grafit.extensions import downloads


class Fake(QObject):
    progress = pyqtSignal(object, object)
    done = pyqtSignal(str, str)
    made = []

    def __init__(self, repo, files, folder):
        super().__init__()
        self.repo, self.total = repo, sum(f["size"] for f in files)
        Fake.made.append(self)

    def start(self):
        pass

    def wait(self, ms=0):
        return True


class Cfg:
    def __init__(self):
        self.data = {"models_dir": "/tmp/m"}

    def save(self):
        pass


class Win:
    def __init__(self, cfg):
        self.cfg, self.notes = cfg, []
        self.lbl_stats = type("L", (), {"setText": lambda _, t: None})()

    def _notify(self, text):
        self.notes.append(text)


def queue(win):
    return downloads.Downloads(win.cfg, win._notify, win.lbl_stats.setText)


def _file(name):
    return {"label": name, "files": [{"path": name, "size": 100}]}


def test_queue_then_history(monkeypatch):
    monkeypatch.setattr(model_download, "Download", Fake)
    Fake.made = []
    cfg = Cfg()
    d = queue(Win(cfg))
    for name in ("a", "b", "c", "b"):
        d.start("me/Repo", _file(name))
    assert d.active["name"] == "a" and [i["name"] for i in d.queue] == ["b", "c"]
    assert d.state("me/Repo", "b") == "queued" and d.state("me/Repo", "a") == "active"
    d.move_up(d.queue[1])
    Fake.made[-1].done.emit("/tmp/a", "")
    assert d.active["name"] == "c" and d.history[0]["status"] == "done"
    Fake.made[-1].done.emit("", "no network")
    assert d.history[0]["status"] == "failed" and d.active["name"] == "b"
    # closed in the middle: offered again after the next start
    again = queue(Win(cfg))
    assert again.history[0]["name"] == "b" and again.history[0]["status"] == "cancelled"
    again.retry(again.history[0])
    assert again.active["name"] == "b" and all(e["name"] != "b" for e in again.history)
