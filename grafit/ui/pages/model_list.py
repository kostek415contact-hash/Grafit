"""Model Hub list: searching Hugging Face, a model's page and its files."""
import datetime
import re
from pathlib import Path

from PyQt6 import sip
from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLineEdit, QProgressBar, QStackedWidget, QVBoxLayout, QWidget)

from ...llm import discovery
from ...extensions import market
from ...system import sysinfo
from ..hubparts import Avatar, Grid, Readme, background, button, hub_card, label, scroller, strip
from ..modelhub import SIZE, NameLabel, quant_of
from ..rows import Combo, Switch
from ...core.i18n import tr
from ...extensions.downloads import GIB




SORTS = ((tr("Najnowsze"), "lastModified"), (tr("Popularne"), "trendingScore"), (tr("Pobrania"), "downloads"),
         (tr("Polubienia"), "likes"))


AUTHORS = ((tr("Polecane (Unsloth)"), "unsloth"), (tr("Wszyscy autorzy"), ""))


TASKS = {"text-generation": tr("Tekst"), "image-text-to-text": tr("Obraz i tekst"), "any-to-any": tr("Wszystko do wszystkiego")}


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
