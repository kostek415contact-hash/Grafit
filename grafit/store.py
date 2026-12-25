"""The two places to get things from: models to download and the plugin centre. Both are pages of the
main window."""
from PyQt6 import sip
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton,
                             QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from . import market, plugins, sysinfo
from .rows import Combo, Switch

GIB = 1024 ** 3
SUGGESTIONS = (("Popularne", ""), ("Do kodu", "coder"), ("Qwen", "qwen"), ("Gemma", "gemma"), ("Małe 7–9B", "9b"))


def label(text: str, name: str = "", wrap: bool = False) -> QLabel:
    w = QLabel(text, objectName=name)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setWordWrap(wrap)
    return w


def button(text: str, slot, name: str = "chip", tip: str = "") -> QPushButton:
    b = QPushButton(text, objectName=name)
    b.setToolTip(tip)
    b.clicked.connect(lambda _=False: slot())
    return b


def scroller() -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    return area


def background(owner: QWidget, then, fn, *args):
    """Run fn in a thread; `then(result, error)` only if the page asking is still there."""
    task = market.Task(fn, *args)
    task.done.connect(lambda result, error: None if sip.isdeleted(owner) else then(result, error))
    task.start()


def card() -> tuple:
    frame = QFrame(objectName="moncard")
    v = QVBoxLayout(frame)
    v.setContentsMargins(14, 10, 14, 10)
    v.setSpacing(4)
    return frame, v


def fit_note(size: int, vram: float, ram: float) -> str:
    """A rough answer to "will it run here"; `size` in bytes, memory in GiB."""
    need = size / GIB + 1.0                      # weights plus buffers and a modest context
    if vram and need <= vram:
        return "mieści się w VRAM"
    if need <= vram + ram - 6:                   # leave room for the system and an editor
        return "VRAM + RAM (wolniej)"
    return "za duży na ten komputer"


class Downloads:
    """The one running model download. It belongs to the window, so it survives closing the page."""

    def __init__(self, win):
        self.win = win
        self.job = None
        self.text, self.done_bytes, self.total = "", 0, 0
        self.watchers = []

    @property
    def running(self) -> bool:
        return self.job is not None

    def start(self, repo: str, chosen: dict, vision: dict = None):
        if self.running:
            return
        files = chosen["files"] + (vision["files"] if vision else [])
        folder = market.model_folder(self.win.cfg.data["models_dir"], repo)
        self.job = market.Download(repo, files, folder)
        self.name = chosen["label"]
        self.done_bytes, self.total = 0, self.job.total
        self.text = "Pobieram %s…" % self.name
        self.job.progress.connect(self._progress)
        self.job.done.connect(self._done)
        self.job.start()
        self._tell()

    def cancel(self):
        if self.job:
            self.job.stop.set()
            self.text = "Przerywam…"
            self._tell()

    def shutdown(self):
        if self.job:
            self.job.stop.set()
            self.job.wait(5000)

    def _progress(self, done, total):
        self.done_bytes, self.total = done, total
        self.text = "Pobieram %s: %.1f z %.1f GB" % (self.name, done / GIB, total / GIB)
        self._tell()

    def _done(self, path: str, error: str):
        job, self.job = self.job, None
        job.wait(3000)
        if path:
            self.text = "Pobrano %s. Jest na liście „Wybierz model”." % self.name
            self.win._notify(self.text)
        else:
            self.text = ("Nie pobrano: %s" % error) if error else \
                "Przerwano. „Pobierz” dokończy od tego samego miejsca."
        self.win.lbl_stats.setText(self.text)
        self._tell()

    def _tell(self):
        for watcher in list(self.watchers):
            watcher()


