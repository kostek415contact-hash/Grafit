"""The model page: downloaded models as cards, favourites first."""
import re
import zlib
from pathlib import Path

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import (QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                             QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)

from ..llm.discovery import find_mmproj
from ..core.i18n import tr
from .icons import icon

QUANT = re.compile(r"(?i)(?:^|[-_.])((?:UD-)?(?:IQ\d\w*|Q\d\w*|BF16|F16|F32))(?=$|[-.])")
SIZE = re.compile(r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?[BM])(?![A-Za-z0-9])", re.I)
AVATARS = ("#4a6d94", "#5d7f68", "#86695a", "#6e628c", "#7d5f6e", "#5b7a80")


def quant_of(name: str) -> str:
    m = QUANT.search(name)
    return m.group(1) if m else name


def group(rows: list) -> list:
    """One entry per model: the quantizations of one repository share a card."""
    out = {}
    for m in rows:
        if m["kind"] != "model":
            continue
        repo = m.get("repo") or ""
        key = repo or m["path"]
        if key not in out:
            if repo:
                publisher, _, name = repo.rpartition("/")
            else:
                publisher, name = Path(m["path"]).parent.name, m["name"]
            size = SIZE.search(name)
            out[key] = {"key": key, "name": name, "publisher": publisher,
                        "label": size.group(1).upper() if size else "", "variants": []}
        out[key]["variants"].append(m)
    for g in out.values():
        g["bytes"] = sum(v["size"] for v in g["variants"])
    return sorted(out.values(), key=lambda g: g["name"].lower())


class NameLabel(QLabel):
    """A long name ends with … instead of widening the card."""

    def __init__(self, text: str):
        super().__init__(objectName="modelname")
        self.full = text
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setText(text)

    def minimumSizeHint(self):
        return QSize(60, super().minimumSizeHint().height())

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.full) + 6, super().sizeHint().height())

    def resizeEvent(self, e):
        self.setText(self.fontMetrics().elidedText(self.full, Qt.TextElideMode.ElideRight, self.width() - 2))
        super().resizeEvent(e)


class Card(QFrame):
    clicked = pyqtSignal()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()


def _label(text, name="", tip=""):
    w = QLabel(text, objectName=name)
    w.setTextFormat(Qt.TextFormat.PlainText)
    if tip:
        w.setToolTip(tip)
    return w


class Segmented(QFrame):
    """"Odkrywaj | Na tym komputerze": one pill, one part chosen."""

    def __init__(self, texts: list, chosen):
        super().__init__(objectName="seg")
        h = QHBoxLayout(self)
        h.setContentsMargins(3, 3, 3, 3)
        h.setSpacing(2)
        self.buttons = []
        for i, text in enumerate(texts):
            b = QPushButton(text, objectName="seg", checkable=True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, n=i: chosen(n))
            h.addWidget(b)
            self.buttons.append(b)

    def set_current(self, index: int):
        for i, b in enumerate(self.buttons):
            b.setChecked(i == index)


class ConfirmBar(QFrame):
    """"Delete this?" inside the page, not in a window of its own."""

    def __init__(self):
        super().__init__(objectName="modelcard")
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 8, 10, 8)
        self.text = _label("")
        self.text.setWordWrap(True)
        h.addWidget(self.text, 1)
        self.yes = QPushButton(tr("Usuń"), objectName="danger")
        self.no = QPushButton(tr("Anuluj"))
        for b in (self.yes, self.no):
            b.setAutoDefault(False)
            h.addWidget(b)
        self.action = None
        self.yes.clicked.connect(self._do)
        self.no.clicked.connect(self.hide)
        self.hide()

    def ask(self, text: str, action):
        self.text.setText(text)
        self.action = action
        self.show()

    def _do(self):
        action, self.action = self.action, None
        self.hide()
        if action:
            action()


