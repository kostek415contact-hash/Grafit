"""Building blocks of the settings view: switches, setting rows with help, the grouped section list."""
import html

from PyQt6.QtCore import pyqtSignal, QEvent, QPoint, QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import (QAbstractSpinBox, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QMenu, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QStackedWidget,
                             QToolTip, QVBoxLayout, QWidget)

from . import theme
from .icons import icon
from ..core.i18n import tr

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


class PillCombo(Combo):
    """A drop-down drawn like the other pills of the composer: "Name: value" and a chevron beside it.
    The list is a rounded menu with a tick at the chosen entry."""
    H, PAD = 28, 11

    def __init__(self, prefix: str = "", short=None):
        super().__init__(objectName="pill")
        self.prefix, self.short = prefix, short       # short: callable giving the text shown on the pill
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.currentIndexChanged.connect(lambda _: self.refresh())

    def value(self) -> str:
        return self.short() if self.short else self.currentText()

    def refresh(self):
        self.updateGeometry()
        self.update()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self.updateGeometry()                   # the theme's font arrives after the widget is made

    def sizeHint(self):
        self.ensurePolished()
        fm = self.fontMetrics()
        return QSize(fm.horizontalAdvance(self.prefix + self.value()) + 2 * self.PAD + 16, self.H)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        hover = self.underMouse() and self.isEnabled()
        p.setPen(QPen(QColor(theme.c("#3d3d3d")), 1))
        p.setBrush(QColor(theme.c("#333333" if hover else "#242424")))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), self.H / 2, self.H / 2)
        fm, x = self.fontMetrics(), self.PAD
        for text, color in ((self.prefix, "#8f8f8f"), (self.value(), "#e4e4e4")):
            p.setPen(QColor(theme.c(color)))
            p.drawText(QRectF(x, 0, self.width(), self.height()), Qt.AlignmentFlag.AlignVCenter, text)
            x += fm.horizontalAdvance(text)
        p.setPen(QPen(QColor(theme.c("#8f8f8f")), 1.5))
        cx, cy = x + 10, self.height() / 2
        p.drawPolyline(QPolygonF([QPointF(cx - 3.5, cy - 2), QPointF(cx, cy + 1.8), QPointF(cx + 3.5, cy - 2)]))

    def menu(self) -> QMenu:
        menu = QMenu(self)
        menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        for i in range(self.count()):
            a = menu.addAction(("✓  " if i == self.currentIndex() else "     ") + self.itemText(i))
            a.triggered.connect(lambda _=False, i=i: self.choose(i))
        return menu

    def choose(self, i: int):
        self.setCurrentIndex(i)
        self.activated.emit(i)

    def showPopup(self):
        menu = self.menu()
        menu.aboutToHide.connect(menu.deleteLater)
        menu.popup(self.mapToGlobal(QPoint(0, -menu.sizeHint().height() - 4)))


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
