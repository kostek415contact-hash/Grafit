"""The queue of model downloads: progress, pause, resume."""
import time
from pathlib import Path

from . import model_download

from ..core.i18n import tr

GIB = 1024 ** 3


class Downloads:
    """Model downloads: one runs, the others wait, finished ones stay in the history.

    It outlives the page that shows it. "notify" tells the user a file has arrived, "status" shows the last line."""

    KEEP = 30

    def __init__(self, cfg, notify=lambda text: None, status=lambda text: None):
        self.cfg, self.notify, self.status = cfg, notify, status
        self.job = self.active = None
        self.text, self.done_bytes, self.total, self.speed = "", 0, 0, 0.0
        self.queue, self.watchers, self.then = [], [], None
        data = cfg.data
        unfinished = data.pop("downloads_unfinished", [])        # the app closed while these ran or waited
        for item in unfinished:
            self._remember(item, "cancelled")
        if unfinished:
            cfg.save()

    @property
    def running(self) -> bool:
        return self.job is not None

    @property
    def history(self) -> list:
        return self.cfg.data.setdefault("download_history", [])

    def state(self, repo: str, label: str) -> str:
        """"active", "queued" or "" for one file of one repository."""
        same = lambda i: i and i["repo"] == repo and i["name"] == label
        return "active" if same(self.active) else "queued" if any(map(same, self.queue)) else ""

    def start(self, repo: str, chosen: dict, vision: dict = None, folder=None, then=None):
        if self.state(repo, chosen["label"]):
            return
        files = chosen["files"] + (vision["files"] if vision else [])
        folder = folder or model_download.model_folder(self.cfg.data["models_dir"], repo)
        item = {"repo": repo, "name": chosen["label"], "files": files, "folder": str(folder),
                "size": sum(f["size"] for f in files), "then": then}
        self.queue.append(item)
        if not self.running:
            self._next()
        else:
            self._save()
            self._tell()

    def retry(self, entry: dict):
        """Again from the history; what is already on disk is kept."""
        self.history.remove(entry)
        self.start(entry["repo"], {"label": entry["name"], "files": entry["files"]}, folder=entry["folder"])
        self.cfg.save()

    def unqueue(self, item: dict):
        self.queue.remove(item)
        self._save()
        self._tell()

    def move_up(self, item: dict):
        i = self.queue.index(item)
        if i:
            self.queue[i - 1], self.queue[i] = item, self.queue[i - 1]
            self._tell()

    def forget(self, entry: dict = None):
        """Take one entry, or all, off the list. Files are not touched."""
        if entry is None:
            self.history.clear()
        else:
            self.history.remove(entry)
        self.cfg.save()
        self._tell()

    def _next(self):
        if not self.queue:
            self._save()
            return
        item = self.active = self.queue.pop(0)
        self.then = item["then"]
        self.job = model_download.Download(item["repo"], item["files"], Path(item["folder"]))
        self.name = item["name"]
        self.done_bytes, self.total, self.speed = 0, self.job.total, 0.0
        self._mark = None
        self.text = tr("Pobieram %s…") % self.name
        self.job.progress.connect(self._progress)
        self.job.done.connect(self._done)
        self.job.start()
        self._save()
        self._tell()

    def _save(self):
        waiting = ([self.active] if self.active else []) + self.queue
        self.cfg.data["downloads_unfinished"] = [{k: v for k, v in i.items() if k != "then"} for i in waiting]
        self.cfg.save()

    def _remember(self, item: dict, status: str, error: str = ""):
        entry = {k: item[k] for k in ("repo", "name", "files", "folder", "size")}
        entry.update(status=status, error=error, when=time.strftime("%Y-%m-%d %H:%M"))
        self.history[:] = [e for e in self.history
                           if (e["repo"], e["name"]) != (entry["repo"], entry["name"])]
        self.history.insert(0, entry)
        del self.history[self.KEEP:]

    def cancel(self):
        if self.job:
            self.job.stop.set()
            self.text = tr("Przerywam…")
            self._tell()

    def shutdown(self):
        if self.job:
            self.job.done.disconnect()                # stays in downloads_unfinished for the next start
            self.job.stop.set()
            self.job.wait(5000)

    def _progress(self, done, total):
        now = time.monotonic()
        if self._mark is None:
            self._mark = (now, done)
        elif now - self._mark[0] >= 1.0:
            rate = (done - self._mark[1]) / (now - self._mark[0])
            self.speed = rate if not self.speed else 0.7 * self.speed + 0.3 * rate
            self._mark = (now, done)
        self.done_bytes, self.total = done, total
        self.text = tr("Pobieram %s: %.1f z %.1f GB") % (self.name, done / GIB, total / GIB)
        self._tell()

    def _done(self, path: str, error: str):
        job, self.job = self.job, None
        item, self.active = self.active, None
        job.wait(3000)
        self._remember(item, "done" if path else "failed" if error else "cancelled", error)
        if path:
            self.text = tr("Pobrano %s. Jest na liście „Wybierz model”.") % self.name
            self.notify(self.text)
            if self.then:
                self.then()
        else:
            self.text = (tr("Nie pobrano: %s") % error) if error else \
                tr("Przerwano. „Pobierz” dokończy od tego samego miejsca.")
        self.status(self.text)
        self._next()
        self._tell()

    def _tell(self):
        for watcher in list(self.watchers):
            watcher()