class ModelHub(QDialog):
    """Models: what can be downloaded ("Odkrywaj") and what is on this computer."""

    def __init__(self, rows: list, cfg, current: str = "", parent=None, download=None, resources: list = (),
                 on_delete=None):
        super().__init__(parent)
        self.cfg, self.current = cfg, current
        self.groups = group(rows)
        self.selected, self.configure = None, False
        self.on_delete = on_delete           # path -> error text or ""
        self.on_settings = None              # set by the window: settings open here, not over the chat
        self.settings_frame = None
        outer = QVBoxLayout(self)
        outer.setSpacing(8)
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addWidget(_label(tr("Modele do czatu i kodu. Modele do obrazów pobierzesz na stronie Obrazy."), "muted"))
        head.addLayout(titles)
        head.addStretch(1)
        self.count = _label(tr("%d na dysku") % len(self.groups), "tag")
        head.addWidget(self.count)
        for text in resources:
            head.addWidget(_label(text, "tag"))
        outer.addLayout(head)
        bar = QHBoxLayout()
        self.seg = Segmented([tr("Odkrywaj"), tr("Na tym komputerze")], lambda i: self.show_tab(1 - i))
        bar.addWidget(self.seg)
        self.stack = QStackedWidget()                # 0 on this computer, 1 discover
        local = QWidget()
        self.stack.addWidget(local)
        self.download = download
        if download is not None:
            download.hub = self
            self.stack.addWidget(download)
            bar.addWidget(download.controls, 1)
        else:
            self.seg.hide()
            bar.addStretch(1)
        self.bar = QWidget()
        bar.setContentsMargins(0, 0, 0, 0)
        self.bar.setLayout(bar)
        self.seg.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        bar.setAlignment(Qt.AlignmentFlag.AlignLeft)
        outer.addWidget(self.bar)
        outer.addWidget(self.stack, 1)
        v = QVBoxLayout(local)
        v.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        head.addStretch(1)
        self.toggles = []
        for columns, text, tip in ((2, "▦", tr("Dwie kolumny")), (1, "☰", tr("Lista"))):
            b = QPushButton(text, objectName="view", checkable=True)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, c=columns: self.set_columns(c))
            head.addWidget(b)
            self.toggles.append((columns, b))
        v.addLayout(head)
        self.confirm = ConfirmBar()
        v.addWidget(self.confirm)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QFrame.Shape.NoFrame)
        v.addWidget(self.area, 1)
        self.set_columns(cfg.data.get("model_columns", 2), save=False)
        self.show_tab(1 if download is not None and cfg.data.get("hub_tab", 1) else 0, save=False)

    def show_tab(self, index: int, save: bool = True):
        self.stack.setCurrentIndex(index)
        self.seg.set_current(1 - index)
        if self.download is not None:
            self.download.controls.setVisible(index == 1)
        if save:
            self.cfg.data["hub_tab"] = index
            self.cfg.save()

    def open_model(self, group_: dict):
        """The model's page (description, versions), from a card of this computer."""
        self.show_tab(1, save=False)
        self.download.open_local(group_)

    def configure_model(self, path: str):
        if self.on_settings is None:
            self.choose(path, True)
        else:
            self.on_settings(self, path)

    def show_settings(self, view: QWidget):
        self.close_settings()
        self.before_settings = self.stack.currentIndex()
        frame = self.settings_frame = QWidget()
        h = QHBoxLayout(frame)
        h.setContentsMargins(0, 0, 0, 0)
        card = QFrame(objectName="mpanel")
        card.setMaximumWidth(860)
        inner = QVBoxLayout(card)
        inner.setContentsMargins(5, 5, 5, 5)
        inner.addWidget(view)
        h.addStretch(1)
        h.addWidget(card, 100)
        h.addStretch(1)
        view.finished.connect(lambda _=0: self.close_settings())
        self.stack.addWidget(frame)
        self.stack.setCurrentWidget(frame)
        self.bar.hide()

    def close_settings(self):
        frame, self.settings_frame = self.settings_frame, None
        if frame is None:
            return
        self.stack.setCurrentIndex(self.before_settings)
        self.stack.removeWidget(frame)
        frame.deleteLater()
        self.bar.show()

    def keyPressEvent(self, e):
        d = self.download
        if e.key() == Qt.Key.Key_Escape and d is not None and self.stack.currentIndex() == 1 and d.row:
            d.back()                                 # Esc leaves the model's page first
            return
        super().keyPressEvent(e)

    def stop(self):
        if self.download is not None:
            self.download.stop()

    def set_columns(self, columns: int, save: bool = True):
        self.columns = 1 if columns == 1 else 2
        for c, b in self.toggles:
            b.setChecked(c == self.columns)
        if save:
            self.cfg.data["model_columns"] = self.columns
            self.cfg.save()
        self.render_cards()

    def toggle_favorite(self, key: str):
        fav = self.cfg.data.setdefault("favorites", [])
        fav.remove(key) if key in fav else fav.append(key)
        self.cfg.save()
        self.render_cards()

    def render_cards(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 8, 8, 0)
        fav = set(self.cfg.data.get("favorites", []))
        self.cards = []
        for title, items in ((tr("☆  ULUBIONE"), [g for g in self.groups if g["key"] in fav]),
                             (tr("WSZYSTKIE MODELE"), [g for g in self.groups if g["key"] not in fav])):
            if not items:
                continue
            v.addWidget(_label(title, "group"))
            grid = QGridLayout()
            grid.setSpacing(8)
            for c in range(self.columns):
                grid.setColumnStretch(c, 1)
            for i, g in enumerate(items):
                grid.addWidget(self._card(g, g["key"] in fav), i // self.columns, i % self.columns)
            v.addLayout(grid)
        if not self.groups:
            empty = _label(tr("Nie masz jeszcze modeli GGUF. Pobierz któryś w zakładce „Odkrywaj”."), "muted")
            empty.setWordWrap(True)
            v.addWidget(empty)
        v.addStretch(1)
        self.area.setWidget(page)

    def _card(self, g: dict, favorite: bool) -> Card:
        variants = g["variants"]
        index = next((i for i, m in enumerate(variants) if m["path"] == self.current), -1)
        card = Card(objectName="modelcard")
        card.setProperty("active", index >= 0)
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.key = g["key"]
        h = QHBoxLayout(card)
        h.setContentsMargins(12, 10, 10, 10)
        h.setSpacing(10)
        avatar = _label((g["name"][:1] or "?").upper(), "avatar")
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar.setFixedSize(32, 32)
        avatar.setStyleSheet("background: %s;" % AVATARS[zlib.crc32(g["publisher"].encode()
                             + g["name"][:4].encode()) % len(AVATARS)])
        h.addWidget(avatar)
        text = QVBoxLayout()
        text.setSpacing(2)
        top = QHBoxLayout()
        name = NameLabel(re.sub(r"(?i)-GGUF$", "", g["name"]))     # the badge already says GGUF
        name.setToolTip("%s\n%s" % (g["name"], variants[0]["path"]))
        top.addWidget(name)
        if any((m.get("info") or {}).get("tools") for m in variants):
            top.addWidget(_label("●", "dot_tools", tr("Obsługuje narzędzia")))
        if any(find_mmproj(m["path"]) for m in variants):
            top.addWidget(_label("●", "dot_vision", tr("Ma projektor wizji (mmproj)")))
        top.addStretch(0)
        text.addLayout(top)
        below = QHBoxLayout()
        below.addWidget(_label(g["publisher"], "muted"))
        card.quant = None
        if len(variants) > 1:
            card.quant = QComboBox(objectName="chip")
            for m in variants:
                card.quant.addItem(quant_of(m["name"]), m["path"])
            card.quant.setCurrentIndex(max(0, index))
            below.addWidget(card.quant)
        below.addStretch(1)
        text.addLayout(below)
        h.addLayout(text, 1)
        for text_ in ("GGUF", g["label"]):
            if text_:
                badge = _label(text_, "badge")
                badge.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
                h.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)
        size = _label("%.1f GB" % (g["bytes"] / 1024 ** 3), "muted", tr("Miejsce na dysku"))
        size.setFixedWidth(64)
        size.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        h.addWidget(size)

        def path():
            return card.quant.currentData() if card.quant else variants[0]["path"]
        card.star = QPushButton("★" if favorite else "☆", objectName="iconbtn")
        card.star.setToolTip(tr("Usuń z ulubionych") if favorite else tr("Dodaj do ulubionych"))
        card.star.clicked.connect(lambda: self.toggle_favorite(g["key"]))
        card.gear = QPushButton("⚙", objectName="iconbtn")
        card.gear.setToolTip(tr("Ustawienia tego modelu"))
        card.gear.clicked.connect(lambda: self.configure_model(path()))
        card.play = QPushButton("▶", objectName="iconbtn")
        card.play.setToolTip(tr("Uruchom ten model"))
        card.play.clicked.connect(lambda: self.choose(path()))
        h.addWidget(card.play)
        h.addWidget(card.star)
        h.addWidget(card.gear)
        card.trash = None
        if self.on_delete is not None:
            card.trash = QPushButton("", objectName="iconbtn")
            card.trash.setIcon(icon("trash", "#9a9a9a", 14))
            card.trash.setToolTip(tr("Usuń z dysku"))
            card.trash.clicked.connect(lambda: self.ask_delete(path()))
            h.addWidget(card.trash)
        repo = variants[0].get("repo")
        if self.download is not None and repo:       # the card opens the description, ▶ runs
            card.clicked.connect(lambda: self.open_model(g))
        else:
            card.clicked.connect(lambda: self.choose(path()))
        self.cards.append(card)
        return card

    def ask_delete(self, path: str):
        model = next(m for g in self.groups for m in g["variants"] if m["path"] == path)
        self.confirm.ask(tr("Usunąć %s z dysku (%.1f GB)? Tego nie da się cofnąć.")
                         % (model["name"], model["size"] / 1024 ** 3), lambda: self.delete(path))

    def delete(self, path: str):
        error = self.on_delete(path)
        if error:
            self.confirm.ask(tr("Nie usunąłem: %s") % error, None)
            return
        rows = [m for g in self.groups for m in g["variants"] if m["path"] != path]
        self.groups = group(rows)
        self.count.setText(tr("%d na dysku") % len(self.groups))
        self.render_cards()

    def choose(self, path: str, configure: bool = False):
        self.selected, self.configure = path, configure
        self.accept()
