"""The permissions pill under the message box and its card: how much the model may do without asking,
and how code is isolated. The card is a part of the window, not a window of its own."""
import time

from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..core.i18n import tr
from ..workspace import isolate
from .rows import PillCombo

ASK, APPROVE, RUN = range(3)


def modes() -> list:
    """(name, short name, what it does)"""
    return [
        (tr("Pytaj o zatwierdzenie"), tr("pytaj"),
         tr("Pyta przed zmianą plików, uruchomieniem kodu i wejściem do internetu.")),
        (tr("Zatwierdzaj za mnie"), tr("zatwierdzaj"),
         tr("Zmiany w plikach wchodzą same. O kod i internet nadal pyta.")),
        (tr("Uruchamiaj automatycznie"), tr("automatycznie"),
         tr("Także testy, build i skrypty Blendera, gdy są odizolowane. O internet nadal pyta.")),
    ]


def levels() -> list:
    """(value in the settings, name, what it does)"""
    return [
        ("low", tr("Niski"), tr("Testy i build bez izolacji, ruszają po Twojej zgodzie.")),
        ("high", tr("Wysoki"), tr("Testy i build w bwrap: bez sieci, katalog domowy ukryty.")),
    ]


class Choice(QPushButton):
    """A row of the card: a name, a line about it and a tick."""

    def __init__(self, name: str, text: str, on: bool, width: int):
        super().__init__(objectName="choice")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 7, 10, 7)
        column = QVBoxLayout()
        column.setSpacing(2)
        for value, kind in ((name, "choicename"), (text, "muted")):
            label = QLabel(value, objectName=kind)
            label.setWordWrap(True)
            label.setFixedWidth(width)
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            column.addWidget(label)
        row.addLayout(column)
        tick = QLabel("✓" if on else "", objectName="choicename")
        tick.setFixedWidth(16)
        tick.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row.addWidget(tick, 0, Qt.AlignmentFlag.AlignVCenter)

    def sizeHint(self):
        return self.layout().sizeHint()

    def minimumSizeHint(self):
        return self.layout().sizeHint()


class PermissionCard(QWidget):
    def __init__(self, pill: "PermissionPill", show_levels: bool = False):
        super().__init__(pill.window())
        self.pill = pill
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        left, column = self._frame()
        head = QHBoxLayout()
        head.addWidget(QLabel(tr("Uprawnienia"), objectName="muted"))
        head.addStretch(1)
        level = pill.app.cfg.data.get("sandbox_level", "low")
        self.btn_level = QPushButton(tr("Piaskownica: %s  ›") % dict((v, n) for v, n, _ in levels())[level],
                                     objectName="chip")
        self.btn_level.clicked.connect(lambda _=False: pill.show_card(not self.side.isVisible()))
        head.addWidget(self.btn_level)
        column.addLayout(head)
        self.modes = []
        for i, (name, _short, text) in enumerate(modes()):
            b = Choice(name, text, i == pill.currentIndex(), 270)
            b.clicked.connect(lambda _=False, i=i: pill.pick(i))
            column.addWidget(b)
            self.modes.append(b)
        foot = QLabel(tr("Chronione pliki i GAME_DESIGN.md są strzeżone w każdym trybie."), objectName="muted")
        foot.setWordWrap(True)
        foot.setFixedWidth(306)
        column.addWidget(foot)
        row.addWidget(left, 0, Qt.AlignmentFlag.AlignBottom)

        self.side, column = self._frame()
        column.addWidget(QLabel(tr("Jak izolować kod?"), objectName="muted"))
        self.levels = []
        for value, name, text in levels():
            b = Choice(name, text, value == level, 220)
            b.clicked.connect(lambda _=False, v=value: pill.pick_level(v))
            column.addWidget(b)
            self.levels.append(b)
        note = tr("Skrypty Blendera są izolowane zawsze, gdy działa bwrap.") if isolate.sandbox_works() else \
            tr("Brak bwrap: sudo dnf install bubblewrap")
        note = QLabel(note, objectName="muted")
        note.setWordWrap(True)
        note.setFixedWidth(256)
        column.addWidget(note)
        row.addWidget(self.side, 0, Qt.AlignmentFlag.AlignBottom)
        self.side.setVisible(show_levels)

    def _frame(self) -> tuple:
        frame = QFrame(objectName="permcard")
        column = QVBoxLayout(frame)
        column.setContentsMargins(8, 8, 8, 8)
        column.setSpacing(3)
        return frame, column

    def place(self):
        for child in self.findChildren(QWidget):
            child.ensurePolished()                  # the theme's font must be known before measuring
        self.layout().activate()
        self.resize(self.layout().sizeHint())
        window, at = self.parentWidget(), self.pill.mapTo(self.pill.window(), QPoint(0, 0))
        x = max(8, min(at.x() - 8, window.width() - self.width() - 8))
        y = at.y() - self.height() - 8              # above the pill, below it if there is no room
        if y < 8:
            y = max(8, min(at.y() + self.pill.height() + 8, window.height() - self.height() - 8))
        self.move(x, y)

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape:
            self.pill.close_card()
            return True
        if kind in (QEvent.Type.MouseButtonPress, QEvent.Type.Wheel) and isinstance(obj, QWidget):
            if obj is not self and not self.isAncestorOf(obj):
                self.pill.close_card()
        elif kind == QEvent.Type.Resize and obj is self.parentWidget():
            self.pill.close_card()
        return False


class PermissionPill(PillCombo):
    def __init__(self, app):
        super().__init__(tr("Uprawnienia: "), lambda: modes()[max(0, self.currentIndex())][1])
        self.app, self.card, self._shut = app, None, 0.0
        self.addItems([name for name, _short, _text in modes()])
        data = app.cfg.data
        self.setCurrentIndex(RUN if data.get("auto_run") else APPROVE if data.get("auto_changes") else ASK)
        self.setToolTip(tr("Co model może robić bez pytania i jak izolować kod"))
        self.activated.connect(app.switches._mode_picked)

    def showPopup(self):
        if self.card is None and time.monotonic() - self._shut < .3:
            return                                  # the click that has just closed the card
        if self.card is not None:
            self.close_card()
        else:
            self.show_card(False)

    def show_card(self, show_levels: bool):
        self.close_card()
        self.card = PermissionCard(self, show_levels)
        self.card.place()
        self.card.show()
        self.card.raise_()
        QApplication.instance().installEventFilter(self.card)

    def close_card(self):
        card, self.card = self.card, None
        if card is not None:
            self._shut = time.monotonic()
            QApplication.instance().removeEventFilter(card)
            card.hide()
            card.deleteLater()

    def pick(self, index: int):
        self.close_card()
        self.choose(index)

    def pick_level(self, level: str):
        self.close_card()
        self.app.cfg.data["sandbox_level"] = level
        self.app.cfg.save()
