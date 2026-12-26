"""The box you type the message in."""
import math

from PyQt6.QtCore import QEvent, Qt, pyqtSignal
from PyQt6.QtWidgets import QPlainTextEdit


class InputBox(QPlainTextEdit):
    submitted = pyqtSignal()
    attached = pyqtSignal(list)          # dropped or pasted files (paths)
    pasted = pyqtSignal(object)          # a picture from the clipboard (QImage)
    mentions = None
    LOW = 56                             # two lines; the box grows with what you write

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setFixedHeight(self.LOW)
        self.textChanged.connect(self.fit)

    def fit(self):
        """As tall as the text, up to about 40 % of the window; past that it scrolls."""
        text, block = 0.0, self.document().begin()     # as laid out: other letters can make a line taller
        while block.isValid() and text < 4000:
            text += self.blockBoundingRect(block).height()
            block = block.next()
        around = self.height() - self.viewport().height() + 2 * int(self.document().documentMargin())
        high = max(self.LOW, int(self.window().height() * .4))
        wanted = min(high, max(self.LOW, math.ceil(text) + around + 2))
        if wanted != self.height():
            self.setFixedHeight(wanted)

    def resizeEvent(self, e):
        super().resizeEvent(e)           # a narrower box wraps into more lines
        self.fit()

    def canInsertFromMimeData(self, source):
        return source.hasImage() or source.hasUrls() or super().canInsertFromMimeData(source)

    def insertFromMimeData(self, source):
        files = [u.toLocalFile() for u in source.urls() if u.isLocalFile()] if source.hasUrls() else []
        if files:
            self.attached.emit(files)
        elif source.hasImage():
            self.pasted.emit(source.imageData())
        else:
            super().insertFromMimeData(source)

    def event(self, e):
        if e.type() == QEvent.Type.ShortcutOverride and e.key() == Qt.Key.Key_U \
                and e.modifiers() == Qt.KeyboardModifier.ControlModifier:
            e.ignore()                      # Ctrl+U adds a file (window shortcut), it does not delete the line
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        if self.mentions is not None and not (e.modifiers() & Qt.KeyboardModifier.ControlModifier) \
                and self.mentions.key(e.key()):
            return
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and \
                e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.submitted.emit()
            return
        super().keyPressEvent(e)
