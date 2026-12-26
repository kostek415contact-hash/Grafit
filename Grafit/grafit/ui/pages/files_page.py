"""Choosing files from the computer, inside the window (no system dialog)."""
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QAbstractItemView, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                             QPushButton, QVBoxLayout, QWidget)

from ...core.i18n import tr

MAX_SHOWN = 2000


class FilesPage(QWidget):
    chosen = pyqtSignal(list)            # paths you picked
    finished = pyqtSignal(int)           # every page of the window has it

    def __init__(self, start: Path):
        super().__init__()
        self.folder = Path(start)
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 8, 0, 0)
        top = QHBoxLayout()
        up = QPushButton("↑", objectName="chip")
        up.setToolTip(tr("Folder wyżej"))
        up.clicked.connect(lambda: self.show_folder(self.folder.parent))
        home = QPushButton(tr("Folder domowy"), objectName="chip")
        home.clicked.connect(lambda: self.show_folder(Path.home()))
        self.where = QLabel("", objectName="muted")
        self.where.setTextFormat(Qt.TextFormat.PlainText)
        for w in (up, home, self.where):
            top.addWidget(w)
        top.addStretch(1)
        col.addLayout(top)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText(tr("Filtruj nazwy…"))
        self.filter.textChanged.connect(self._apply_filter)
        col.addWidget(self.filter)
        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list.itemActivated.connect(self._activated)
        self.list.itemSelectionChanged.connect(self._update)
        col.addWidget(self.list, 1)
        bottom = QHBoxLayout()
        note = QLabel(tr("Plik spoza projektu trafia do niego jako kopia. Do 10 plików, każdy do 8 MB (PDF do 40 MB)."),
                      objectName="muted")
        bottom.addWidget(note)
        bottom.addStretch(1)
        self.btn_add = QPushButton(tr("Dodaj do czatu"), objectName="primary")
        self.btn_add.clicked.connect(self.take)
        bottom.addWidget(self.btn_add)
        col.addLayout(bottom)
        self.show_folder(self.folder)

    def show_folder(self, folder: Path):
        try:
            entries = [p for p in Path(folder).iterdir() if not p.name.startswith(".")]
            entries.sort(key=lambda p: (not p.is_dir(), p.name.lower()))
        except OSError as e:
            self.where.setText(tr("Nie można otworzyć folderu: %s") % e)
            return
        self.folder = Path(folder)
        self.where.setText(str(self.folder))
        self.list.clear()
        self.filter.clear()
        for path in entries[:MAX_SHOWN]:
            item = QListWidgetItem(("▸  %s" if path.is_dir() else "     %s") % path.name)
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            self.list.addItem(item)
        self._update()

    def _apply_filter(self, text: str):
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(text.lower() not in Path(item.data(Qt.ItemDataRole.UserRole)).name.lower())

    def picked(self) -> list:
        paths = [Path(i.data(Qt.ItemDataRole.UserRole)) for i in self.list.selectedItems() if not i.isHidden()]
        return [str(p) for p in paths if p.is_file()]

    def _update(self):
        self.btn_add.setEnabled(bool(self.picked()))

    def _activated(self, item):
        path = Path(item.data(Qt.ItemDataRole.UserRole))
        if path.is_dir():
            self.show_folder(path)
        else:
            self.take()

    def take(self):
        if self.picked():
            self.chosen.emit(self.picked())
