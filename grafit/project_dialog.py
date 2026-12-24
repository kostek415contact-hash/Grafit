"""Open-project dialog: recent projects, folder picker, detected info and per-project rules."""
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QVBoxLayout)

from .project import Project, is_unity, suggest_commands
from .widgets import PathField


class ProjectDialog(QDialog):
    def __init__(self, cfg, current: Project | None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Otwórz projekt")
        self.cfg = cfg
        self.root = None
        self.rules = None
        self._project = None

        self.recent = QListWidget()
        self.recent.setMaximumHeight(130)
        for r in cfg.data.get("recent_projects", []):
            if Path(r).is_dir():
                it = QListWidgetItem("%s\n%s" % (Path(r).name, r))
                it.setData(Qt.ItemDataRole.UserRole, r)
                self.recent.addItem(it)
        self.recent.itemClicked.connect(lambda it: self.path.setText(it.data(Qt.ItemDataRole.UserRole)))
        self.path = QLineEdit(str(current.root) if current else "")
        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.ignore = QLineEdit()
        self.log = QLineEdit()
        self.log.setPlaceholderText("opcjonalnie: log builda, serwera, aplikacji (tylko odczyt)")
        self.test_cmd = QLineEdit()
        self.build_cmd = QLineEdit()
        self.commands = {}
        self.path.textChanged.connect(self._detect)

        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("OSTATNIE PROJEKTY"))
        lay.addWidget(self.recent)
        lay.addWidget(QLabel("FOLDER PROJEKTU"))
        self.path_field = PathField(self.path, directories=True)
        lay.addWidget(self.path_field)
        lay.addWidget(self.info)
        lay.addWidget(QLabel("FOLDERY UKRYTE PRZED WYSZUKIWANIEM (po przecinku)"))
        lay.addWidget(self.ignore)
        lay.addWidget(QLabel("PLIK LOGU DLA NARZĘDZIA read_log"))
        lay.addWidget(PathField(self.log))
        lay.addWidget(QLabel("POLECENIE TESTÓW (uruchamiane w folderze projektu, zawsze za Twoją zgodą)"))
        lay.addWidget(self.test_cmd)
        lay.addWidget(QLabel("POLECENIE BUILDA"))
        lay.addWidget(self.build_cmd)
        self.docs = QCheckBox("Twórz i aktualizuj CLAUDE.md, ROADMAP.md i API_SUMMARY.md w projekcie")
        lay.addWidget(self.docs)
        lay.addStretch(1)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.button(QDialogButtonBox.StandardButton.Ok).setText("Otwórz projekt")
        btns.button(QDialogButtonBox.StandardButton.Cancel).setText("Anuluj")
        btns.accepted.connect(self._ok)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)
        self._detect()

    def _detect(self, *_):
        text = self.path.text().strip()
        p = Path(text).expanduser()
        self._project = None
        self.ignore.clear()
        self.log.clear()
        if not text or not p.is_dir():
            self.info.setText("Wskaż istniejący folder.")
            return
        try:
            proj = Project(p)
        except (OSError, ValueError) as e:
            self.info.setText(str(e))
            return
        self._project = proj
        n, _txt = proj.notes()
        msg = "Wykryto: %s · notatki: %s\nModel widzi tylko pliki w tym folderze." % (
            proj.kind, n or "brak (PROJECT.md / AGENTS.md / CLAUDE.md)")
        if is_unity(proj.root):
            msg += " Sceny, prefaby, .meta, .asset i ProjectSettings są zablokowane przed zmianami."
        self.info.setText(msg)
        self.ignore.setText(", ".join(proj.rules["ignore_dirs"]))
        self.log.setText(proj.rules["log_path"])
        saved = self.cfg.data["commands"].get(str(proj.root))
        cmds = saved if saved is not None else suggest_commands(proj.root)
        self.test_cmd.setText(cmds.get("test", ""))
        self.build_cmd.setText(cmds.get("build", ""))
        self.docs.setChecked(bool(proj.rules["docs"]))

    def _ok(self):
        proj = self._project
        if proj is None:
            return
        r = proj.rules
        r["ignore_dirs"] = [x.strip().strip("/") for x in self.ignore.text().split(",") if x.strip()]
        r["log_path"] = str(Path(self.log.text().strip()).expanduser()) if self.log.text().strip() else ""
        r["docs"] = self.docs.isChecked()
        self.commands = {"test": self.test_cmd.text().strip(), "build": self.build_cmd.text().strip()}
        self.cfg.data["commands"][str(proj.root)] = self.commands
        self.root = str(proj.root)
        self.rules = r
        self.accept()
