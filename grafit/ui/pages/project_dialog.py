"""Project page: your projects as cards on the left, the chosen one's settings on the right."""
from pathlib import Path

from PyQt6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLineEdit, QSizePolicy, QVBoxLayout, QWidget

from ..hubparts import Avatar, button, hub_card, label, scroller
from ...workspace.project import Project, is_unity, suggest_commands
from ..rows import Switch
from ..widgets import PathField
from ...core.i18n import tr


def _setting(title: str, help_text: str, control: QWidget) -> QFrame:
    """One card: what it is, what it does, and the control."""
    card = QFrame(objectName="setcard")
    v = QVBoxLayout(card)
    v.setContentsMargins(14, 11, 14, 12)
    v.setSpacing(4)
    v.addWidget(label(title, "modelname"))
    v.addWidget(label(help_text, "muted", True))
    v.addWidget(control)
    return card


class ProjectDialog(QDialog):
    def __init__(self, cfg, current: Project | None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Otwórz projekt"))
        self.cfg, self.win = cfg, parent
        self.current = str(current.root) if current else ""
        self.root = None
        self.rules = None
        self._project = None
        self.cards, self.removers = {}, {}

        self.path = QLineEdit(placeholderText=tr("np. ~/Projekty/moja-gra"))
        self.info = label("", "muted", True)
        self.ignore = QLineEdit(placeholderText="node_modules, build, …")
        self.log = QLineEdit(placeholderText=tr("opcjonalnie"))
        self.test_cmd = QLineEdit(placeholderText=tr("np. pytest -q, npm test, cargo test (puste = brak)"))
        self.build_cmd = QLineEdit(placeholderText=tr("np. npm run build, cargo build (puste = brak)"))
        self.docs = Switch(tr("Twórz i aktualizuj CLAUDE.md, ROADMAP.md i API_SUMMARY.md"))
        self.commands = {}
        self.path_field = PathField(self.path, directories=True)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(18)

        left = QWidget()
        left.setFixedWidth(320)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        head.addWidget(label(tr("Twoje projekty"), "section"), 1)
        self.btn_add = button(tr("+  Dodaj folder"), self.add_folder)
        head.addWidget(self.btn_add)
        lv.addLayout(head)
        self.list_area = scroller()
        lv.addWidget(self.list_area, 1)
        outer.addWidget(left)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        body = QWidget()
        bv = QVBoxLayout(body)
        bv.setContentsMargins(0, 0, 8, 0)
        bv.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(12)
        self.picture = QHBoxLayout()
        top.addLayout(self.picture)
        names = QVBoxLayout()
        self.name = label("", "bigname")
        self.name.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        names.addWidget(self.name)
        self.tags = QHBoxLayout()
        names.addLayout(self.tags)
        top.addLayout(names, 1)
        bv.addLayout(top)
        bv.addWidget(_setting(tr("Folder projektu"), tr("Model czyta i zmienia pliki tylko w tym folderze."),
                              self.path_field))
        bv.addWidget(self.info)
        self.options = QWidget()
        ov = QVBoxLayout(self.options)
        ov.setContentsMargins(0, 0, 0, 0)
        ov.setSpacing(8)
        ov.addWidget(label(tr("Praca modelu"), "section"))
        ov.addWidget(_setting(tr("Foldery pomijane przy szukaniu"),
                              tr("Nazwy po przecinku. Model ich nie przeszukuje, więc odpowiada szybciej."),
                              self.ignore))
        ov.addWidget(_setting(tr("Plik logu"), tr("Model może go przeczytać (tylko odczyt), np. błędy kompilacji."),
                              PathField(self.log)))
        ov.addWidget(_setting(tr("Dokumenty projektu"), tr("Notatki, plan i opis kodu, które model czyta i uzupełnia."),
                              self.docs))
        ov.addWidget(label(tr("Sprawdzanie zmian"), "section"))
        ov.addWidget(_setting(tr("Polecenie testów"),
                              tr("Uruchamiane w folderze projektu, zawsze za Twoją zgodą."), self.test_cmd))
        ov.addWidget(_setting(tr("Polecenie builda"), tr("Tak samo: dopiero po Twojej zgodzie."), self.build_cmd))
        bv.addWidget(self.options)
        bv.addStretch(1)
        area = scroller()
        area.setWidget(body)
        rv.addWidget(area, 1)
        foot = QHBoxLayout()
        foot.addStretch(1)
        self.ok = button(tr("Otwórz projekt"), self._ok, "primary")
        foot.addWidget(self.ok)
        rv.addLayout(foot)
        outer.addWidget(right, 1)

        self.path.textChanged.connect(self._detect)
        self._render_list()
        recent = self._recent()
        self.path.setText(self.current or (recent[0] if recent else ""))
        self._detect()

    # ---------- the list
    def _recent(self) -> list:
        return [r for r in self.cfg.data.get("recent_projects", []) if Path(r).is_dir()]

    def _render_list(self):
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 4, 0)
        v.setSpacing(8)
        self.cards, self.removers = {}, {}
        for root in self._recent():
            card, inner = hub_card(lambda root=root: self.path.setText(root))
            card.setToolTip(root)
            line = QHBoxLayout()
            line.setSpacing(10)
            line.addWidget(Avatar(Path(root).name, "", 36))
            text = QVBoxLayout()
            text.addWidget(label(Path(root).name, "modelname"))
            try:
                kind = Project(root).kind
            except (OSError, ValueError):
                kind = ""
            text.addWidget(label(kind + (tr("  ·  otwarty") if root == self.current else ""), "muted"))
            line.addLayout(text, 1)
            remove = self.removers[root] = button("✕", lambda root=root: self.forget(root), "iconbtn",
                                                  tr("Usuń z listy (pliki zostają na dysku)"))
            line.addWidget(remove)
            inner.addLayout(line)
            self.cards[root] = card
            v.addWidget(card)
        if not self.cards:
            v.addWidget(label(tr("Nie ma jeszcze projektów. Kliknij „+ Dodaj folder”."), "muted", True))
        v.addStretch(1)
        self.list_area.setWidget(box)
        self._mark()

    def _mark(self):
        chosen = str(self._project.root) if self._project else ""
        for root, card in self.cards.items():
            card.setProperty("active", root == chosen)
            card.style().unpolish(card)
            card.style().polish(card)

    def forget(self, root: str):
        self.cfg.data["recent_projects"] = [r for r in self.cfg.data.get("recent_projects", []) if r != root]
        self.cfg.save()
        self._render_list()
        chats = getattr(self.win, "chats", None)     # the page also works on its own
        if chats:
            chats._refresh_projects()

    def add_folder(self):
        self.path.clear()
        if self.path_field.tree is None or self.path_field.tree.isHidden():
            self.path_field.toggle()

    # ---------- the chosen project
    def _detect(self, *_):
        text = self.path.text().strip()
        p = Path(text).expanduser()
        self._project = None
        self.ignore.clear()
        self.log.clear()
        self._header(None)
        if not text or not p.is_dir():
            self.info.setText(tr("Wskaż istniejący folder."))
            return
        try:
            proj = Project(p)
        except (OSError, ValueError) as e:
            self.info.setText(str(e))
            return
        self._project = proj
        n, _txt = proj.notes()
        msg = tr("Wykryto: %s · notatki: %s\nModel widzi tylko pliki w tym folderze.") % (
            proj.kind, n or tr("brak (PROJECT.md / AGENTS.md / CLAUDE.md)"))
        if is_unity(proj.root):
            msg += tr(" Sceny, prefaby, .meta, .asset i ProjectSettings są zablokowane przed zmianami.")
        self.info.setText(msg)
        self._header(proj)
        self.ignore.setText(", ".join(proj.rules["ignore_dirs"]))
        self.log.setText(proj.rules["log_path"])
        saved = self.cfg.data["commands"].get(str(proj.root))
        cmds = saved if saved is not None else suggest_commands(proj.root)
        self.test_cmd.setText(cmds.get("test", ""))
        self.build_cmd.setText(cmds.get("build", ""))
        self.docs.setChecked(bool(proj.rules["docs"]))

    def _header(self, proj):
        """Name, picture and tags of the chosen project; the settings show only for a real folder."""
        for row in (self.picture, self.tags):
            while row.count():
                w = row.takeAt(0).widget()      # stretches have no widget
                if w:
                    w.hide()
                    w.deleteLater()
        self.options.setVisible(proj is not None)
        self.ok.setEnabled(proj is not None)
        self.name.setText(proj.name if proj else tr("Nowy projekt"))
        self.ok.setText(tr("Zapisz ustawienia") if proj and str(proj.root) == self.current else tr("Otwórz projekt"))
        if proj:
            self.picture.addWidget(Avatar(proj.name, "", 56))
            tags = [proj.kind]
            notes = proj.notes()[0]
            if notes:
                tags.append(tr("notatki: ") + notes)
            if is_unity(proj.root):
                tags.append(tr("pliki Unity chronione"))
            for t in tags:
                self.tags.addWidget(label(t, "tag"))
        self.tags.addStretch(1)
        self._mark()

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
