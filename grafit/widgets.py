"""Inline widgets used instead of pop-up windows."""
from pathlib import Path

from PyQt6.QtCore import QDir, Qt, pyqtSignal
from PyQt6.QtGui import QFileSystemModel
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QFrame, QSpinBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                             QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QTreeView, QVBoxLayout, QWidget)

from .props import find_blender


class PathField(QWidget):
    """Line edit with a file browser that opens below it, inside the same window."""

    def __init__(self, edit, directories=False, suffix="", start=""):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.edit, self.directories, self.suffix, self.start = edit, directories, suffix, start
        self.tree = None
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.addWidget(edit, 1)
        self.button = QPushButton("Przeglądaj")
        self.button.clicked.connect(self.toggle)
        row.addWidget(self.button)
        self.row = row
        self.lay.addLayout(row)

    def toggle(self):
        if self.tree is not None:
            self.tree.setVisible(not self.tree.isVisible())
            return
        model = QFileSystemModel(self)
        model.setRootPath("/")
        flags = QDir.Filter.AllDirs | QDir.Filter.NoDotAndDotDot
        if not self.directories:
            flags |= QDir.Filter.Files
            if self.suffix:
                model.setNameFilters(["*" + self.suffix])
                model.setNameFilterDisables(False)
        if self.start.startswith(str(Path.home() / ".")) or "/." in self.edit.text():
            flags |= QDir.Filter.Hidden
        model.setFilter(flags)
        self.tree = QTreeView()
        self.tree.setModel(model)
        for col in (1, 2, 3):
            self.tree.hideColumn(col)
        self.tree.setHeaderHidden(True)
        self.tree.setMinimumHeight(240)
        here = Path(self.edit.text().strip() or self.start or str(Path.home())).expanduser()
        here = here if here.exists() else Path.home()
        index = model.index(str(here))
        self.tree.setExpanded(index, True)
        parent = index.parent()
        while parent.isValid():
            self.tree.setExpanded(parent, True)
            parent = parent.parent()
        self.tree.setCurrentIndex(index)
        model.directoryLoaded.connect(lambda _: self.tree.scrollTo(model.index(str(here))))
        self.tree.clicked.connect(lambda i: self._picked(model, i))
        self.lay.addWidget(self.tree)

    def _picked(self, model, index):
        path = model.filePath(index)
        if model.isDir(index) != self.directories:
            return
        self.edit.setText(path)
        if not self.directories:
            self.tree.setVisible(False)


class Sections(QWidget):
    """Category list on the left, one scrollable page on the right (replaces tabs)."""

    def __init__(self):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.menu = QListWidget(objectName="sections")
        self.menu.setFixedWidth(210)
        self.stack = QStackedWidget()
        self.menu.currentRowChanged.connect(self.stack.setCurrentIndex)
        h.addWidget(self.menu)
        h.addWidget(self.stack, 1)

    def addTab(self, widget, name):
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        widget.setMaximumWidth(820)
        area.setWidget(widget)
        self.stack.addWidget(area)
        self.menu.addItem(name)
        if self.menu.currentRow() < 0:
            self.menu.setCurrentRow(0)

    def setCurrentIndex(self, i):
        self.menu.setCurrentRow(i)


class ActionBar(QFrame):
    """A question with buttons shown above the input instead of a message box."""

    def __init__(self):
        super().__init__(objectName="ask")
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 8, 14, 8)
        self.label = QLabel("")
        self.label.setWordWrap(True)
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        v.addWidget(self.label)
        self.row = QHBoxLayout()
        self.check = QCheckBox("")
        self.row.addWidget(self.check)
        self.row.addStretch(1)
        v.addLayout(self.row)
        self.buttons = []
        self.hide()

    def ask(self, text, actions, check: str = ""):
        """actions: list of (label, callable(checked: bool))."""
        self.close_bar()
        self.label.setText(text)
        self.check.setText(check)
        self.check.setChecked(False)
        self.check.setVisible(bool(check))
        for i, (name, fn) in enumerate(actions):
            b = QPushButton(name, objectName="primary" if i == 0 else "")
            b.clicked.connect(lambda _=False, f=fn: self._run(f))
            self.row.addWidget(b)
            self.buttons.append(b)
        self.show()

    def _run(self, fn):
        checked = self.check.isChecked()
        self.close_bar()
        fn(checked)

    def close_bar(self):
        for b in self.buttons:
            self.row.removeWidget(b)
            b.deleteLater()
        self.buttons = []
        self.hide()