class DownloadPanel(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.rows, self.files, self.open_repo = [], {}, ""
        self.searched = False
        self.ram = sysinfo.ram_gb()
        self.ram = self.ram[1] if isinstance(self.ram, tuple) else float(self.ram or 0)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 8, 0, 0)
        top = QHBoxLayout()
        self.search = QLineEdit(placeholderText="Szukaj modeli GGUF na Hugging Face (Enter)")
        self.search.returnPressed.connect(self.run_search)
        top.addWidget(self.search, 1)
        self.sort = Combo()
        self.sort.setMinimumWidth(230)
        for text, value in (("Najczęściej pobierane", "downloads"), ("Najbardziej lubiane", "likes"),
                            ("Ostatnio zmienione", "lastModified")):
            self.sort.addItem(text, value)
        self.sort.activated.connect(lambda _: self.run_search())
        top.addWidget(self.sort)
        v.addLayout(top)
        chips = QHBoxLayout()
        for text, query in SUGGESTIONS:
            chips.addWidget(button(text, lambda q=query: (self.search.setText(q), self.run_search()), "view"))
        chips.addStretch(1)
        v.addLayout(chips)
        self.status = label("", "muted", True)
        v.addWidget(self.status)
        self.area = scroller()
        v.addWidget(self.area, 1)
        foot = QHBoxLayout()
        self.progress_text = label("", "muted")
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.btn_cancel = button("Przerwij", win.downloads.cancel)
        foot.addWidget(self.progress_text)
        foot.addWidget(self.bar, 1)
        foot.addWidget(self.btn_cancel)
        v.addLayout(foot)
        win.downloads.watchers.append(self.sync)
        self.destroyed.connect(lambda _=None, w=win.downloads.watchers, f=self.sync: f in w and w.remove(f))
        self.sync()

    def showEvent(self, e):
        super().showEvent(e)
        if not self.searched:
            self.searched = True
            QTimer.singleShot(0, self.run_search)

    def stop(self):
        if self.sync in self.win.downloads.watchers:
            self.win.downloads.watchers.remove(self.sync)

    def sync(self):
        d = self.win.downloads
        self.progress_text.setText(d.text)
        self.bar.setVisible(d.running)
        self.btn_cancel.setVisible(d.running)
        self.bar.setValue(int(1000 * d.done_bytes / d.total) if d.total else 0)
        for b in self.area.findChildren(QPushButton, "primary"):
            b.setEnabled(not d.running)

    # ---------- search
    def run_search(self):
        self.searched = True
        self.status.setText("Szukam…")
        self.open_repo = ""
        query = self.search.text().strip()
        self.asked = (query, self.sort.currentData())
        asked = self.asked
        background(self, lambda rows, error: self._found(rows, error, asked), market.search_models, *asked)

    def _found(self, rows, error, asked):
        if asked != self.asked:
            return
        if error:
            self.status.setText("Nie udało się połączyć z Hugging Face: %s" % error)
            return
        self.rows = rows
        self.status.setText("" if rows else "Nic nie znaleziono.")
        self.render()

    def toggle(self, repo: str):
        self.open_repo = "" if self.open_repo == repo else repo
        self.render()
        if self.open_repo and repo not in self.files:
            background(self, lambda found, error: self._listed(repo, found, error), market.model_files, repo)

    def _listed(self, repo, found, error):
        self.files[repo] = found if not error else {"error": error}
        if error:
            self.status.setText("Nie udało się pobrać listy plików: %s" % error)
        self.render()

    def render(self):
        keep = self.area.verticalScrollBar().value()
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 8, 0)
        for row in self.rows:
            v.addWidget(self._repo(row))
        v.addStretch(1)
        self.area.setWidget(page)
        self.area.verticalScrollBar().setValue(keep)
        self.sync()

    def _repo(self, row: dict) -> QFrame:
        frame, v = card()
        repo = row["repo"]
        owner, _, name = repo.partition("/")
        head = QHBoxLayout()
        opened = repo == self.open_repo
        title = button("%s  %s" % ("▾" if opened else "▸", name), lambda: self.toggle(repo), "nav")
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(label("%s · pobrań %s · ♥ %d" % (owner, _short(row["downloads"]), row["likes"]), "muted"))
        v.addLayout(head)
        if not opened:
            return frame
        found = self.files.get(repo)
        if found is None:
            v.addWidget(label("Czytam listę plików…", "muted"))
            return frame
        if "error" in found:
            v.addWidget(label(found["error"], "muted", True))
            return frame
        vision = found["mmproj"][0] if found["mmproj"] else None
        frame.vision = None
        if vision:
            line = QHBoxLayout()
            frame.vision = Switch()
            frame.vision.setChecked(False)
            line.addWidget(frame.vision)
            line.addWidget(label("Z wizją (obrazy), +%.1f GB" % (vision["size"] / GIB), "muted"))
            line.addStretch(1)
            v.addLayout(line)
        vram = self.win.gpu_total or 0.0
        folder = market.model_folder(self.win.cfg.data["models_dir"], repo)
        for m in found["models"]:
            line = QHBoxLayout()
            line.addWidget(label(m["label"]))
            line.addStretch(1)
            line.addWidget(label(fit_note(m["size"], vram, self.ram), "muted"))
            size = label("%.1f GB" % (m["size"] / GIB))
            size.setFixedWidth(70)
            size.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            line.addWidget(size)
            have = all((folder / f["path"].rsplit("/", 1)[-1]).is_file() for f in m["files"])
            get = button("Pobrane" if have else "Pobierz",
                         lambda m=m, sw=frame.vision: self.win.downloads.start(
                             repo, m, vision if sw is not None and sw.isChecked() else None),
                         "chip" if have else "primary")
            get.setEnabled(not have and not self.win.downloads.running)
            line.addWidget(get)
            v.addLayout(line)
        if not found["models"]:
            v.addWidget(label("W tym repozytorium nie ma plików modelu GGUF.", "muted"))
        return frame


