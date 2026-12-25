"""The settings lie on top of whatever you were looking at, inside the window; closing brings it back."""
from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QVBoxLayout, QWidget


class Overlay(QWidget):
    def __init__(self, host: QWidget, under: QWidget, content: QWidget, clicked_outside):
        """host: the window's central widget; under: the part to cover (everything right of the sidebar)."""
        super().__init__(host)
        self.under, self.clicked_outside = under, clicked_outside
        self.content = content
        v = QVBoxLayout(self)
        v.addWidget(content)
        host.installEventFilter(self)
        under.installEventFilter(self)
        self.place()
        self.show()
        self.raise_()

    def place(self):
        host = self.parentWidget()
        left = self.under.mapTo(host, QPoint(0, 0)).x()
        self.setGeometry(left, 0, host.width() - left, host.height())
        x, y = max(30, self.width() // 9), max(24, self.height() // 18)     # enough of the page stays visible
        self.layout().setContentsMargins(x, y, x, y)

    def eventFilter(self, obj, e):
        if e.type() in (QEvent.Type.Resize, QEvent.Type.Move, QEvent.Type.LayoutRequest):
            self.place()
        return False

    def paintEvent(self, e):
        QPainter(self).fillRect(self.rect(), QColor(0, 0, 0, 125))       # the page shows through, dimmed

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.childAt(e.position().toPoint()) is None:
            self.clicked_outside()
