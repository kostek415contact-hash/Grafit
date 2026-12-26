"""The model panel under the message field: pick a model with its profile, or open that model's settings.
It is a child of the main window, not a window of its own."""
import re
import zlib

from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QScrollArea,
                             QStackedWidget, QVBoxLayout, QWidget)

from ..llm import server as srv
from .pages.model_settings import ModelSettingsDialog
from .modelcards import AVATARS, Card, NameLabel, group, quant_of
from ..core.i18n import tr

WIDTH = 660
LIST_HEIGHT, SETTINGS_HEIGHT = 460, 900


class ModelPanel(QFrame):
    def __init__(self, win):
        super().__init__(win, objectName="mpanel")
        self.win = win
        self.rows, self.cards = [], []
        self.settings = None                 # the open settings view, if any
        self.anchor = None
        v = QVBoxLayout(self)
        v.setContentsMargins(5, 5, 5, 5)
        self.stack = QStackedWidget()
        v.addWidget(self.stack)

        page = QWidget()
        p = QVBoxLayout(page)
        p.setContentsMargins(12, 12, 12, 10)
        p.setSpacing(8)
        self.search = QLineEdit(placeholderText=tr("Szukaj modeli na tym komputerze"))
        self.search.textChanged.connect(lambda _: self.render())
        p.addWidget(self.search)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QFrame.Shape.NoFrame)
        p.addWidget(self.area, 1)
        foot = QHBoxLayout()
        self.btn_hub = QPushButton(tr("Centrum modeli"), objectName="chip")
        self.btn_hub.clicked.connect(lambda _=False: (self.close_panel(), win.models.open_library()))
        self.btn_reload = QPushButton(tr("Wczytaj ponownie"), objectName="chip")
        self.btn_reload.clicked.connect(lambda _=False: self._run(
            lambda: win.models.load_model(win.switches.profile().get("model_path", ""), reload=True)))
        self.btn_unload = QPushButton(tr("Zwolnij z pamięci"), objectName="chip")
        self.btn_unload.clicked.connect(lambda _=False: self._run(win.serving.toggle_server))
        foot.addWidget(self.btn_hub)
        foot.addStretch(1)
        foot.addWidget(self.btn_reload)
        foot.addWidget(self.btn_unload)
        p.addLayout(foot)
        self.stack.addWidget(page)
        self.hide()

    def _run(self, action):
        self.close_panel()
        action()

    # ---------- opening and closing
    def open_list(self, rows: list, anchor: QWidget):
        self.rows, self.anchor = rows, anchor
        self._drop_settings()
        self.search.clear()
        self.render()
        self._show()
        self.search.setFocus()

    def show_settings(self, path: str, anchor: QWidget, measured=None):
        self.anchor = anchor
        self._drop_settings()
        d = ModelSettingsDialog(self.win.cfg, self, measured, path)
        d.setWindowFlags(Qt.WindowType.Widget)
        for b in d.findChildren(QPushButton):
            b.setAutoDefault(False)
        d.applied.connect(lambda mode, d=d: self.win.pages.apply_model_settings(d, mode))
        d.finished.connect(lambda _=0, d=d: self._back(d))
        self.settings = d
        self.stack.addWidget(d)
        self.stack.setCurrentWidget(d)
        self._show()
        d.setFocus()

    def _back(self, d):
        if d is self.settings:
            self._drop_settings()
            self.open_list(self.rows or self.win.models.model_files(), self.anchor)

    def _drop_settings(self):
        d, self.settings = self.settings, None
        self.stack.setCurrentIndex(0)
        if d is not None:
            self.stack.removeWidget(d)
            d.deleteLater()

    def _show(self):
        if not self.isVisible():
            QApplication.instance().installEventFilter(self)
        self.show()
        self.raise_()
        self.place()

    def close_panel(self):
        if self.isHidden():
            return
        QApplication.instance().removeEventFilter(self)
        self.hide()
        self._drop_settings()

    def place(self):
        """Under the message field when there is room, otherwise above it; settings get all the height."""
        if self.anchor is None:
            return
        win, a = self.win, self.anchor
        top = a.mapTo(win, QPoint(0, 0))
        width = min(WIDTH, win.width() - 24)
        x = max(12, min(top.x() + (a.width() - width) // 2, win.width() - width - 12))
        below = win.height() - (top.y() + a.height()) - 16
        if self.settings is not None:
            height = min(SETTINGS_HEIGHT, win.height() - 24)
            y = max(12, win.height() - 12 - height)
        elif below >= 300:
            height, y = min(LIST_HEIGHT, below), top.y() + a.height() + 6
        else:
            height = min(LIST_HEIGHT, max(240, top.y() - 18))
            y = max(12, top.y() - 6 - height)
        self.setGeometry(x, y, width, height)

    def eventFilter(self, obj, e):
        kind = e.type()
        if kind == QEvent.Type.Resize and obj is self.win:
            self.place()
        elif kind == QEvent.Type.KeyPress and e.key() == Qt.Key.Key_Escape and self.settings is None \
                and QApplication.activePopupWidget() is None:
            self.close_panel()
            return True
        elif kind == QEvent.Type.MouseButtonPress and isinstance(obj, QWidget) and obj.window() is self.win \
                and QApplication.activePopupWidget() is None:
            inside = obj is self or self.isAncestorOf(obj)
            if not inside and obj is not self.win.ui.btn_model:
                self.close_panel()
        return False

    # ---------- the list
    def render(self):
        cfg = self.win.cfg
        needle = self.search.text().strip().casefold()
        favorites = cfg.data.get("favorites", [])
        groups = [g for g in group(self.rows) if needle in g["name"].casefold()]
        groups.sort(key=lambda g: g["name"].lower())
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 6, 0)
        v.setSpacing(3)
        self.cards = []
        for title, items in (("ULUBIONE", [g for g in groups if g["key"] in favorites]),
                             (tr("NA TYM KOMPUTERZE"), [g for g in groups if g["key"] not in favorites])):
            if not items:
                continue
            v.addWidget(QLabel(title, objectName="group"))
            for g in items:
                for variant in g["variants"]:
                    v.addWidget(self._row(g, variant, g["key"] in favorites))
        if not self.cards:
            empty = QLabel(tr("Nic nie pasuje.") if needle else tr("Nie znaleziono modeli GGUF."), objectName="muted")
            v.addWidget(empty)
        v.addStretch(1)
        self.area.setWidget(page)
        loaded = self.win.server.state in (srv.LOADING, srv.READY)
        self.btn_reload.setVisible(loaded)
        self.btn_unload.setVisible(loaded)

    def _row(self, g: dict, variant: dict, favorite: bool) -> Card:
        win, cfg, path = self.win, self.win.cfg, variant["path"]
        active = win.switches.profile().get("model_path") == path and win.server.state in (srv.LOADING, srv.READY)
        row = Card(objectName="mrow")
        row.path = path
        row.name = g["name"]
        row.setProperty("active", active)
        row.setCursor(Qt.CursorShape.PointingHandCursor)
        row.clicked.connect(lambda: self.pick(path))
        h = QHBoxLayout(row)
        h.setContentsMargins(8, 5, 6, 5)
        h.setSpacing(8)
        avatar = QLabel((g["name"][:1] or "?").upper(), objectName="avatar")
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar.setFixedSize(24, 24)
        avatar.setStyleSheet("background: %s; border-radius: 7px; font-weight: 700;" % AVATARS[zlib.crc32(
            g["publisher"].encode() + g["name"][:4].encode()) % len(AVATARS)])
        h.addWidget(avatar)
        name = NameLabel(re.sub(r"(?i)-GGUF$", "", g["name"]))
        name.setToolTip(path)
        h.addWidget(name, 1)
        quant = quant_of(variant["name"])          # the whole file name when it carries no quantization
        h.addWidget(QLabel(quant if quant != variant["name"] else "GGUF", objectName="quant"))
        own = [cfg.profiles[i]["name"] for i in cfg.profiles_of(path)]
        chosen = cfg.profile_index(path)
        row.profile = QPushButton((cfg.profiles[chosen]["name"] if chosen is not None else tr("Domyślne")) + "  ▾",
                                  objectName="profile")
        row.profile.setToolTip(tr("Profil tego modelu"))
        row.profile.clicked.connect(lambda _=False, b=row.profile: self.profile_menu(path).popup(
            b.mapToGlobal(b.rect().bottomLeft())))
        h.addWidget(row.profile)
        row.own = own
        key = g["key"]
        star = QPushButton("★" if favorite else "☆", objectName="iconbtn")
        star.setToolTip(tr("Usuń z ulubionych") if favorite else tr("Dodaj do ulubionych"))
        star.clicked.connect(lambda _=False: self.toggle_favorite(key))
        h.addWidget(star)
        row.gear = QPushButton("⚙", objectName="iconbtn")
        row.gear.setToolTip(tr("Ustawienia i profile tego modelu"))
        row.gear.clicked.connect(lambda _=False: win.pages.open_model_settings(path))
        h.addWidget(row.gear)
        self.cards.append(row)
        return row

    def profile_menu(self, path: str) -> QMenu:
        """The model's profiles; choosing one loads the model with it."""
        cfg = self.win.cfg
        menu = QMenu(self)
        chosen = cfg.profile_index(path)
        for i in cfg.profiles_of(path):
            act = menu.addAction(cfg.profiles[i]["name"])
            act.setCheckable(True)
            act.setChecked(i == chosen)
            act.triggered.connect(lambda _=False, name=cfg.profiles[i]["name"]: self.pick(path, name))
        if chosen is None:
            menu.addAction(tr("Ustawienia domyślne")).triggered.connect(lambda _=False: self.pick(path))
        menu.addSeparator()
        menu.addAction(tr("Nowy profil i ustawienia…")).triggered.connect(
            lambda _=False: self.win.pages.open_model_settings(path))
        menu.aboutToHide.connect(menu.deleteLater)
        return menu

    def pick(self, path: str, profile: str = ""):
        self.close_panel()
        if profile:
            self.win.pages.use_profile(path, profile)
        else:
            self.win.models.load_model(path)

    def toggle_favorite(self, key: str):
        fav = self.win.cfg.data.setdefault("favorites", [])
        fav.remove(key) if key in fav else fav.append(key)
        self.win.cfg.save()
        self.render()
