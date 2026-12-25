"""Building blocks of the settings view: switches, setting rows with help, the grouped section list."""
import html

from PyQt6.QtCore import pyqtSignal, QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import (QAbstractSpinBox, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QStackedWidget,
                             QToolTip, QVBoxLayout, QWidget)

from . import theme
from .icons import icon
from .i18n import tr

CONTROL_WIDTH = 260
LABEL_WIDTH = 210


class Switch(QCheckBox):
    """A check box drawn as an on/off switch; the text, if any, follows it."""
    W, H = 34, 18

    def sizeHint(self):
        text = self.fontMetrics().horizontalAdvance(self.text()) + 10 if self.text() else 0
        return QSize(self.W + text + 2, max(self.H + 4, self.fontMetrics().height() + 4))

    def minimumSizeHint(self):
        return self.sizeHint()

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on, live = self.isChecked(), self.isEnabled()
        y = (self.height() - self.H) / 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.c(("#6f8fb0" if on else "#3a3a3a") if live else "#2e2e2e")))
        p.drawRoundedRect(QRectF(0, y, self.W, self.H), self.H / 2, self.H / 2)
        p.setBrush(QColor(theme.c("#f0f0f0" if live else "#777777")))
        p.drawEllipse(QRectF(self.W - self.H + 2 if on else 2, y + 2, self.H - 4, self.H - 4))
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QColor(theme.c("#9db6d0")))
            p.drawRoundedRect(QRectF(0.5, y + 0.5, self.W - 1, self.H - 1), self.H / 2, self.H / 2)
        if self.text():
            p.setPen(QColor(theme.c("#e4e4e4" if live else "#666666")))
            p.drawText(self.rect().adjusted(self.W + 10, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, self.text())


class Combo(QComboBox):
    """A drop-down with a drawn chevron (the styled native arrow is a dark block)."""

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(theme.c("#b8b8b8" if self.isEnabled() else "#666666")), 1.6))
        x, y = self.width() - 15, self.height() / 2
        p.drawPolyline(QPolygonF([QPointF(x - 4, y - 2), QPointF(x, y + 2), QPointF(x + 4, y - 2)]))


class Info(QPushButton):
    """The (i) next to a setting: hover or click to read what it does."""

    def __init__(self, text: str):
        super().__init__("ⓘ", objectName="info")
        self.help = text
        self.setToolTip("<qt>%s</qt>" % html.escape(text))
        self.setCursor(Qt.CursorShape.WhatsThisCursor)
        self.setAutoDefault(False)
        self.clicked.connect(lambda _=False: QToolTip.showText(
            self.mapToGlobal(self.rect().bottomLeft()), self.toolTip(), self))


