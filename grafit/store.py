"""The two places to get things from: models to download and the plugin centre. Both are pages of the
main window."""
import datetime
import re

from PyQt6 import sip
from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QApplication, QDialog, QFrame, QHBoxLayout, QLineEdit, QProgressBar, QStackedWidget,
                             QTextBrowser, QVBoxLayout, QWidget)

from . import market, plugins, sysinfo
from .hubparts import Avatar, Grid, background, button, hub_card, label, scroller, strip
from .modelhub import SIZE, NameLabel, Segmented, quant_of
from .rows import Combo, Switch

GIB = 1024 ** 3
SORTS = (("Najnowsze", "lastModified"), ("Popularne", "trendingScore"), ("Pobrania", "downloads"),
         ("Polubienia", "likes"))
AUTHORS = (("Polecane (Unsloth)", "unsloth"), ("Wszyscy autorzy", ""))
TASKS = {"text-generation": "Tekst", "image-text-to-text": "Obraz i tekst", "any-to-any": "Wszystko do wszystkiego"}
PICKS = ("unity", "code-review", "commit-commands", "frontend-design", "pr-review-toolkit", "skill-creator",
         "feature-dev")


def fit_note(size: int, vram: float, ram: float) -> str:
    """A rough answer to "will it run here"; `size` in bytes, memory in GiB."""
    need = size / GIB + 1.0                      # weights plus buffers and a modest context
    if vram and need <= vram:
        return "mieści się w VRAM"
    if need <= vram + ram - 6:                   # leave room for the system and an editor
        return "VRAM + RAM (wolniej)"
    return "za duży na ten komputer"


