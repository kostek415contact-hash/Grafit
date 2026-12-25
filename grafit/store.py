"""The two places to get things from: models to download and the plugin centre. Both are pages of the
main window."""
import datetime
import re
import time

from pathlib import Path

from PyQt6 import sip
from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QSizePolicy, QApplication, QDialog, QFrame, QHBoxLayout, QLineEdit, QProgressBar, QStackedWidget,
                             QVBoxLayout, QWidget)

from . import discovery, market, plugins, sysinfo
from .hubparts import Avatar, Grid, Readme, background, button, hub_card, label, scroller, strip
from .modelhub import SIZE, NameLabel, Segmented, quant_of
from . import keyring
from .runpanel import RunPanel
from .rows import Combo, Switch
from .i18n import tr

GIB = 1024 ** 3
SORTS = ((tr("Najnowsze"), "lastModified"), (tr("Popularne"), "trendingScore"), (tr("Pobrania"), "downloads"),
         (tr("Polubienia"), "likes"))
AUTHORS = ((tr("Polecane (Unsloth)"), "unsloth"), (tr("Wszyscy autorzy"), ""))
TASKS = {"text-generation": tr("Tekst"), "image-text-to-text": tr("Obraz i tekst"), "any-to-any": tr("Wszystko do wszystkiego")}
PICKS = ("unity", "code-review", "commit-commands", "frontend-design", "pr-review-toolkit", "skill-creator",
         "feature-dev")


def fit_note(size: int, vram: float, ram: float) -> str:
    """A rough answer to "will it run here"; `size` in bytes, memory in GiB."""
    need = size / GIB + 1.0                      # weights plus buffers and a modest context
    if vram and need <= vram:
        return tr("mieści się w VRAM")
    if need <= vram + ram - 6:                   # leave room for the system and an editor
        return tr("VRAM + RAM (wolniej)")
    return tr("za duży na ten komputer")


def best_choice(models: list, vram: float, ram: float) -> int:
    """The file to offer first: a good 4-bit one that fits, else the largest that fits, else the smallest."""
    fits = [i for i, m in enumerate(models) if not fit_note(m["size"], vram, ram).startswith(tr("za duży"))]
    good = [i for i in fits if re.search(r"(IQ4_XS|Q4_K_M)", models[i]["label"])]
    return (good or fits[-1:] or [0])[0]


def short_name(repo: str) -> str:
    return re.sub(r"(?i)-GGUF$", "", repo.partition("/")[2])


def size_tag(name: str) -> str:
    m = SIZE.search(name)
    return m.group(1).upper() if m else ""


