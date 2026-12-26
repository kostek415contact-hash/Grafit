"""The box you type the message in."""
from PyQt6.QtCore import QEvent, Qt, pyqtSignal
from PyQt6.QtWidgets import QPlainTextEdit


class InputBox(QPlainTextEdit):
    submitted = pyqtSignal()
    attached = pyqtSignal(list)          # dropped or pasted files (paths)
    pasted = pyqtSignal(object)          # a picture from the clipboard (QImage)
    mentions = None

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
