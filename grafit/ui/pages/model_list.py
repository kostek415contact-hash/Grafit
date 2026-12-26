"""Model Hub list: searching Hugging Face. The page of one model is in model_detail.py."""
from PyQt6 import sip
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QHBoxLayout, QLineEdit, QProgressBar, QStackedWidget, QVBoxLayout, QWidget

from ...core.i18n import tr
from ...extensions import model_download, model_search
from ...system import sysinfo
from ..hubparts import Avatar, Grid, background, button, hub_card, label, scroller, strip
from ..modelcards import NameLabel
from ..rows import Combo
from .model_detail import ModelDetail
from .model_text import TASKS, ago, short_count, short_name, size_tag


SORTS = ((tr("Najnowsze"), "lastModified"), (tr("Popularne"), "trendingScore"), (tr("Pobrania"), "downloads"),
         (tr("Polubienia"), "likes"))


AUTHORS = ((tr("Polecane (Unsloth)"), "unsloth"), (tr("Wszyscy autorzy"), ""))


class DownloadPanel(ModelDetail, QWidget):
    """"Odkrywaj": what is popular and new on Hugging Face, and a page for one model."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.hub = None                      # the model hub holding this panel
        self.rows, self.trending, self.files, self.cards = [], [], {}, {}
        self.row, self.readmes = None, {}    # the model whose page is open
        self.searched = False
        self.asked = None
        self.list_files = model_download.model_files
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
                   model_search.search_models, query, sort, 60, author)
        if not query and not self.trending:
            background(self, self._trends, model_search.search_models, "", "trendingScore", 30, "")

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
        foot.addWidget(label("↓ %s   ♡ %s" % (short_count(row["downloads"]), short_count(row["likes"])), "muted"))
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
        meta.addWidget(label("↓ " + short_count(row["downloads"]), "tag"))
        meta.addWidget(label("♡ " + short_count(row["likes"]), "tag"))
        meta.addStretch(1)
        text.addLayout(meta)
        h.addLayout(text, 1)
        v.addLayout(h)
        return card
