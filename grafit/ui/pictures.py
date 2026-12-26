"""Pictures in the chat: thumbnails above the text and a preview inside the window."""
import hashlib
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..core.paths import data_dir
from .hubparts import button, label
from ..core.i18n import tr


def thumb(path, side: int = 220) -> str:
    """A small copy of the picture, made once ("" if it is not a picture)."""
    try:
        stat = Path(path).stat()
        key = hashlib.sha1(("%s|%d|%d|%d" % (path, stat.st_mtime_ns, stat.st_size, side)).encode()).hexdigest()
        out = data_dir() / "thumbs" / (key + ".png")
        if not out.is_file():
            pm = QPixmap(str(path))
            if pm.isNull():
                return ""
            if max(pm.width(), pm.height()) > side:
                pm = pm.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
            out.parent.mkdir(parents=True, exist_ok=True)
            pm.save(str(out), "PNG")
        return str(out)
    except OSError:
        return ""


class PictureStrip(QWidget):
    """Pictures waiting to be sent, above the text field."""
    opened = pyqtSignal(str)
    removed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        self.row = QHBoxLayout()
        self.row.setSpacing(10)
        v.addLayout(self.row)
        self.note = label("", "muted", True)
        v.addWidget(self.note)
        self.hide()

    def show_pictures(self, items: list, note: str = ""):
        """items: (name in the project, full path)."""
        while self.row.count():
            item = self.row.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        for rel, path in items:
            box = QWidget()
            h = QHBoxLayout(box)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(0)
            look = button("", lambda rel=rel: self.opened.emit(rel), "chip", tr("Podgląd: %s") % rel)
            look.setIcon(QIcon(thumb(path)))
            look.setIconSize(QPixmap(thumb(path)).size().scaled(96, 72, Qt.AspectRatioMode.KeepAspectRatio))
            h.addWidget(look)
            drop = button("✕", lambda rel=rel: self.removed.emit(rel), "chip", tr("Usuń obraz"))
            h.addWidget(drop, 0, Qt.AlignmentFlag.AlignTop)
            self.row.addWidget(box)
        self.row.addStretch(1)
        self.note.setText(note)
        self.note.setVisible(bool(note))
        self.setVisible(bool(items))


class PicturePage(QDialog):
    """One picture, as large as the window allows."""

    def __init__(self, path):
        super().__init__()
        self.source = QPixmap(str(path))
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.view = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.view.setMinimumSize(200, 200)
        v.addWidget(self.view, 1)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        pm, room = self.source, self.view.size()
        if not pm.isNull():
            if pm.width() > room.width() or pm.height() > room.height():
                pm = pm.scaled(room, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self.view.setPixmap(pm)