class SettingRow(QWidget):
    """One setting on one line: name and (i) on the left, the control on the right.
    Large controls (text areas, paths, lists) go under the name."""

    def __init__(self, title: str, control: QWidget, desc: str = ""):
        super().__init__(objectName="setrow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)   # for the line under the row
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.search_text = (title + " " + desc).casefold()
        self.control = control
        wide = isinstance(control, QPlainTextEdit) or hasattr(control, "lay")     # text area or path field
        stretch = not wide and hasattr(control, "slider")
        outer = QVBoxLayout(self) if wide else QHBoxLayout(self)
        outer.setContentsMargins(0, 9, 0, 9)
        outer.setSpacing(6 if wide else 14)
        name = QWidget()
        head = QHBoxLayout(name)
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(4)
        label = QLabel(title, objectName="rowtitle")
        label.setWordWrap(True)
        head.addWidget(label, 0 if desc else 1)
        self.info = Info(desc) if desc else None
        if self.info:
            head.addWidget(self.info)
            head.addStretch(1)
        self.reset = QPushButton("↩", objectName="info")
        self.reset.setToolTip(tr("Przywróć wartość domyślną"))
        self.reset.setAutoDefault(False)
        self.reset.hide()
        head.addWidget(self.reset)
        if not wide:
            name.setFixedWidth(LABEL_WIDTH)
        outer.addWidget(name)
        if wide:
            outer.addWidget(control)
        elif stretch:
            outer.addWidget(control, 1)
        else:
            outer.addStretch(1)
            if isinstance(control, (QComboBox, QAbstractSpinBox, QLineEdit)):
                control.setFixedWidth(CONTROL_WIDTH)
            outer.addWidget(control)


class Form(QVBoxLayout):
    """Replaces QFormLayout in the settings: every addRow is one SettingRow."""

    def __init__(self, parent=None, hints=None):
        super().__init__(parent) if parent is not None else super().__init__()
        self.setSpacing(0)
        self.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.hints = hints or {}
        if parent is not None:
            self.setContentsMargins(0, 0, 0, 0)

    def addRow(self, label, field=None, desc: str = ""):
        if field is None:                                  # a heading, note or a ready widget
            if isinstance(label, str):
                label = QLabel(label, objectName="muted")
                label.setWordWrap(True)
            self.addWidget(label)
        elif isinstance(label, QWidget):
            line = QWidget()
            h = QHBoxLayout(line)
            h.setContentsMargins(0, 6, 0, 6)
            h.addWidget(label)
            h.addWidget(field, 1)
            self.addWidget(line)
        else:
            self.addWidget(SettingRow(label, field, desc or self.hints.get(label, "")))


class SettingsNav(QWidget):
    """Grouped list of sections with a search field on the left, the chosen section on the right."""
    shown = pyqtSignal(bool)                # True: a whole page, which has nothing to "save"

    def __init__(self):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        side = QFrame(objectName="setnav")
        side.setFixedWidth(230)
        v = QVBoxLayout(side)
        v.setContentsMargins(12, 16, 12, 12)
        v.addWidget(QLabel(tr("Ustawienia"), objectName="hubtitle"))
        self.search = QLineEdit(placeholderText=tr("Szukaj"))
        self.search.textChanged.connect(self._filter)
        v.addWidget(self.search)
        self.menu = QListWidget(objectName="setlist")
        self.menu.currentRowChanged.connect(self._show)
        v.addWidget(self.menu, 1)
        h.addWidget(side)
        self.stack = QStackedWidget()
        h.addWidget(self.stack, 1)

    def addGroup(self, title: str):
        it = QListWidgetItem(title)
        it.setFlags(Qt.ItemFlag.NoItemFlags)
        self.menu.addItem(it)

    def addTab(self, widget: QWidget, name: str, icon_name: str = "", subtitle: str = ""):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(34, 22, 34, 22)
        v.addWidget(QLabel(name, objectName="title"))
        if subtitle:
            v.addWidget(QLabel(subtitle, objectName="muted"))
        v.addSpacing(10)
        v.addWidget(widget)
        v.addStretch(1)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setWidget(page)
        it = QListWidgetItem(name)
        if icon_name:
            it.setIcon(icon(icon_name, "#b8b8b8"))
        it.setData(Qt.ItemDataRole.UserRole, self.stack.count())
        self.stack.addWidget(area)
        self.menu.addItem(it)
        if self.menu.currentRow() < 0:
            self.menu.setCurrentItem(it)

    def addPage(self, name: str, factory, icon_name: str = ""):
        """A whole page of the app as a section; it is built when first chosen."""
        holder = QWidget()
        holder.factory, holder.built = factory, None
        v = QVBoxLayout(holder)
        v.setContentsMargins(24, 18, 24, 14)
        v.addWidget(QLabel(name, objectName="title"))
        it = QListWidgetItem(name)
        if icon_name:
            it.setIcon(icon(icon_name, "#b8b8b8"))
        it.setData(Qt.ItemDataRole.UserRole, self.stack.count())
        self.stack.addWidget(holder)
        self.menu.addItem(it)

    def current_widget(self):
        """The built page of the chosen section (None for ordinary settings)."""
        return getattr(self.stack.currentWidget(), "built", None)

    def stop(self):
        for i in range(self.stack.count()):
            built = getattr(self.stack.widget(i), "built", None)
            if hasattr(built, "stop"):
                built.stop()

    def names(self) -> list:
        return [self.menu.item(i).text() for i in range(self.menu.count())
                if self.menu.item(i).data(Qt.ItemDataRole.UserRole) is not None]

    def _show(self, row):
        it = self.menu.item(row)
        if it is not None and it.data(Qt.ItemDataRole.UserRole) is not None:
            page = self.stack.widget(it.data(Qt.ItemDataRole.UserRole))
            if getattr(page, "factory", None) and page.built is None:
                page.built = page.factory()
                page.layout().addWidget(page.built, 1)
            self.stack.setCurrentWidget(page)
            self.shown.emit(getattr(page, "factory", None) is not None)

    def setCurrentIndex(self, row: int):
        self.menu.setCurrentRow(row)

    def open(self, name: str):
        for i in range(self.menu.count()):
            if self.menu.item(i).text() == name:
                self.menu.setCurrentRow(i)

    def _filter(self, text):
        """Keep the sections that contain the text, and in them only the matching rows."""
        needle = text.strip().casefold()
        first = None
        for i in range(self.menu.count()):
            it = self.menu.item(i)
            index = it.data(Qt.ItemDataRole.UserRole)
            if index is None:
                it.setHidden(bool(needle))
                continue
            rows = self.stack.widget(index).findChildren(SettingRow)
            named = needle in it.text().casefold()
            hits = [r for r in rows if named or needle in r.search_text]
            for r in rows:
                r.setVisible(not needle or r in hits)
            match = not needle or named or bool(hits)
            it.setHidden(not match)
            if match and first is None:
                first = i
        current = self.menu.currentItem()
        if needle and first is not None and (current is None or current.isHidden()):
            self.menu.setCurrentRow(first)
