"""The numbers of one answer on a small card that lies over the chat, next to the button that opened it.
It is a part of the window, not a window of its own."""
import time

from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtWidgets import QApplication, QFrame, QGridLayout, QLabel, QWidget


class StatsPopup(QFrame):
    def __init__(self, window: QWidget):
        super().__init__(window, objectName="statspop")
        self.key, self._shut = None, ("", 0.0)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(14, 12, 14, 12)
        self.grid.setHorizontalSpacing(28)
        self.grid.setVerticalSpacing(5)
        self.hide()

    def toggle(self, key: str, groups: list, at: QPoint):
        """groups: [[(name, value)]]; at: where the button was clicked, in window coordinates."""
        shut, when = self._shut
        if self.key == key or (shut == key and time.monotonic() - when < .5):
            self.close_card()                       # the same button again: only close
            return
        self.close_card()
        while self.grid.count():
            item = self.grid.takeAt(0).widget()
            item.hide()
            item.deleteLater()
        row = 0
        for n, group in enumerate(groups):
            if n and group:
                line = QFrame(objectName="statsline")
                line.setFixedHeight(1)
                self.grid.addWidget(line, row, 0, 1, 2)
                row += 1
            for name, value in group:
                self.grid.addWidget(QLabel(name, objectName="muted"), row, 0)
                self.grid.addWidget(QLabel(value), row, 1, Qt.AlignmentFlag.AlignRight)
                row += 1
        for child in self.findChildren(QWidget):
            child.ensurePolished()                  # the theme's font must be known before measuring
            child.show()
            if isinstance(child, QLabel):
                child.setMinimumWidth(child.fontMetrics().horizontalAdvance(child.text()) + 4)
        self.key = key
        self.ensurePolished()
        self.grid.activate()
        self.resize(self.grid.sizeHint())
        window = self.parentWidget()
        x = min(max(8, at.x() - 40), window.width() - self.width() - 8)
        y = at.y() - self.height() - 18                 # above the button, below it if there is no room
        if y < 8:
            y = min(at.y() + 18, window.height() - self.height() - 8)
        self.move(x, max(8, y))
        self.show()
        self.raise_()
        QApplication.instance().installEventFilter(self)

    def close_card(self):
        if self.key is None:
            return
        self._shut, self.key = (self.key, time.monotonic()), None
        QApplication.instance().removeEventFilter(self)
        self.hide()

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape:
            self.close_card()
            return True
        if kind in (QEvent.Type.MouseButtonPress, QEvent.Type.Wheel) and isinstance(obj, QWidget):
            if obj is not self and not self.isAncestorOf(obj):
                self.close_card()
        elif kind == QEvent.Type.Resize and obj is self.parentWidget():
            self.close_card()
        return False