def ago(stamp: str) -> str:
    try:
        then = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return ""
    days = (datetime.datetime.now(datetime.timezone.utc) - then).days
    if days < 1:
        return tr("dzisiaj")
    if days < 31:
        return tr("1 dzień temu") if days == 1 else tr("%d dni temu") % days
    return tr("%d mies. temu") % (days // 30) if days < 365 else tr("ponad rok temu")


class Downloads:
    """Model downloads: one runs, the others wait, finished ones stay in the history.

    It belongs to the window, so it survives closing the page."""

    KEEP = 30

    def __init__(self, win):
        self.win = win
        self.job = self.active = None
        self.text, self.done_bytes, self.total, self.speed = "", 0, 0, 0.0
        self.queue, self.watchers, self.then = [], [], None
        data = win.cfg.data
        unfinished = data.pop("downloads_unfinished", [])        # the app closed while these ran or waited
        for item in unfinished:
            self._remember(item, "cancelled")
        if unfinished:
            win.cfg.save()

    @property
    def running(self) -> bool:
        return self.job is not None

    @property
    def history(self) -> list:
        return self.win.cfg.data.setdefault("download_history", [])

    def state(self, repo: str, label: str) -> str:
        """"active", "queued" or "" for one file of one repository."""
        same = lambda i: i and i["repo"] == repo and i["name"] == label
        return "active" if same(self.active) else "queued" if any(map(same, self.queue)) else ""

    def start(self, repo: str, chosen: dict, vision: dict = None, folder=None, then=None):
        if self.state(repo, chosen["label"]):
            return
        files = chosen["files"] + (vision["files"] if vision else [])
        folder = folder or market.model_folder(self.win.cfg.data["models_dir"], repo)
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
        self.win.cfg.save()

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
        self.win.cfg.save()
        self._tell()

    def _next(self):
        if not self.queue:
            self._save()
            return
        item = self.active = self.queue.pop(0)
        self.then = item["then"]
        self.job = market.Download(item["repo"], item["files"], Path(item["folder"]))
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
        self.win.cfg.data["downloads_unfinished"] = [{k: v for k, v in i.items() if k != "then"} for i in waiting]
        self.win.cfg.save()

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
            self.win._notify(self.text)
            if self.then:
                self.then()
        else:
            self.text = (tr("Nie pobrano: %s") % error) if error else \
                tr("Przerwano. „Pobierz” dokończy od tego samego miejsca.")
        self.win.lbl_stats.setText(self.text)
        self._next()
        self._tell()

    def _tell(self):
        for watcher in list(self.watchers):
            watcher()


class DownloadPanel(QWidget):
    """"Odkrywaj": what is popular and new on Hugging Face, and a page for one model."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.hub = None                      # the model hub holding this panel
        self.rows, self.trending, self.files, self.cards = [], [], {}, {}
        self.row, self.readmes = None, {}    # the model whose page is open
        self.searched = False
        self.asked = None
        self.list_files = market.model_files
        self.from_local = False              # the page was opened from "Na tym komputerze"
        ram = sysinfo.ram_gb()
        self.ram = ram[1] if ram else 0.0

        self.controls = QWidget()            # sits next to the tabs of the hub
        top = QHBoxLayout(self.controls)
        top.setContentsMargins(0, 0, 0, 0)
        self.search = QLineEdit(placeholderText=tr("Szukaj modeli na Hugging Face (Enter)"), objectName="pill")
        self.search.returnPressed.connect(self.run_search)
        top.addWidget(self.search, 1)
        self.author = Combo()
        for text, value in AUTHORS:
            self.author.addItem(text, value)
        self.author.setMinimumWidth(190)
        self.author.activated.connect(lambda _: self.run_search())
        top.addWidget(self.author)
        self.sort = Combo()
        for text, value in SORTS:
            self.sort.addItem(text, value)
        self.sort.setMinimumWidth(140)
        self.sort.activated.connect(lambda _: self.run_search())
        top.addWidget(self.sort)

        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.status = label("", "muted", True)
        v.addWidget(self.status)
        self.stack = QStackedWidget()
        self.area = scroller()               # the list
        self.stack.addWidget(self.area)
        self.detail = scroller()             # one model
        self.stack.addWidget(self.detail)
        v.addWidget(self.stack, 1)
        foot = QHBoxLayout()
        self.progress_text = label("", "muted")
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.btn_cancel = button(tr("Przerwij"), win.downloads.cancel)
        foot.addWidget(self.progress_text)
        foot.addWidget(self.bar, 1)
        foot.addWidget(self.btn_cancel)
        v.addLayout(foot)
        self.was_running = (id(win.downloads.active), len(win.downloads.queue))
        win.downloads.watchers.append(self.sync)
        self.sync()

    def showEvent(self, e):
        super().showEvent(e)
        if not self.searched:
            self.searched = True
            QTimer.singleShot(0, lambda: self.run_search(keep_page=True))

    def stop(self):
        if self.sync in self.win.downloads.watchers:
            self.win.downloads.watchers.remove(self.sync)

    def sync(self):
        if sip.isdeleted(self):
            return
        d = self.win.downloads
        self.progress_text.setText(d.text)
        self.bar.setVisible(d.running)
        self.btn_cancel.setVisible(d.running)
        self.bar.setValue(int(1000 * d.done_bytes / d.total) if d.total else 0)
        now = (id(d.active), len(d.queue))
        if now != self.was_running:
            self.was_running = now
            if self.row:
                self._update_pick()

    # ---------- the list
    def run_search(self, keep_page: bool = False):
        self.searched = True
        self.status.setText("" if keep_page and self.row else tr("Czytam listę z Hugging Face…"))
        if not keep_page:
            self.from_local = False
            self.back()
        query, sort, author = self.search.text().strip(), self.sort.currentData(), self.author.currentData()
        asked = self.asked = (query, sort, author)
        background(self, lambda rows, error: self._found(rows, error, asked),
                   market.search_models, query, sort, 60, author)
        if not query and not self.trending:
            background(self, self._trends, market.search_models, "", "trendingScore", 30, "")

    def _found(self, rows, error, asked):
        if asked != self.asked:
            return
        if error:
            self.status.setText(tr("Nie udało się połączyć z Hugging Face: %s") % error)
            return
        self.rows = rows
        self.status.setText("" if rows else tr("Nic nie znaleziono."))
        self.render()

    def _trends(self, rows, error):
        if not error:
            self.trending = rows[:12]
            self.render()

    def render(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 4, 8, 0)
        v.setSpacing(8)
        query = self.asked[0] if self.asked else ""
        if self.trending and not query:
            v.addWidget(label(tr("Na topie"), "section"))
            v.addWidget(strip([self._small(row) for row in self.trending], 128))
        title = tr("Wyniki") if query else tr("%s modele%s") % (
            dict((b, a) for a, b in SORTS)[self.asked[1] if self.asked else "lastModified"],
            " Unsloth" if self.asked and self.asked[2] == "unsloth" else "")
        v.addWidget(label(title, "section"))
        self.cards = {row["repo"]: self._wide(row) for row in self.rows}
        v.addWidget(Grid(list(self.cards.values())))
        v.addStretch(1)
        self.area.setWidget(page)

    def _org(self, row: dict) -> str:
        return (row.get("base") or row["repo"]).partition("/")[0]

    def _small(self, row: dict):
        card, v = hub_card(lambda: self.open_model(row))
        card.setFixedSize(190, 112)
        head = QHBoxLayout()
        head.addWidget(Avatar(short_name(row["repo"]), self._org(row), 36), 0, Qt.AlignmentFlag.AlignTop)
        text = QVBoxLayout()
        text.setSpacing(0)
        name = NameLabel(short_name(row["repo"]))
        name.setToolTip(row["repo"])
        text.addWidget(name)
        text.addWidget(label(row["repo"].partition("/")[0], "muted"))
        head.addLayout(text, 1)
        v.addLayout(head)
        v.addStretch(1)
        foot = QHBoxLayout()
        foot.addWidget(label("↓ %s   ♡ %s" % (_short(row["downloads"]), _short(row["likes"])), "muted"))
        foot.addStretch(1)
        if size_tag(row["repo"]):
            foot.addWidget(label(size_tag(row["repo"]), "tag"))
        v.addLayout(foot)
        return card

    def _wide(self, row: dict):
        card, v = hub_card(lambda: self.open_model(row))
        card.repo = row["repo"]
        h = QHBoxLayout()
        h.setSpacing(12)
        h.addWidget(Avatar(short_name(row["repo"]), self._org(row), 44))
        text = QVBoxLayout()
        text.setSpacing(2)
        name = NameLabel(row["repo"].partition("/")[2])
        name.setToolTip(row["repo"])
        text.addWidget(name)
        text.addWidget(label(row["repo"].partition("/")[0] + (tr("  ·  wymaga konta") if row.get("gated") else ""),
                             "muted"))
        meta = QHBoxLayout()
        meta.setSpacing(8)
        facts = [TASKS.get(row.get("task"), ""), size_tag(row["repo"]), ago(row.get("updated", ""))]
        meta.addWidget(label("  ·  ".join(x for x in facts if x), "muted"))
        meta.addWidget(label("↓ " + _short(row["downloads"]), "tag"))
        meta.addWidget(label("♡ " + _short(row["likes"]), "tag"))
        meta.addStretch(1)
        text.addLayout(meta)
        h.addLayout(text, 1)
        v.addLayout(h)
        return card

    # ---------- one model
    def back(self):
        self.row = None
        self.stack.setCurrentIndex(0)
        if self.from_local:
            self.from_local = False
            self.hub.show_tab(0, save=False)

    def open_local(self, group: dict):
        repo = group["variants"][0]["repo"]
        self.from_local = True
        row = next((r for r in self.rows + self.trending if r["repo"] == repo), None)
        self.open_model(row or {"repo": repo})
        if row is None:                      # fill in the numbers and tags when they arrive
            background(self, lambda info, error: self._informed(repo, info), market.model_info, repo)

    def _informed(self, repo, info):
        if info and self.row and self.row["repo"] == repo:
            self.open_model(info)

    def open_model(self, row: dict):
        repo = row["repo"]
        self.row = row
        self.status.setText("")
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 8, 0)
        v.setSpacing(10)
        line = QHBoxLayout()
        line.addWidget(button(tr("‹  Wróć do moich modeli") if self.from_local else tr("‹  Wróć do listy"), self.back))
        line.addStretch(1)
        v.addLayout(line)
        head = QHBoxLayout()
        head.setSpacing(14)
        head.addWidget(Avatar(short_name(repo), self._org(row), 60))
        text = QVBoxLayout()
        title = QHBoxLayout()
        title.addWidget(label(repo.partition("/")[2], "bigname"))
        title.addWidget(button("⧉", lambda: QApplication.clipboard().setText(repo), "iconbtn", tr("Kopiuj nazwę")))
        title.addWidget(button("↗", lambda: QDesktopServices.openUrl(QUrl("https://huggingface.co/" + repo)),
                               "iconbtn", tr("Otwórz w przeglądarce")))
        title.addStretch(1)
        text.addLayout(title)
        text.addWidget(label(repo.partition("/")[0], "muted"))
        head.addLayout(text, 1)
        v.addLayout(head)
        self.tags = QHBoxLayout()
        for tag in (TASKS.get(row.get("task"), ""), tr("Wizja") if row.get("task") == "image-text-to-text" else "",
                    tr("Myślenie") if row.get("thinks") else "", tr("Baza ") + row["base"] if row.get("base") else "",
                    "↓ " + _short(row["downloads"]) if row.get("downloads") else "",
                    "♡ " + _short(row["likes"]) if row.get("likes") else ""):
            if tag:
                self.tags.addWidget(label(tag, "tag"))
        self.tags.addStretch(1)
        v.addLayout(self.tags)

        picker = QFrame(objectName="picker")
        p = QHBoxLayout(picker)
        p.setContentsMargins(10, 8, 8, 8)
        self.quant = Combo()
        self.quant.setMinimumWidth(360)
        self.quant.currentIndexChanged.connect(lambda _: self._update_pick())
        p.addWidget(self.quant)
        self.fit = label("", "muted")
        p.addWidget(self.fit)
        p.addStretch(1)
        self.vision = Switch()
        self.vision.toggled.connect(lambda _: self.row and self._update_pick())
        self.vision_text = label("", "muted")
        p.addWidget(self.vision_text)
        p.addWidget(self.vision)
        self.gear = button("⚙", self._configure, "iconbtn", tr("Ustawienia i profile tego modelu"))
        p.addWidget(self.gear)
        self.run = button(tr("Pobierz"), self._run_or_get, "primary")
        self.run.setMinimumWidth(120)
        p.addWidget(self.run)
        v.addWidget(picker)

        self.about = Readme()
        self.about.setMinimumHeight(340)
        v.addWidget(self.about, 1)
        self.detail.setWidget(page)
        self.stack.setCurrentIndex(1)
        self._fill_files()
        if repo not in self.files:
            background(self, lambda found, error: self._listed(repo, found, error), self.list_files, repo)
        if repo in self.readmes:
            self._about(repo, self.readmes[repo], "")
        else:
            self.about.setPlainText(tr("Czytam opis modelu…"))
            background(self, lambda md, error: self._about(repo, md, error), market.readme, repo)

    def _about(self, repo, text, error):
        if not error:
            self.readmes[repo] = text
        if self.row and self.row["repo"] == repo:
            if error:
                self.about.setPlainText(tr("Brak opisu (%s).") % error)
            else:
                self.about.show_markdown(text)

    def _listed(self, repo, found, error):
        self.files[repo] = found if not error else {"error": error}
        if self.row and self.row["repo"] == repo:
            self._fill_files()

    def local_variants(self, repo: str) -> list:
        return [v for g in (self.hub.groups if self.hub else []) for v in g["variants"] if v.get("repo") == repo]

    def local_path(self, repo: str, model: dict) -> str:
        """Where this file already is on the computer ("" when it is not)."""
        for variant in self.local_variants(repo):
            if variant["name"] == model["label"]:
                return variant["path"]
        folder = market.model_folder(self.win.cfg.data["models_dir"], repo)
        paths = [folder / f["path"].rsplit("/", 1)[-1] for f in model["files"]]
        return str(paths[0]) if paths and all(x.is_file() for x in paths) else ""

    def _fill_files(self):
        repo = self.row["repo"]
        found = self.files.get(repo)
        self.quant.blockSignals(True)
        self.quant.clear()
        models = list((found or {}).get("models", []))
        listed = {m["label"] for m in models}          # what is on disk can be run even without the internet
        models += [{"label": v["name"], "size": v["size"], "files": []}
                   for v in self.local_variants(repo) if v["name"] not in listed]
        for m in models:
            self.quant.addItem("%s     %.1f GB%s" % (quant_of(m["label"]), m["size"] / GIB,
                                                     tr("     ● na dysku") if self.local_path(repo, m) else ""), m)
        if models:
            on_disk = [i for i, m in enumerate(models) if self.local_path(repo, m)]
            current = self.win.profile().get("model_path", "")
            on_disk.sort(key=lambda i: self.local_path(repo, models[i]) != current)
            self.quant.setCurrentIndex(on_disk[0] if on_disk
                                       else best_choice(models, self.win.gpu_total, self.ram))
        elif found is None:
            self.quant.addItem(tr("Czytam listę plików…"))
        else:
            self.quant.addItem(found.get("error") or tr("Brak plików modelu GGUF"))
        self.quant.blockSignals(False)
        vision = (found or {}).get("mmproj") or []
        self.vision.setVisible(bool(vision))
        self.vision_text.setVisible(bool(vision))
        if vision:
            self.vision_text.setText(tr("Z wizją (+%.1f GB)") % (vision[0]["size"] / GIB))
        self._update_pick()

    def _chosen(self):
        data = self.quant.currentData()
        return data if isinstance(data, dict) else None

    def _update_pick(self):
        m = self._chosen()
        path = self.local_path(self.row["repo"], m) if m else ""
        self.fit.setText(fit_note(m["size"], self.win.gpu_total, self.ram) if m else "")
        extra = self._missing_vision(path)
        wanted = extra or m
        state = self.win.downloads.state(self.row["repo"], wanted["label"]) if wanted and (extra or not path) else ""
        self.run.setText(tr("Pobieram…") if state == "active" else tr("W kolejce") if state else
                         tr("Pobierz wizję (%.1f GB)") % (extra["size"] / GIB) if extra else
                         tr("▶  Uruchom") if path else
                         tr("Do kolejki") if self.win.downloads.running else tr("Pobierz"))
        self.run.setEnabled(bool(m) and not state)
        self.gear.setEnabled(bool(path))

    def _run_or_get(self):
        m = self._chosen()
        if not m:
            return
        repo = self.row["repo"]
        path = self.local_path(repo, m)
        vision = self.files.get(repo, {}).get("mmproj") or []
        wanted = bool(vision) and self.vision.isChecked()
        if not path:
            self.win.downloads.start(repo, m, vision[0] if wanted else None)
            return
        extra = self._missing_vision(path)
        if extra:                              # the model is here already, only its "eyes" are not
            win = self.win
            win.downloads.start(repo, {"label": extra["label"], "files": []}, extra, Path(path).parent,
                                lambda: win.vision_ready(path))
            return
        if vision:
            self.win.set_vision(path, wanted)
        self.hub.choose(path)

    def _missing_vision(self, path: str):
        """The projector still to be downloaded for a model that is already on disk."""
        found = (self.files.get(self.row["repo"]) or {}).get("mmproj") or [] if self.row else []
        if path and found and self.vision.isChecked() and not discovery.find_mmproj(path):
            return found[0]
        return None

    def _configure(self):
        m = self._chosen()
        path = self.local_path(self.row["repo"], m) if m else ""
        if path:
            self.hub.configure_model(path)


def _short(n: int) -> str:
    return "%.1fM" % (n / 1e6) if n >= 1e6 else "%.1fK" % (n / 1e3) if n >= 1000 else str(n)


class PluginPage(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.entries, self.note = [], {}
        self.asked_market = ""
        self.cards, self.store_buttons, self.switches = {}, {}, {}
        v = QVBoxLayout(self)
        v.setSpacing(8)
        v.addWidget(label(tr("Komendy „/nazwa” i umiejętności dla modelu. Instaluj tylko od autorów, którym ufasz; "
                          "serwery MCP i hooki działają dopiero po włączeniu na stronie pluginu."), "muted", True))
        bar = QHBoxLayout()
        self.seg = Segmented([tr("Odkrywaj"), tr("Zainstalowane")], lambda i: self.show_tab(1 - i))
        bar.addWidget(self.seg)
        self.search = QLineEdit(placeholderText=tr("Szukaj pluginu, np. unity, review, commit"), objectName="pill")
        self.search.textChanged.connect(lambda _: self.render_store())
        bar.addWidget(self.search, 1)
        self.market_box = Combo()
        self.market_box.addItems(self.markets())
        self.market_box.setMinimumWidth(290)
        self.market_box.activated.connect(lambda _: self.load())
        bar.addWidget(self.market_box)
        self.btn_add = button("+", self._toggle_add, "iconbtn", tr("Dodaj inny katalog z GitHuba"))
        self.btn_refresh = button("↻", lambda: self.load(True), "iconbtn", tr("Wczytaj katalog od nowa"))
        bar.addWidget(self.btn_add)
        bar.addWidget(self.btn_refresh)
        self.seg.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        bar.addStretch(0)                    # the switch keeps its size when the search is hidden
        v.addLayout(bar)
        self.add_row = QWidget()
        add = QHBoxLayout(self.add_row)
        add.setContentsMargins(0, 0, 0, 0)
        self.new_market = QLineEdit(placeholderText=tr("Inny katalog: właściciel/repozytorium"))
        self.new_market.returnPressed.connect(self.add_market)
        add.addWidget(self.new_market, 1)
        add.addWidget(button(tr("Dodaj katalog"), self.add_market))
        self.add_row.hide()
        v.addWidget(self.add_row)
        self.status = label("", "muted", True)
        v.addWidget(self.status)
        self.loading = QProgressBar()
        self.loading.setRange(0, 0)                  # it moves while we wait
        self.loading.setTextVisible(False)
        self.loading.setFixedHeight(4)
        self.loading.hide()
        v.addWidget(self.loading)
        self.stack = QStackedWidget()                # 0 installed, 1 catalog, 2 one plugin
        self.mine, self.store_area = scroller(), scroller()
        self.stack.addWidget(self.mine)
        self.stack.addWidget(self.store_area)
        self.stack.addWidget(self._build_detail())
        self.shown = None                    # (id, catalog entry or None) of the open plugin
        self.details = {}
        self.before_detail = 1
        v.addWidget(self.stack, 1)
        self.render_installed()
        self.show_tab(0 if market.installed() else 1)

    def markets(self) -> list:
        extra = [m for m in self.win.cfg.data.get("markets", []) if market.REPO.match(str(m))]
        return list(market.MARKETS) + [m for m in extra if m not in market.MARKETS]

    def show_tab(self, index: int):
        self.shown = None
        self.stack.setCurrentIndex(index)
        self.seg.set_current(1 - index)
        for w in (self.search, self.market_box, self.btn_add, self.btn_refresh):
            w.setVisible(index == 1)
        if index == 0:
            self.add_row.hide()
        elif not self.asked_market:
            QTimer.singleShot(0, self.load)

    def _toggle_add(self):
        self.add_row.setVisible(self.add_row.isHidden())

    def add_market(self):
        name = self.new_market.text().strip().removeprefix("https://github.com/").strip("/").removesuffix(".git")
        if not market.REPO.match(name):
            self.status.setText(tr("Podaj katalog jako właściciel/repozytorium."))
            return
        if name not in self.markets():
            self.win.cfg.data.setdefault("markets", []).append(name)
            self.win.cfg.save()
            self.market_box.addItem(name)
        self.new_market.clear()
        self.add_row.hide()
        self.market_box.setCurrentText(name)
        self.load()

    def load(self, refresh: bool = False):
        name = self.asked_market = self.market_box.currentText()
        self.status.setText(tr("Czytam katalog %s…") % name)
        self.loading.show()
        background(self, lambda entries, error: self._loaded(name, entries, error), market.catalog, name, refresh)

    def _loaded(self, name, entries, error):
        if name != self.asked_market:
            return
        self.loading.hide()
        if error:
            self.entries = []
            self.status.setText(tr("Nie udało się wczytać katalogu: %s. Spróbuj przyciskiem ↻.") % error)
        else:
            self.entries = entries
            self.status.setText("")
        self.render_store()

    def install(self, entry: dict):
        pid = market.plugin_id(entry)
        self.note[pid] = tr("Instaluję…")
        self.render_store()
        background(self, lambda meta, error: self._installed(pid, meta, error), market.install_plugin, entry)

    def _installed(self, pid, meta, error):
        self.note[pid] = tr("Nie zainstalowano: ") + error if error else tr("Zainstalowano: %s.") % _parts(meta)
        self.render_installed()
        self.render_store()
        if self.shown and self.shown[0] == pid:
            self._fill_detail()

    # ---------- one plugin
    def _build_detail(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        line = QHBoxLayout()
        line.addWidget(button(tr("‹  Wróć do listy"), self.close_detail))
        line.addStretch(1)
        v.addLayout(line)
        head = QHBoxLayout()
        head.setSpacing(12)
        self.d_avatar = QHBoxLayout()
        head.addLayout(self.d_avatar)
        names = QVBoxLayout()
        self.d_name = label("", "bigname")
        self.d_from = label("", "muted")
        names.addWidget(self.d_name)
        names.addWidget(self.d_from)
        head.addLayout(names, 1)
        self.d_link = button("↗", lambda: QDesktopServices.openUrl(QUrl(self.d_url)), "iconbtn",
                             tr("Otwórz źródło w przeglądarce"))
        head.addWidget(self.d_link)
        self.d_remove = button(tr("Usuń"), lambda: self.remove(self.shown[0]))
        head.addWidget(self.d_remove)
        self.d_install = button(tr("Zainstaluj"), lambda: self.install(self.shown[1]), "primary")
        head.addWidget(self.d_install)
        v.addLayout(head)
        self.d_note = label("", "", True)
        v.addWidget(self.d_note)
        self.d_run = RunPanel(self.win)
        v.addWidget(self.d_run)
        self.d_text = Readme()
        v.addWidget(self.d_text, 1)
        self.d_url = ""
        return page

    def open_plugin(self, pid: str, entry: dict = None, meta: dict = None):
        """What the plugin does: its commands, skills and README."""
        info = entry or meta
        if self.shown is None:
            self.before_detail = self.stack.currentIndex()
        self.shown = (pid, entry)
        while self.d_avatar.count():
            self.d_avatar.takeAt(0).widget().deleteLater()
        self.d_avatar.addWidget(Avatar(info["name"], "", 56))
        self.d_name.setText(info["name"])
        self.d_from.setText("  ·  ".join(x for x in (info.get("category", ""), info.get("market", "")) if x))
        self.stack.setCurrentIndex(2)
        for w in (self.search, self.market_box, self.btn_add, self.btn_refresh, self.add_row):
            w.hide()
        self._fill_detail()
        if pid not in self.details or meta:
            if meta:
                background(self, lambda d, error: self._described(pid, d, error), market.describe_installed, pid)
            else:
                background(self, lambda d, error: self._described(pid, d, error), market.describe_plugin, entry)

    def close_detail(self):
        self.show_tab(self.before_detail)

    def _described(self, pid, found, error):
        self.details[pid] = found if not error else {"error": error}
        if self.shown and self.shown[0] == pid:
            self._fill_detail()

    def _fill_detail(self):
        pid, entry = self.shown
        have = {p["id"]: p for p in market.installed()}
        info = entry or have.get(pid) or {}
        found = self.details.get(pid)
        usable = bool(found and any(found.get(k) for k in ("commands", "skills", "agents", "mcp", "hooks")))
        self.d_run.show_for(pid if pid in have else "")
        parts = [info.get("description", "")]
        self.d_url = (found or {}).get("url", "")
        if found is None:
            parts.append(tr("*Czytam, co zawiera plugin…*"))
        elif found.get("error"):
            parts.append(tr("**Nie udało się pobrać zawartości:** %s") % found["error"])
        else:
            for title, key, mark in ((tr("Komendy (wpisujesz w czacie)"), "commands", "/"),
                                     (tr("Umiejętności (model sięga po nie sam)"), "skills", ""),
                                     (tr("Agenci (pomocnicy, którzy tylko czytają projekt)"), "agents", "")):
                if found.get(key):
                    parts.append("### %s: %d" % (title, len(found[key])))
                    parts.append("\n".join("- **%s%s** – %s" % (mark, n, " ".join(d.split()))
                                           for n, d in found[key]))
            if found.get("mcp"):
                parts.append(tr("### Serwery MCP (narzędzia dla modelu): %d") % len(found["mcp"]))
                parts.append("\n".join("- **%s**: `%s`" % (n, c.replace("`", "'")) for n, c in found["mcp"].items()))
            if found.get("hooks"):
                parts.append("### Hooki: %d" % len(found["hooks"]))
                parts.append("\n".join("- **%s**: `%s`" % (e, c.replace("`", "'")) for e, c in found["hooks"][:10]))
            if (found.get("mcp") or found.get("hooks")) and pid not in have:
                parts.append(tr("*Po instalacji są wyłączone. Włączasz je na tej stronie.*"))
            if found.get("skipped"):
                parts.append(tr("*Grafit pomija: %s.*") % ", ".join(found["skipped"]))
            if not usable:
                parts.append(tr("**W Grafit ten plugin nic nie doda.**"))
            if found.get("readme"):
                parts.append("---\n\n" + found["readme"])
        self.d_text.show_markdown("\n\n".join(x for x in parts if x))
        self.d_link.setVisible(bool(self.d_url))
        self.d_remove.setVisible(pid in have)
        busy = self.note.get(pid) == tr("Instaluję…")
        self.d_install.setVisible(entry is not None)
        self.d_install.setText(tr("Instaluję…") if busy else tr("Zainstaluj ponownie") if pid in have else tr("Zainstaluj"))
        self.d_install.setEnabled(not busy and usable)
        self.d_note.setText("" if busy else self.note.get(pid, ""))

    def _entry(self, e: dict, have: set, small: bool = False):
        pid = market.plugin_id(e)
        card, box = hub_card(lambda: self.open_plugin(pid, e))
        self.cards[e["name"]] = card
        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(Avatar(e["name"], "", 36), 0, Qt.AlignmentFlag.AlignTop)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(NameLabel(e["name"]))
        names.addWidget(label(e["category"] or e["market"].partition("/")[0], "muted"))
        head.addLayout(names, 1)
        busy = self.note.get(pid) == tr("Instaluję…")
        b = button(tr("Instaluję…") if busy else tr("✓ Jest") if pid in have else tr("Zainstaluj"), lambda: self.install(e),
                   "chip" if pid in have else "primary", tr("Zainstaluj (ponownie)"))
        b.setEnabled(not busy)
        self.store_buttons[e["name"]] = b
        head.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
        box.addLayout(head)
        text = e["description"]
        limit = 70 if small else 170
        about = label(text if len(text) <= limit else text[:limit - 1] + "…", "muted", True)
        about.setToolTip("<qt>%s</qt>" % text.replace("<", "&lt;"))
        box.addWidget(about, 1)
        if self.note.get(pid) and not busy:
            box.addWidget(label(self.note[pid], "", True))
        if small:
            card.setFixedSize(304, 122)
        return card

    def render_store(self):
        keep = self.store_area.verticalScrollBar().value()
        needle = self.search.text().strip().casefold()
        hits = [e for e in self.entries
                if needle in (e["name"] + " " + e["description"] + " " + e["category"]).casefold()]
        if needle:                               # a name match before a word buried in a description
            hits.sort(key=lambda e: (e["name"].casefold() != needle, needle not in e["name"].casefold()))
        have = {p["id"] for p in market.installed()}
        self.store_buttons = {}
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 4, 8, 0)
        v.setSpacing(8)
        picks = [e for name in PICKS for e in self.entries if e["name"] == name]
        if picks and not needle:
            v.addWidget(label(tr("Polecane"), "section"))
            v.addWidget(strip([self._entry(e, have, True) for e in picks], 138))
        if self.entries:
            v.addWidget(label(tr("Wyniki (%d)") % len(hits) if needle else tr("Wszystkie (%d)") % len(hits), "section"))
        v.addWidget(Grid([self._entry(e, have) for e in hits[:60]]))
        if len(hits) > 60:
            v.addWidget(label(tr("Pokazuję 60 z %d. Zawęź wyszukiwanie.") % len(hits), "muted"))
        v.addStretch(1)
        self.store_area.setWidget(page)
        self.store_area.verticalScrollBar().setValue(keep)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape and self.shown is not None:
            self.close_detail()                  # Esc leaves the plugin's page first
            return
        super().keyPressEvent(e)

    def toggle(self, pid: str, on: bool):
        market.set_enabled(pid, on)
        self.win.mcp_reset()
        self.render_installed()

    def remove(self, pid: str):
        market.remove_plugin(pid)
        self.win.cfg.data.get("plugin_run", {}).pop(pid, None)
        keyring.forget(self.win.cfg, pid)
        self.win.cfg.data.get("mcp_tools", {}).pop(pid, None)
        self.win.cfg.data.get("mcp_off", {}).pop(pid, None)
        self.win.cfg.save()
        self.win.mcp_reset()
        self.note.pop(pid, None)
        self.render_installed()
        self.render_store()
        if self.shown and self.shown[0] == pid:
            self.details.pop(pid, None) if self.shown[1] is None else None
            if self.shown[1] is None:
                self.close_detail()
            else:
                self._fill_detail()

    def render_installed(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 4, 8, 0)
        self.switches = {}
        cards = []
        for p in market.installed():
            card, box = hub_card(lambda p=p: self.open_plugin(p["id"], None, p))
            self.cards[p["id"]] = card
            head = QHBoxLayout()
            head.setSpacing(10)
            head.addWidget(Avatar(p["name"], "", 36))
            names = QVBoxLayout()
            names.setSpacing(0)
            names.addWidget(NameLabel(p["name"]))
            names.addWidget(label(_parts(p), "muted"))
            head.addLayout(names, 1)
            on = self.switches[p["id"]] = Switch()
            on.setChecked(p["enabled"])
            on.setToolTip(tr("Włączony: model widzi jego komendy i umiejętności"))
            on.toggled.connect(lambda state, i=p["id"]: QTimer.singleShot(0, lambda: self.toggle(i, state)))
            head.addWidget(on)
            head.addWidget(button(tr("Usuń"), lambda i=p["id"]: self.remove(i)))
            box.addLayout(head)
            box.addWidget(label(p["description"][:200], "muted", True), 1)
            if p.get("skipped"):
                box.addWidget(label(tr("Pominięte: ") + ", ".join(p["skipped"]), "muted"))
            cards.append(card)
        if cards:
            v.addWidget(Grid(cards))
        else:
            v.addWidget(label(tr("Nie masz jeszcze pluginów z centrum. Zajrzyj do „Odkrywaj”."), "muted", True))
        root = self.win._proj_key() or None
        skills, commands = plugins.skills(root), plugins.commands(root)
        v.addWidget(label(tr("Działają teraz"), "section"))
        v.addWidget(label(tr("Komendy: %s") % (", ".join("/" + n for n in sorted(commands)) or tr("brak")), "", True))
        v.addWidget(label(tr("Umiejętności: %s") % (", ".join(sorted(skills)) or tr("brak")), "", True))
        if len(skills) > 8:
            v.addWidget(label(tr("Dużo umiejętności wydłuża prompt. Mały model może się w nich gubić, wyłącz "
                              "nieużywane."), "note", True))
        v.addStretch(1)
        self.mine.setWidget(page)


def _parts(meta: dict) -> str:
    text = tr("komendy: %d, umiejętności: %d") % (meta.get("commands", 0), meta.get("skills", 0))
    if meta.get("agents"):
        text += tr(", agenci: %d") % meta["agents"]
    if meta.get("mcp"):
        text += tr(", serwery MCP: %d") % len(meta["mcp"])
    if meta.get("hooks"):
        text += tr(", hooki")
    return text
