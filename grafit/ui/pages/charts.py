"""Drawn widgets of the monitor: history chart, bar, per core load, donut, and the card around them."""
from collections import deque
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .. import theme
from . import monitor

ACCENT, WARM, GREEN, TRACK = "#6f8fb0", "#c9ab72", "#8fb89a", "#303030"


class Chart(QWidget):
    """A line over the last `span` seconds, one value per second."""

    def __init__(self, color=ACCENT, maximum=None, height=120):
        super().__init__()
        self.values = deque(maxlen=monitor.RANGES[-1][1])
        self.color, self.maximum, self.span = color, maximum, monitor.RANGES[0][1]
        self.setMinimumHeight(height)

    def push(self, v):
        self.values.append(float(v))
        self.update()

    def top(self) -> float:
        shown = list(self.values)[-self.span:]
        return self.maximum or max([10.0] + [v * 1.15 for v in shown])

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height() - 4
        p.setPen(QPen(QColor(theme.c(TRACK)), 1, Qt.PenStyle.DotLine))
        for k in (1, 2, 3):
            p.drawLine(0, int(h * k / 4), w, int(h * k / 4))
        shown = list(self.values)[-self.span:]
        if len(shown) < 2:
            return
        top, path = self.top(), QPainterPath()
        for i, v in enumerate(shown):
            pt = QPointF(w * (self.span - len(shown) + i) / (self.span - 1), 2 + h * (1 - min(v / top, 1.0)))
            path.moveTo(pt) if i == 0 else path.lineTo(pt)
        p.setPen(QPen(QColor(theme.c(self.color)), 2))
        p.drawPath(path)


class Bar(QWidget):
    """Horizontal bar made of coloured parts (fractions of the whole)."""

    def __init__(self):
        super().__init__()
        self.parts = []
        self.setFixedHeight(6)

    def set(self, *parts):
        self.parts = parts
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.c(TRACK)))
        p.drawRoundedRect(QRectF(self.rect()), 3, 3)
        x = 0.0
        for fraction, color in self.parts:
            width = self.width() * max(0.0, min(1.0, fraction))
            p.setBrush(QColor(theme.c(color)))
            p.drawRoundedRect(QRectF(x, 0, width, self.height()), 3, 3)
            x += width


class Cores(QWidget):
    """One upright bar per logical processor."""

    def __init__(self):
        super().__init__()
        self.values = []
        self.setFixedHeight(34)

    def set(self, values):
        self.values = values
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setPen(Qt.PenStyle.NoPen)
        n = len(self.values)
        if not n:
            return
        step = self.width() / n
        for i, v in enumerate(self.values):
            p.setBrush(QColor(theme.c(TRACK)))
            p.drawRect(QRectF(i * step, 0, max(1.0, step - 2), self.height()))
            h = self.height() * min(v, 100) / 100
            p.setBrush(QColor(theme.c(ACCENT)))
            p.drawRect(QRectF(i * step, self.height() - h, max(1.0, step - 2), h))


class Donut(QWidget):
    def __init__(self):
        super().__init__()
        self.parts, self.total, self.text = [], 0, "—"
        self.setFixedSize(120, 120)

    def set(self, parts, total):
        used = sum(v for v, _c in parts)
        self.parts, self.total = parts, total
        self.text = "%d%%" % round(100 * used / total) if total and used else "—"
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ring = QRectF(8, 8, self.width() - 16, self.height() - 16)
        p.setPen(QPen(QColor(theme.c(TRACK)), 11))
        p.drawEllipse(ring)
        start = 90 * 16
        for value, color in self.parts:
            span = int(360 * 16 * min(1.0, value / self.total)) if self.total else 0
            if span:
                pen = QPen(QColor(theme.c(color)), 11)
                pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                p.setPen(pen)
                p.drawArc(ring, start, -span)
                start -= span
        p.setPen(QColor(theme.c("#e4e4e4")))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.text)


def _card(title: str = ""):
    box = QFrame(objectName="moncard")
    v = QVBoxLayout(box)
    v.setContentsMargins(14, 12, 14, 12)
    v.setSpacing(5)
    head = None
    if title:
        line = QHBoxLayout()
        line.addWidget(QLabel(title, objectName="rowtitle"))
        line.addStretch(1)
        head = QLabel("", objectName="muted")
        line.addWidget(head)
        v.addLayout(line)
    return box, v, head


def _label(text="", name="muted", wrap=False):
    lab = QLabel(text, objectName=name)
    lab.setWordWrap(wrap)
    lab.setTextFormat(Qt.TextFormat.PlainText)
    return lab