class TaskCard(QFrame):
    """Checklist from ROADMAP.md shown above the chat input."""
    toggled = pyqtSignal(int, bool)          # line number in ROADMAP.md, done

    def __init__(self):
        super().__init__(objectName="tasks")
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 6, 12, 6)
        self.head = QPushButton("Zadania", objectName="nav")
        self.head.clicked.connect(lambda: self.list.setVisible(not self.list.isVisible()))
        v.addWidget(self.head)
        self.list = QListWidget()
        self.list.setMaximumHeight(150)
        self.list.itemChanged.connect(self._changed)
        v.addWidget(self.list)
        self.hide()

    def set_tasks(self, tasks):
        self.list.blockSignals(True)
        self.list.clear()
        for line, done, text in tasks:
            it = QListWidgetItem(text)
            it.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if done else Qt.CheckState.Unchecked)
            it.setData(Qt.ItemDataRole.UserRole, line)
            self.list.addItem(it)
        self.list.blockSignals(False)
        self.list.setFixedHeight(min(150, 32 * len(tasks) + 4))
        self.head.setText("Zadania z ROADMAP.md · %d/%d  ▾" % (sum(d for _, d, _ in tasks), len(tasks)))
        self.setVisible(bool(tasks))

    def _changed(self, item):
        self.toggled.emit(item.data(Qt.ItemDataRole.UserRole), item.checkState() == Qt.CheckState.Checked)


class MentionList(QListWidget):
    """Suggestions for @file, shown above the input."""
    chosen = pyqtSignal(str)

    def __init__(self):
        super().__init__(objectName="mentions")
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.itemClicked.connect(lambda it: self.chosen.emit(it.text()))
        self.hide()

    def show_matches(self, names: list):
        self.clear()
        self.addItems(names)
        if names:
            self.setCurrentRow(0)
            self.setFixedHeight(min(8, len(names)) * 32 + 8)
        self.setVisible(bool(names))

    def key(self, key) -> bool:
        """Handle navigation keys typed in the input. True if consumed."""
        if self.isHidden():
            return False
        if key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            step = 1 if key == Qt.Key.Key_Down else -1
            self.setCurrentRow((self.currentRow() + step) % self.count())
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab):
            self.chosen.emit(self.currentItem().text())
        elif key == Qt.Key.Key_Escape:
            self.hide()
        else:
            return False
        return True


class ContextPanel(QWidget):
    """Settings: when to summarize the older part of a chat (saved immediately)."""

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        form = QFormLayout(self)
        form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        self.mode = QComboBox()
        self.mode.addItem("Automatycznie", "auto")
        self.mode.addItem("Tylko ręcznie (przycisk „Streść”)", "manual")
        self.mode.setCurrentIndex(max(0, self.mode.findData(cfg.data["compact_mode"])))
        self.at = QSpinBox()
        self.at.setRange(40, 95)
        self.at.setSuffix(" % kontekstu")
        self.at.setValue(int(cfg.data["compact_at"]))
        form.addRow("Kompakcja", self.mode)
        form.addRow("Próg automatycznej", self.at)
        info = QLabel("Starsza część czatu jest zastępowana dla modelu streszczeniem. Na ekranie i na dysku zostaje całość.")
        info.setWordWrap(True)
        form.addRow(info)
        self.mode.currentIndexChanged.connect(self._save)
        self.at.valueChanged.connect(self._save)

    def _save(self, *_):
        self.cfg.data["compact_mode"] = self.mode.currentData()
        self.cfg.data["compact_at"] = self.at.value()
        self.cfg.save()


class ToolsPanel(QWidget):
    """Settings: external programs (saved immediately)."""

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        v = QVBoxLayout(self)
        v.setAlignment(Qt.AlignmentFlag.AlignTop)
        v.addWidget(QLabel("Blender (puste = wykryj automatycznie)"))
        self.blender = QLineEdit(cfg.data.get("blender", ""))
        v.addWidget(PathField(self.blender))
        self.found = QLabel("")
        self.found.setWordWrap(True)
        v.addWidget(self.found)
        self.blender.textChanged.connect(self._save)
        v.addWidget(QLabel("Folder ComfyUI (puste = ~/ComfyUI)"))
        self.comfy = QLineEdit(cfg.data.get("comfy_dir", ""))
        v.addWidget(PathField(self.comfy, directories=True))
        self.comfy.textChanged.connect(self._save)
        self.notify = QCheckBox("Powiadomienia systemowe (długa odpowiedź, czekająca zgoda, gotowy obraz)")
        self.notify.setChecked(bool(cfg.data.get("notify", True)))
        self.tray = QCheckBox("Zamknięcie okna chowa Grafit do zasobnika (model zostaje w pamięci)")
        self.tray.setChecked(bool(cfg.data.get("close_to_tray")))
        for box in (self.notify, self.tray):
            v.addWidget(box)
            box.toggled.connect(self._save)
        self._show()

    def _show(self):
        path = find_blender(self.cfg.data.get("blender", ""))
        self.found.setText("Używany: %s" % path if path else "Nie znaleziono Blendera. Zainstaluj go albo wskaż plik.")

    def _save(self, *_):
        self.cfg.data["blender"] = self.blender.text().strip()
        self.cfg.data["comfy_dir"] = self.comfy.text().strip()
        self.cfg.data["notify"] = self.notify.isChecked()
        self.cfg.data["close_to_tray"] = self.tray.isChecked()
        self.cfg.save()
        self._show()