def _short(n: int) -> str:
    return "%.1f mln" % (n / 1e6) if n >= 1e6 else "%d tys." % (n // 1000) if n >= 1000 else str(n)


class PluginPage(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.entries, self.note = [], {}
        self.asked_market = ""
        v = QVBoxLayout(self)
        tabs = QHBoxLayout()
        self.stack = QStackedWidget()
        self.tabs = []
        for i, text in enumerate(("Zainstalowane", "Do pobrania")):
            b = button(text, lambda n=i: self.show_tab(n), "view")
            b.setCheckable(True)
            tabs.addWidget(b)
            self.tabs.append(b)
        tabs.addStretch(1)
        v.addLayout(tabs)
        v.addWidget(label("Plugin to komendy „/nazwa” i umiejętności (instrukcje dla modelu). Instaluj tylko od "
                          "autorów, którym ufasz. Hooki, serwery MCP i programy z pluginów nie są uruchamiane.",
                          "muted", True))
        v.addWidget(self.stack, 1)

        self.mine = scroller()
        self.stack.addWidget(self.mine)

        store = QWidget()
        s = QVBoxLayout(store)
        s.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        self.market_box = Combo()
        self.market_box.addItems(self.markets())
        self.market_box.setMinimumWidth(290)
        self.market_box.activated.connect(lambda _: self.load())
        top.addWidget(self.market_box)
        self.search = QLineEdit(placeholderText="Szukaj pluginu, np. unity, review, commit")
        self.search.textChanged.connect(lambda _: self.render_store())
        top.addWidget(self.search, 1)
        top.addWidget(button("Odśwież", lambda: self.load(True)))
        s.addLayout(top)
        add = QHBoxLayout()
        self.new_market = QLineEdit(placeholderText="Inny katalog z GitHuba: właściciel/repozytorium")
        self.new_market.returnPressed.connect(self.add_market)
        add.addWidget(self.new_market, 1)
        add.addWidget(button("Dodaj katalog", self.add_market))
        s.addLayout(add)
        self.status = label("", "muted", True)
        s.addWidget(self.status)
        self.store_area = scroller()
        s.addWidget(self.store_area, 1)
        self.stack.addWidget(store)
        self.render_installed()
        self.show_tab(0 if market.installed() else 1)

    def markets(self) -> list:
        extra = [m for m in self.win.cfg.data.get("markets", []) if market.REPO.match(str(m))]
        return list(market.MARKETS) + [m for m in extra if m not in market.MARKETS]

    def show_tab(self, index: int):
        self.stack.setCurrentIndex(index)
        for i, b in enumerate(self.tabs):
            b.setChecked(i == index)
        if index == 1 and not self.asked_market:
            QTimer.singleShot(0, self.load)

    def add_market(self):
        name = self.new_market.text().strip().removeprefix("https://github.com/").strip("/").removesuffix(".git")
        if not market.REPO.match(name):
            self.status.setText("Podaj katalog jako właściciel/repozytorium.")
            return
        if name not in self.markets():
            self.win.cfg.data.setdefault("markets", []).append(name)
            self.win.cfg.save()
            self.market_box.addItem(name)
        self.new_market.clear()
        self.market_box.setCurrentText(name)
        self.load()

    def load(self, refresh: bool = False):
        name = self.asked_market = self.market_box.currentText()
        self.status.setText("Czytam katalog %s…" % name)
        background(self, lambda entries, error: self._loaded(name, entries, error), market.catalog, name, refresh)

    def _loaded(self, name, entries, error):
        if name != self.asked_market:
            return
        if error:
            self.entries = []
            self.status.setText("Nie udało się wczytać katalogu: %s" % error)
        else:
            self.entries = entries
            self.status.setText("")
        self.render_store()

    def install(self, entry: dict):
        pid = market.plugin_id(entry)
        self.note[pid] = "Instaluję…"
        self.render_store()
        background(self, lambda meta, error: self._installed(pid, meta, error), market.install_plugin, entry)

    def _installed(self, pid, meta, error):
        if error:
            self.note[pid] = "Nie zainstalowano: " + error
        else:
            self.note[pid] = "Zainstalowano: %s." % _parts(meta)
        self.render_installed()
        self.render_store()

    def render_store(self):
        keep = self.store_area.verticalScrollBar().value()
        needle = self.search.text().strip().casefold()
        hits = [e for e in self.entries
                if needle in (e["name"] + " " + e["description"] + " " + e["category"]).casefold()]
        if needle:                               # a name match before a word buried in a description
            hits.sort(key=lambda e: (e["name"].casefold() != needle, needle not in e["name"].casefold()))
        have = {p["id"] for p in market.installed()}
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 8, 0)
        self.store_buttons = {}
        for e in hits[:60]:
            pid = market.plugin_id(e)
            frame, box = card()
            head = QHBoxLayout()
            head.addWidget(label(e["name"], "rowtitle"))
            head.addWidget(label(e["category"], "muted"))
            head.addStretch(1)
            b = button("Zainstaluj ponownie" if pid in have else "Zainstaluj", lambda e=e: self.install(e),
                       "chip" if pid in have else "primary")
            b.setEnabled(self.note.get(pid) != "Instaluję…")
            self.store_buttons[e["name"]] = b
            head.addWidget(b)
            box.addLayout(head)
            text = e["description"]
            box.addWidget(label(text if len(text) <= 220 else text[:217] + "…", "muted", True))
            if self.note.get(pid):
                box.addWidget(label(self.note[pid], "", True))
            v.addWidget(frame)
        if len(hits) > 60:
            v.addWidget(label("Pokazuję 60 z %d. Zawęź wyszukiwanie." % len(hits), "muted"))
        v.addStretch(1)
        self.store_area.setWidget(page)
        self.store_area.verticalScrollBar().setValue(keep)

    def toggle(self, pid: str, on: bool):
        market.set_enabled(pid, on)
        self.render_installed()

    def remove(self, pid: str):
        market.remove_plugin(pid)
        self.note.pop(pid, None)
        self.render_installed()
        self.render_store()

    def render_installed(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 8, 0)
        self.switches = {}
        for p in market.installed():
            frame, box = card()
            head = QHBoxLayout()
            head.addWidget(label(p["name"], "rowtitle"))
            head.addWidget(label(_parts(p), "muted"))
            head.addStretch(1)
            on = self.switches[p["id"]] = Switch()
            on.setChecked(p["enabled"])
            on.setToolTip("Włączony: model widzi jego komendy i umiejętności")
            on.toggled.connect(lambda state, i=p["id"]: QTimer.singleShot(0, lambda: self.toggle(i, state)))
            head.addWidget(on)
            head.addWidget(button("Usuń", lambda i=p["id"]: self.remove(i)))
            box.addLayout(head)
            box.addWidget(label(p["description"][:220], "muted", True))
            if p.get("skipped"):
                box.addWidget(label("Pominięte: " + ", ".join(p["skipped"]), "muted"))
            v.addWidget(frame)
        if not self.switches:
            v.addWidget(label("Nie masz jeszcze pluginów z centrum. Zajrzyj do „Do pobrania”.", "muted", True))
        root = self.win._proj_key() or None
        skills, commands = plugins.skills(root), plugins.commands(root)
        v.addWidget(label("DZIAŁAJĄ TERAZ", "group"))
        v.addWidget(label("Komendy: %s" % (", ".join("/" + n for n in sorted(commands)) or "brak"), "", True))
        v.addWidget(label("Umiejętności: %s" % (", ".join(sorted(skills)) or "brak"), "", True))
        if len(skills) > 8:
            v.addWidget(label("Dużo umiejętności wydłuża prompt. Mały model może się w nich gubić, wyłącz "
                              "nieużywane.", "note", True))
        v.addStretch(1)
        self.mine.setWidget(page)


def _parts(meta: dict) -> str:
    return "komendy: %d, umiejętności: %d" % (meta.get("commands", 0), meta.get("skills", 0))