def best_choice(models: list, vram: float, ram: float) -> int:
    """The file to offer first: a good 4-bit one that fits, else the largest that fits, else the smallest."""
    fits = [i for i, m in enumerate(models) if not fit_note(m["size"], vram, ram).startswith("za duży")]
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
        return "dzisiaj"
    if days < 31:
        return "1 dzień temu" if days == 1 else "%d dni temu" % days
    return "%d mies. temu" % (days // 30) if days < 365 else "ponad rok temu"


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
    """"Odkrywaj": what is popular and new on Hugging Face, and a page for one model."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.hub = None                      # the model hub holding this panel
        self.rows, self.trending, self.files, self.cards = [], [], {}, {}
        self.row, self.readmes = None, {}    # the model whose page is open
        self.searched = False
        self.asked = None
        ram = sysinfo.ram_gb()
        self.ram = ram[1] if ram else 0.0

        self.controls = QWidget()            # sits next to the tabs of the hub
        top = QHBoxLayout(self.controls)
        top.setContentsMargins(0, 0, 0, 0)
        self.search = QLineEdit(placeholderText="Szukaj modeli na Hugging Face (Enter)", objectName="pill")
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
        self.btn_cancel = button("Przerwij", win.downloads.cancel)
        foot.addWidget(self.progress_text)
        foot.addWidget(self.bar, 1)
        foot.addWidget(self.btn_cancel)
        v.addLayout(foot)
        self.was_running = win.downloads.running
        win.downloads.watchers.append(self.sync)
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
        if sip.isdeleted(self):
            return
        d = self.win.downloads
        self.progress_text.setText(d.text)
        self.bar.setVisible(d.running)
        self.btn_cancel.setVisible(d.running)
        self.bar.setValue(int(1000 * d.done_bytes / d.total) if d.total else 0)
        if d.running != self.was_running:
            self.was_running = d.running
            if self.row:
                self._update_pick()

    # ---------- the list
    def run_search(self):
        self.searched = True
        self.status.setText("Czytam listę z Hugging Face…")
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
            self.status.setText("Nie udało się połączyć z Hugging Face: %s" % error)
            return
        self.rows = rows
        self.status.setText("" if rows else "Nic nie znaleziono.")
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
            v.addWidget(label("Na topie", "section"))
            v.addWidget(strip([self._small(row) for row in self.trending], 128))
        title = "Wyniki" if query else "%s modele%s" % (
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
        text.addWidget(label(row["repo"].partition("/")[0] + ("  ·  wymaga konta" if row.get("gated") else ""),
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

    def open_model(self, row: dict):
        repo = row["repo"]
        self.row = row
        self.status.setText("")
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 8, 0)
        v.setSpacing(10)
        line = QHBoxLayout()
        line.addWidget(button("‹  Wróć do listy", self.back))
        line.addStretch(1)
        v.addLayout(line)
        head = QHBoxLayout()
        head.setSpacing(14)
        head.addWidget(Avatar(short_name(repo), self._org(row), 60))
        text = QVBoxLayout()
        title = QHBoxLayout()
        title.addWidget(label(repo.partition("/")[2], "bigname"))
        title.addWidget(button("⧉", lambda: QApplication.clipboard().setText(repo), "iconbtn", "Kopiuj nazwę"))
        title.addWidget(button("↗", lambda: QDesktopServices.openUrl(QUrl("https://huggingface.co/" + repo)),
                               "iconbtn", "Otwórz w przeglądarce"))
        title.addStretch(1)
        text.addLayout(title)
        text.addWidget(label(repo.partition("/")[0], "muted"))
        head.addLayout(text, 1)
        v.addLayout(head)
        self.tags = QHBoxLayout()
        for tag in (TASKS.get(row.get("task"), ""), "Wizja" if row.get("task") == "image-text-to-text" else "",
                    "Myślenie" if row.get("thinks") else "", "Baza " + row["base"] if row.get("base") else "",
                    "↓ " + _short(row["downloads"]), "♡ " + _short(row["likes"])):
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
        self.vision_text = label("", "muted")
        p.addWidget(self.vision_text)
        p.addWidget(self.vision)
        self.gear = button("⚙", self._configure, "iconbtn", "Ustawienia i profile tego modelu")
        p.addWidget(self.gear)
        self.run = button("Pobierz", self._run_or_get, "primary")
        self.run.setMinimumWidth(120)
        p.addWidget(self.run)
        v.addWidget(picker)

        self.about = QTextBrowser(objectName="about")
        self.about.setFrameShape(QFrame.Shape.NoFrame)
        self.about.setOpenExternalLinks(True)
        self.about.setMinimumHeight(340)
        v.addWidget(self.about, 1)
        self.detail.setWidget(page)
        self.stack.setCurrentIndex(1)
        self._fill_files()
        if repo not in self.files:
            background(self, lambda found, error: self._listed(repo, found, error), market.model_files, repo)
        if repo in self.readmes:
            self._about(repo, self.readmes[repo], "")
        else:
            self.about.setPlainText("Czytam opis modelu…")
            background(self, lambda md, error: self._about(repo, md, error), market.readme, repo)

    def _about(self, repo, text, error):
        if not error:
            self.readmes[repo] = text
        if self.row and self.row["repo"] == repo:
            if error:
                self.about.setPlainText("Brak opisu (%s)." % error)
            else:
                self.about.setMarkdown(text)

    def _listed(self, repo, found, error):
        self.files[repo] = found if not error else {"error": error}
        if self.row and self.row["repo"] == repo:
            self._fill_files()

    def local_path(self, repo: str, model: dict) -> str:
        """Where this file already is on the computer ("" when it is not)."""
        for g in (self.hub.groups if self.hub else []):
            for variant in g["variants"]:
                if variant.get("repo") == repo and variant["name"] == model["label"]:
                    return variant["path"]
        folder = market.model_folder(self.win.cfg.data["models_dir"], repo)
        paths = [folder / f["path"].rsplit("/", 1)[-1] for f in model["files"]]
        return str(paths[0]) if all(x.is_file() for x in paths) else ""

    def _fill_files(self):
        repo = self.row["repo"]
        found = self.files.get(repo)
        self.quant.blockSignals(True)
        self.quant.clear()
        models = (found or {}).get("models", [])
        for m in models:
            self.quant.addItem("%s     %.1f GB%s" % (quant_of(m["label"]), m["size"] / GIB,
                                                     "     ● na dysku" if self.local_path(repo, m) else ""), m)
        if models:
            on_disk = next((i for i, m in enumerate(models) if self.local_path(repo, m)), None)
            self.quant.setCurrentIndex(best_choice(models, self.win.gpu_total, self.ram)
                                       if on_disk is None else on_disk)
        elif found is None:
            self.quant.addItem("Czytam listę plików…")
        else:
            self.quant.addItem(found.get("error") or "Brak plików modelu GGUF")
        self.quant.blockSignals(False)
        vision = (found or {}).get("mmproj") or []
        self.vision.setVisible(bool(vision))
        self.vision_text.setVisible(bool(vision))
        if vision:
            self.vision_text.setText("Z wizją (+%.1f GB)" % (vision[0]["size"] / GIB))
        self._update_pick()

    def _chosen(self):
        data = self.quant.currentData()
        return data if isinstance(data, dict) else None

    def _update_pick(self):
        m = self._chosen()
        path = self.local_path(self.row["repo"], m) if m else ""
        self.fit.setText(fit_note(m["size"], self.win.gpu_total, self.ram) if m else "")
        self.run.setText("▶  Uruchom" if path else "Pobierz")
        self.run.setEnabled(bool(m) and (bool(path) or not self.win.downloads.running))
        self.gear.setEnabled(bool(path))

    def _run_or_get(self):
        m = self._chosen()
        if not m:
            return
        repo = self.row["repo"]
        path = self.local_path(repo, m)
        if path:
            self.hub.choose(path)
            return
        vision = self.files[repo].get("mmproj") or []
        self.win.downloads.start(repo, m, vision[0] if vision and self.vision.isChecked() else None)

    def _configure(self):
        m = self._chosen()
        path = self.local_path(self.row["repo"], m) if m else ""
        if path:
            self.hub.choose(path, True)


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
        v.addWidget(label("Komendy „/nazwa” i umiejętności dla modelu. Instaluj tylko od autorów, którym ufasz; "
                          "hooki, serwery MCP i programy z pluginów nie są uruchamiane.", "muted", True))
        bar = QHBoxLayout()
        self.seg = Segmented(["Odkrywaj", "Zainstalowane"], lambda i: self.show_tab(1 - i))
        bar.addWidget(self.seg)
        self.search = QLineEdit(placeholderText="Szukaj pluginu, np. unity, review, commit", objectName="pill")
        self.search.textChanged.connect(lambda _: self.render_store())
        bar.addWidget(self.search, 1)
        self.market_box = Combo()
        self.market_box.addItems(self.markets())
        self.market_box.setMinimumWidth(290)
        self.market_box.activated.connect(lambda _: self.load())
        bar.addWidget(self.market_box)
        self.btn_add = button("+", self._toggle_add, "iconbtn", "Dodaj inny katalog z GitHuba")
        self.btn_refresh = button("↻", lambda: self.load(True), "iconbtn", "Wczytaj katalog od nowa")
        bar.addWidget(self.btn_add)
        bar.addWidget(self.btn_refresh)
        v.addLayout(bar)
        self.add_row = QWidget()
        add = QHBoxLayout(self.add_row)
        add.setContentsMargins(0, 0, 0, 0)
        self.new_market = QLineEdit(placeholderText="Inny katalog: właściciel/repozytorium")
        self.new_market.returnPressed.connect(self.add_market)
        add.addWidget(self.new_market, 1)
        add.addWidget(button("Dodaj katalog", self.add_market))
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
        self.stack = QStackedWidget()                # 0 installed, 1 catalog
        self.mine, self.store_area = scroller(), scroller()
        self.stack.addWidget(self.mine)
        self.stack.addWidget(self.store_area)
        v.addWidget(self.stack, 1)
        self.render_installed()
        self.show_tab(0 if market.installed() else 1)

    def markets(self) -> list:
        extra = [m for m in self.win.cfg.data.get("markets", []) if market.REPO.match(str(m))]
        return list(market.MARKETS) + [m for m in extra if m not in market.MARKETS]

    def show_tab(self, index: int):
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
            self.status.setText("Podaj katalog jako właściciel/repozytorium.")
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
        self.status.setText("Czytam katalog %s…" % name)
        self.loading.show()
        background(self, lambda entries, error: self._loaded(name, entries, error), market.catalog, name, refresh)

    def _loaded(self, name, entries, error):
        if name != self.asked_market:
            return
        self.loading.hide()
        if error:
            self.entries = []
            self.status.setText("Nie udało się wczytać katalogu: %s. Spróbuj przyciskiem ↻." % error)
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
        self.note[pid] = "Nie zainstalowano: " + error if error else "Zainstalowano: %s." % _parts(meta)
        self.render_installed()
        self.render_store()

    def _entry(self, e: dict, have: set, small: bool = False):
        pid = market.plugin_id(e)
        card, box = hub_card()
        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(Avatar(e["name"], "", 36), 0, Qt.AlignmentFlag.AlignTop)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(NameLabel(e["name"]))
        names.addWidget(label(e["category"] or e["market"].partition("/")[0], "muted"))
        head.addLayout(names, 1)
        busy = self.note.get(pid) == "Instaluję…"
        b = button("Instaluję…" if busy else "✓ Jest" if pid in have else "Zainstaluj", lambda: self.install(e),
                   "chip" if pid in have else "primary", "Zainstaluj (ponownie)")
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
            v.addWidget(label("Polecane", "section"))
            v.addWidget(strip([self._entry(e, have, True) for e in picks], 138))
        if self.entries:
            v.addWidget(label("Wyniki (%d)" % len(hits) if needle else "Wszystkie (%d)" % len(hits), "section"))
        v.addWidget(Grid([self._entry(e, have) for e in hits[:60]]))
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
        v.setContentsMargins(0, 4, 8, 0)
        self.switches = {}
        cards = []
        for p in market.installed():
            card, box = hub_card()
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
            on.setToolTip("Włączony: model widzi jego komendy i umiejętności")
            on.toggled.connect(lambda state, i=p["id"]: QTimer.singleShot(0, lambda: self.toggle(i, state)))
            head.addWidget(on)
            head.addWidget(button("Usuń", lambda i=p["id"]: self.remove(i)))
            box.addLayout(head)
            box.addWidget(label(p["description"][:200], "muted", True), 1)
            if p.get("skipped"):
                box.addWidget(label("Pominięte: " + ", ".join(p["skipped"]), "muted"))
            cards.append(card)
        if cards:
            v.addWidget(Grid(cards))
        else:
            v.addWidget(label("Nie masz jeszcze pluginów z centrum. Zajrzyj do „Odkrywaj”.", "muted", True))
        root = self.win._proj_key() or None
        skills, commands = plugins.skills(root), plugins.commands(root)
        v.addWidget(label("Działają teraz", "section"))
        v.addWidget(label("Komendy: %s" % (", ".join("/" + n for n in sorted(commands)) or "brak"), "", True))
        v.addWidget(label("Umiejętności: %s" % (", ".join(sorted(skills)) or "brak"), "", True))
        if len(skills) > 8:
            v.addWidget(label("Dużo umiejętności wydłuża prompt. Mały model może się w nich gubić, wyłącz "
                              "nieużywane.", "note", True))
        v.addStretch(1)
        self.mine.setWidget(page)


def _parts(meta: dict) -> str:
    return "komendy: %d, umiejętności: %d" % (meta.get("commands", 0), meta.get("skills", 0))
