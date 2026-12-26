"""The right-hand panel: roadmap and tasks, file changes, and what the model has produced."""
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QListWidget, QListWidgetItem, QPushButton, QSplitter,
                             QStackedWidget, QTextBrowser, QVBoxLayout, QWidget)

from ..modes import comfy
from ..core.i18n import tr
from .zoomview import ZoomView

TABS = (tr("Roadmapa"), tr("Zmiany"), tr("Podglądy"))
ROADMAP, CHANGES, PREVIEWS = range(3)
PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".svg")


def outputs(root) -> list:
    """Files the app's special modes produced in a project, newest first."""
    root = Path(root)
    found = []
    for folder, suffixes in ((root / ".grafit" / "previews", PICTURES),
                             (comfy.output_dir(root), PICTURES),
                             (root / "Assets" / "Props", (".fbx", ".prefab")),
                             (root / "props", (".fbx",))):
        try:
            if folder.is_dir() and folder.resolve().is_relative_to(root.resolve()):
                found += [p for p in folder.rglob("*") if p.suffix.lower() in suffixes and p.is_file()]
        except OSError:
            continue
    return sorted(set(found), key=lambda p: p.stat().st_mtime, reverse=True)[:60]


class SidePanel(QFrame):
    def __init__(self, tasks: QWidget, changes: QWidget):
        super().__init__(objectName="side")
        self.root = None
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 10, 10, 12)
        row = QHBoxLayout()
        self.tabs = []
        for i, name in enumerate(TABS):
            b = QPushButton(name, objectName="view", checkable=True)
            b.clicked.connect(lambda _=False, n=i: self.show_tab(n))
            row.addWidget(b)
            self.tabs.append(b)
        row.addStretch(1)
        v.addLayout(row)
        self.stack = QStackedWidget()
        v.addWidget(self.stack, 1)

        road = QWidget()
        r = QVBoxLayout(road)
        r.setContentsMargins(0, 4, 0, 0)
        r.addWidget(tasks)
        self.roadmap = QTextBrowser()
        self.roadmap.setOpenLinks(False)
        r.addWidget(self.roadmap, 1)
        self.stack.addWidget(road)
        self.stack.addWidget(changes)

        out = QWidget()
        o = QVBoxLayout(out)
        o.setContentsMargins(0, 4, 0, 0)
        self.files = QListWidget()
        self.files.currentItemChanged.connect(self._picked)
        self.files.setMaximumHeight(180)
        o.addWidget(self.files)
        self.preview = ZoomView()
        o.addWidget(self.preview, 1)
        zoom = QHBoxLayout()
        for text, tip, slot in (("−", tr("Pomniejsz"), lambda _=False: self.preview.zoom_by(1 / 1.5)),
                                ("+", tr("Powiększ"), lambda _=False: self.preview.zoom_by(1.5)),
                                ("▢", tr("Całość"), lambda _=False: self.preview.fit())):
            b = QPushButton(text, objectName="iconbtn")
            b.setToolTip(tip)
            b.clicked.connect(slot)
            zoom.addWidget(b)
        self.btn_wide = QPushButton("⤢", objectName="iconbtn", checkable=True)
        self.btn_wide.setToolTip(tr("Podgląd na całe okno (w miejscu czatu)"))
        self.btn_wide.toggled.connect(self.widen)
        zoom.addWidget(self.btn_wide)
        zoom.addStretch(1)
        self.btn_open = QPushButton(tr("Otwórz plik"))
        self.btn_open.clicked.connect(self._open)
        zoom.addWidget(self.btn_open)
        o.addLayout(zoom)
        self.stack.addWidget(out)
        self.show_tab(ROADMAP)

    def show_tab(self, index: int):
        if index != PREVIEWS and hasattr(self, "btn_wide"):
            self.narrow()
        self.stack.setCurrentIndex(index)
        for i, b in enumerate(self.tabs):
            b.setChecked(i == index)
        if index == PREVIEWS:
            self.refresh_files()

    def widen(self, on: bool):
        """The drawing takes the place of the chat until switched back (or until something else needs the chat)."""
        split = self.parentWidget()
        if isinstance(split, QSplitter):
            chat = split.widget(split.indexOf(self) - 1)
            chat.setVisible(not on)

    def narrow(self):
        self.btn_wide.setChecked(False)

    def hideEvent(self, e):
        super().hideEvent(e)
        if not e.spontaneous():           # minimising the window does not count
            self.narrow()

    def show_picture(self, path):
        """Open the previews tab on one file."""
        self.show_tab(PREVIEWS)
        for i in range(self.files.count()):
            if self.files.item(i).data(Qt.ItemDataRole.UserRole) == str(path):
                self.files.setCurrentRow(i)
                self.preview.show_file(path)        # it may have been drawn anew under the same name
                return

    def set_project(self, root):
        self.root = Path(root) if root else None
        self.refresh_roadmap()
        self.refresh_files()

    def refresh_roadmap(self):
        text = ""
        if self.root:
            path = self.root / "ROADMAP.md"
            try:
                if path.is_file() and path.resolve().is_relative_to(self.root.resolve()):
                    text = path.read_text(encoding="utf-8")[:100_000]
            except (OSError, UnicodeError):
                pass
        if text:
            # task boxes as symbols; raw HTML in the file is shown, not interpreted
            text = text.replace("<", "&lt;").replace("- [x] ", "- ☑ ").replace("- [X] ", "- ☑ ").replace("- [ ] ", "- ☐ ")
            text = text.replace("![", "[")             # never load pictures named by a project file
            self.roadmap.setMarkdown(text)
        else:
            self.roadmap.setPlainText(tr("Brak pliku ROADMAP.md.") if self.root else tr("Wybierz projekt."))

    def refresh_files(self):
        current = self.files.currentItem().data(Qt.ItemDataRole.UserRole) if self.files.currentItem() else ""
        self.files.clear()
        for p in outputs(self.root) if self.root else []:
            it = QListWidgetItem(p.name)
            it.setData(Qt.ItemDataRole.UserRole, str(p))
            it.setToolTip(str(p.relative_to(self.root)))
            self.files.addItem(it)
            if str(p) == current:
                self.files.setCurrentItem(it)
        if not self.files.currentItem():
            self.files.setCurrentRow(0)
        if not self.files.count():
            self.preview.show_file(None)
        self.btn_open.setEnabled(bool(self.files.count()))

    def _picked(self, item, _prev=None):
        if item is None:
            return
        path = Path(item.data(Qt.ItemDataRole.UserRole))
        if path.suffix.lower() not in PICTURES:              # a model file: show its rendered preview
            path = self.root / ".grafit" / "previews" / (path.stem + ".png")
        self.preview.show_file(path if path.is_file() else None)

    def _open(self):
        item = self.files.currentItem()
        if item:                                             # open the folder for model files
            path = Path(item.data(Qt.ItemDataRole.UserRole))
            target = path if path.suffix.lower() in PICTURES else path.parent
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))