class InternetPanel(QWidget):
    """Settings: web access for the model (saved immediately)."""

    def __init__(self, cfg):
        super().__init__()
        self.cfg, web = cfg, cfg.data["web"]
        v = QVBoxLayout(self)
        v.setAlignment(Qt.AlignmentFlag.AlignTop)
        v.addWidget(QLabel("Dostęp modelu do internetu"))
        self.mode = QComboBox()
        for label, value in (("Wyłączony", "off"), ("Pytaj o każde zapytanie", "ask"),
                             ("Tylko dozwolone domeny (bez pytania)", "allowed")):
            self.mode.addItem(label, value)
        self.mode.setCurrentIndex(max(0, self.mode.findData(web.get("mode"))))
        v.addWidget(self.mode)
        v.addWidget(QLabel("Dozwolone domeny (po przecinku)"))
        self.allowed = QLineEdit(", ".join(web.get("allowed", [])))
        self.allowed.setPlaceholderText("docs.python.org, docs.unity3d.com, github.com")
        v.addWidget(self.allowed)
        v.addWidget(QLabel("Własny SearXNG (puste = DuckDuckGo)"))
        self.searx = QLineEdit(web.get("searx", ""))
        self.searx.setPlaceholderText("http://127.0.0.1:8888")
        v.addWidget(self.searx)
        info = QLabel("Zapytania i adresy opuszczają komputer. Po skorzystaniu z sieci w czacie zmiany w plikach "
                      "i testy zawsze wymagają Twojej zgody.")
        info.setWordWrap(True)
        v.addWidget(info)
        self.mode.currentIndexChanged.connect(self._save)
        self.allowed.textChanged.connect(self._save)
        self.searx.textChanged.connect(self._save)

    def _save(self, *_):
        self.cfg.data["web"] = {"mode": self.mode.currentData(), "searx": self.searx.text().strip(),
                                "allowed": [d.strip() for d in self.allowed.text().split(",") if d.strip()]}
        self.cfg.save()


class RemotePanel(QWidget):
    """Settings: optional OpenAI-compatible network model (saved immediately)."""

    def __init__(self, cfg):
        super().__init__()
        self.cfg, r = cfg, cfg.data["remote"]
        form = QFormLayout(self)
        form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        self.url = QLineEdit(r.get("url", ""))
        self.url.setPlaceholderText("https://…/v1")
        self.model = QLineEdit(r.get("model", ""))
        self.key = QLineEdit(r.get("key", ""))
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.context = QSpinBox()
        self.context.setRange(2048, 2_000_000)
        self.context.setSingleStep(1024)
        self.context.setValue(int(r.get("context", 32768)))
        for label, w in (("Adres API", self.url), ("Nazwa modelu", self.model), ("Klucz API", self.key),
                         ("Kontekst (tokeny)", self.context)):
            form.addRow(label, w)
        info = QLabel("Przełącznik „Lokalny / Sieciowy” pojawi się przy polu czatu. W trybie sieciowym treść czatu "
                      "i czytane pliki są wysyłane na ten serwer. Klucz zapisuje się w pliku konfiguracji "
                      "(dostęp tylko dla Twojego konta), bez szyfrowania.")
        info.setWordWrap(True)
        form.addRow(info)
        for w in (self.url, self.model, self.key):
            w.textChanged.connect(self._save)
        self.context.valueChanged.connect(self._save)

    def _save(self, *_):
        self.cfg.data["remote"] = {"url": self.url.text().strip(), "model": self.model.text().strip(),
                                   "key": self.key.text().strip(), "context": self.context.value()}
        self.cfg.save()
