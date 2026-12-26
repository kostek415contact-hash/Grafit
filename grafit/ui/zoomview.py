"""A picture or an SVG drawing that can be zoomed with the wheel and dragged with the mouse."""
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import QWidget

from ..core.i18n import tr

try:
    from PyQt6.QtSvg import QSvgRenderer
except ImportError:                      # some distributions package it apart
    QSvgRenderer = None

BOARD_PAPER = "#001023"                  # KiCad's board colours are made for a dark background
SHEET_PAPER = "#f5f4ef"


class ZoomView(QWidget):
    def __init__(self):
        super().__init__()
        self.picture = QPixmap()
        self.svg = None
        self.paper = None
        self.zoom = 1.0                  # 1 = the whole drawing fits the widget
        self.offset = QPointF()
        self._grab = None
        self.setMinimumSize(100, 180)
        self.setToolTip(tr("Kółko: powiększenie, przeciąganie: przesuwanie, dwuklik: całość"))

    def show_file(self, path):
        self.picture, self.svg, self.paper = QPixmap(), None, None
        if path and Path(path).suffix.lower() == ".svg":
            if QSvgRenderer is not None:
                renderer = QSvgRenderer(str(path))
                if renderer.isValid():
                    self.svg = renderer
                    self.paper = QColor(SHEET_PAPER if Path(path).stem.endswith("-schemat") else BOARD_PAPER)
        elif path:
            self.picture = QPixmap(str(path))
        self.fit()

    def is_empty(self) -> bool:
        return self.svg is None and self.picture.isNull()

    def fit(self):
        self.zoom, self.offset = 1.0, QPointF()
        self.update()

    def target(self) -> QRectF:
        """Where the drawing is painted, in widget coordinates."""
        size = self.svg.defaultSize() if self.svg else self.picture.size()
        if size.width() <= 0 or size.height() <= 0:
            return QRectF()
        scale = min(self.width() / size.width(), self.height() / size.height()) * self.zoom
        w, h = size.width() * scale, size.height() * scale
        return QRectF((self.width() - w) / 2 + self.offset.x(), (self.height() - h) / 2 + self.offset.y(), w, h)

    def zoom_by(self, factor: float, at: QPointF | None = None):
        """The point under the mouse stays where it is."""
        if self.is_empty():
            return
        at = at if at is not None else QPointF(self.width() / 2, self.height() / 2)
        new = min(40.0, max(1.0, self.zoom * factor))
        ratio = new / self.zoom
        centre = QPointF(self.width() / 2, self.height() / 2)
        self.offset = at - centre - (at - centre - self.offset) * ratio
        self.zoom = new
        if new == 1.0:
            self.offset = QPointF()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        if self.is_empty():
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, tr("Brak podglądu"))
            return
        rect = self.target()
        if self.svg:
            p.fillRect(rect, self.paper)
            self.svg.render(p, rect)
        else:
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawPixmap(rect, self.picture, QRectF(self.picture.rect()))

    def wheelEvent(self, e):
        self.zoom_by(1.25 ** (e.angleDelta().y() / 120), e.position())
        e.accept()

    def mousePressEvent(self, e):
        self._grab = e.position()
        self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._grab is not None:
            self.offset += e.position() - self._grab
            self._grab = e.position()
            self.update()

    def mouseReleaseEvent(self, _):
        self._grab = None
        self.unsetCursor()

    def mouseDoubleClickEvent(self, _):
        self.fit()
