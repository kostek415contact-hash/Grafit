"""The preview view: everything the model has made, large, inside the main window."""
from PyQt6.QtCore import QProcess, QUrl, Qt
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QStackedWidget,
                             QVBoxLayout)

from ...core.i18n import tr
from ...modes import catalog, props, results
from ...modes.pcb import design as pcb
from ...modes.pcb import production
from ...system import autotest
from ...workspace.project import Project, ToolError
from ..hubparts import background, button, label
from ..meshview import MeshView
from ..zoomview import ZoomView

FILTERS = ((tr("Wszystko"), None), (tr("Płytki"), catalog.BOARD), (tr("Schematy"), catalog.SCHEMATIC),
           (tr("Modele 3D"), catalog.MODEL), (tr("Obrazy"), catalog.PICTURE))
ICONS = {catalog.BOARD: "▦", catalog.SCHEMATIC: "⎓", catalog.MODEL: "◆", catalog.PICTURE: "▣"}


class PreviewPage(QDialog):
    def __init__(self, win, path: str = ""):
        super().__init__(win)
        self.win, self.all, self.shown, self.kind = win, [], [], None
        self.converter = None
        self.tested = None              # the folder of test results, while it is being looked at
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.chips = []
        for text, kind in FILTERS:
            b = button(text, lambda _=False, k=kind: self.pick_kind(k), "view")
            b.setCheckable(True)
            row.addWidget(b)
            self.chips.append(b)
        self.btn_tests = button(tr("Wyniki testów"), lambda: self.show_tests(self.btn_tests.isChecked()), "view",
                                tr("Płytki, modele i obrazy z ostatnich testów automatycznych"))
        self.btn_tests.setCheckable(True)
        self.btn_tests.setVisible(results.latest(autotest.folder()) is not None)
        row.addWidget(self.btn_tests)
        row.addStretch(1)
        row.addWidget(button(tr("Odśwież"), lambda _=False: self.refresh(), "chip"))
        v.addLayout(row)

        middle = QHBoxLayout()
        self.list = QListWidget()
        self.list.setFixedWidth(240)
        self.list.currentRowChanged.connect(self.show_item)
        middle.addWidget(self.list)
        right = QVBoxLayout()
        bar = QHBoxLayout()
        self.btn_out = button("−", lambda _=False: self.zoom(1 / 1.4), "iconbtn", tr("Pomniejsz"))
        self.btn_in = button("+", lambda _=False: self.zoom(1.4), "iconbtn", tr("Powiększ"))
        self.btn_fit = button(tr("Całość"), lambda _=False: self.fit(), "chip")
        self.btn_wire = button(tr("Siatka"), lambda: self.wire(self.btn_wire.isChecked()), "chip", tr("Pokaż krawędzie trójkątów"))
        self.btn_wire.setCheckable(True)
        self.btn_3d = button(tr("Przygotuj model 3D"), lambda _=False: self.convert(), "primary",
                             tr("Blender przerobi FBX na prostą siatkę do obracania"))
        self.btn_make = button(tr("Pliki produkcyjne"), lambda _=False: self.make_production(), "primary",
                               tr("Gerbery i wiercenia w zipie, pozycje części i lista zakupów"))
        self.btn_board3d = button(tr("Płytka w 3D"), lambda _=False: self.board_3d(), "chip",
                                  tr("Obracany widok płytki z elementami (wysokości są przybliżone)"))
        for w in (self.btn_out, self.btn_in, self.btn_fit, self.btn_wire, self.btn_3d, self.btn_board3d,
                  self.btn_make):
            bar.addWidget(w)
        bar.addStretch(1)
        self.btn_open = button(tr("Otwórz plik"), lambda _=False: self.open_file(), "chip")
        self.btn_folder = button(tr("Pokaż w folderze"), lambda _=False: self.open_folder(), "chip")
        bar.addWidget(self.btn_open)
        bar.addWidget(self.btn_folder)
        right.addLayout(bar)
        self.stack = QStackedWidget()
        self.flat, self.mesh = ZoomView(), MeshView()
        self.stack.addWidget(self.flat)
        self.stack.addWidget(self.mesh)
        right.addWidget(self.stack, 1)
        self.status = label("", "muted", True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        right.addWidget(self.status)
        ask = QHBoxLayout()
        self.wish = QLineEdit(placeholderText=tr("Napisz, co poprawić…"))
        self.wish.returnPressed.connect(self.to_chat)
        ask.addWidget(self.wish, 1)
        self.btn_ask = button(tr("Do czatu"), lambda _=False: self.to_chat(), "primary",
                              tr("Wstawia polecenie z tym plikiem do pola czatu; wysyłasz sam"))
        ask.addWidget(self.btn_ask)
        right.addLayout(ask)
        middle.addLayout(right, 1)
        v.addLayout(middle, 1)
        self.refresh(path)

    @property
    def project(self):
        return self.tested or self.win.projects.project

    def show_tests(self, on: bool):
        run = results.latest(autotest.folder()) if on else None
        try:
            self.tested = Project(run) if run else None
        except (OSError, ValueError) as e:
            self.status.setText(str(e))
        self.btn_tests.setChecked(self.tested is not None)
        for w in (self.wish, self.btn_ask):          # these files are not in the open project's chat
            w.setVisible(self.tested is None)
        self.list.setCurrentRow(-1)
        self.refresh()

    def current(self):
        row = self.list.currentRow()
        return self.shown[row] if 0 <= row < len(self.shown) else None

    def refresh(self, path: str = ""):
        keep = path or (str(self.current().file) if self.current() else "")
        self.all = catalog.items(self.project.root) if self.project else []
        self.fill(keep)

    def pick_kind(self, kind):
        self.kind = kind
        self.fill(str(self.current().file) if self.current() else "")

    def fill(self, keep: str = ""):
        for chip, (_text, kind) in zip(self.chips, FILTERS):
            chip.setChecked(kind == self.kind)
        self.shown = [i for i in self.all if self.kind in (None, i.kind)]
        self.list.blockSignals(True)
        self.list.clear()
        for item in self.shown:
            what = {catalog.BOARD: tr("płytka"), catalog.SCHEMATIC: tr("schemat")}.get(item.kind)
            name = "%s – %s" % (item.name, what) if what else item.name     # both carry the board's name
            if item.group:
                name = "%s · %s" % (item.group, name)
            it = QListWidgetItem("%s  %s" % (ICONS[item.kind], name))
            it.setToolTip(str(item.file.relative_to(self.project.root)))
            self.list.addItem(it)
        row = next((n for n, i in enumerate(self.shown) if keep in (str(i.file), str(i.mesh))), 0)
        self.list.setCurrentRow(row if self.shown else -1)
        self.list.blockSignals(False)
        self.show_item(self.list.currentRow())

    def show_item(self, _row: int = 0):
        item = self.current()
        three = bool(item and item.mesh)
        self.stack.setCurrentWidget(self.mesh if three else self.flat)
        self.mesh.show_file(item.mesh if three else None)
        picture = None
        if item and not three:
            picture = item.file
            if item.kind == catalog.MODEL:                        # no mesh yet: the rendered picture
                picture = self.project.root / item.group / ".grafit" / "previews" / (item.name + ".png")
        self.flat.show_file(picture if picture and picture.is_file() else None)
        self.btn_wire.setVisible(three)
        self.btn_3d.setVisible(bool(item and item.kind == catalog.MODEL and not three
                                    and item.file.suffix.lower() == ".fbx"))
        self.btn_make.setVisible(bool(item and item.board))
        self.btn_board3d.setVisible(bool(item and item.kind == catalog.BOARD and item.board))
        for b in (self.btn_out, self.btn_in, self.btn_fit, self.btn_open, self.btn_folder):
            b.setEnabled(bool(item))
        self.wish.setEnabled(bool(item))
        self.status.setText("" if self.project and self.all else
                            tr("Tu pojawią się płytki, schematy, modele 3D i obrazy z projektu.") if self.project else
                            tr("Wybierz projekt."))

    def zoom(self, factor: float):
        self.stack.currentWidget().zoom_by(factor)

    def fit(self):
        view = self.stack.currentWidget()
        view.reset() if view is self.mesh else view.fit()

    def wire(self, on: bool):
        self.mesh.wire = on
        self.mesh.update()

    def open_file(self):
        if self.current():
            item = self.current()
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(item.board if item.kind == catalog.BOARD and item.board
                                                             else item.file)))

    def open_folder(self):
        if self.current():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.current().file.parent)))

    def to_chat(self):
        item = self.current()
        if not item:
            return
        wish = self.wish.text().strip()
        mention = "@%s " % self.project.rel(item.source) if item.source else "%s: " % item.name
        win = self.win
        win.pages.close_page()
        win.ui.input.setPlainText(mention + wish)
        win.ui.input.moveCursor(win.ui.input.textCursor().MoveOperation.End)
        win.ui.input.setFocus()

    # ---------- a mesh for an older FBX
    def convert(self):
        item = self.current()
        if not item or self.converter:
            return
        blender = props.find_blender(self.win.cfg.data.get("blender", ""))
        if not blender:
            self.status.setText(tr("Nie znaleziono Blendera: Ustawienia → Narzędzia."))
            return
        obj = self.project.root / item.group / ".grafit" / "previews" / (item.name + ".obj")
        try:
            self.project.ensure_kod()
            self.project.resolve(str(obj))
            obj.parent.mkdir(parents=True, exist_ok=True)
        except (ToolError, OSError) as e:
            self.status.setText(str(e))
            return
        self.status.setText(tr("Blender przygotowuje model 3D…"))
        process = self.converter = QProcess(self)

        def done(code, _status=None):
            self.converter = None
            process.deleteLater()
            self.refresh(str(item.file))
            if code != 0 or not obj.is_file():
                self.status.setText(tr("Blender nie przerobił tego pliku (kod %d).") % code)
        process.finished.connect(done)
        process.errorOccurred.connect(lambda e: e == QProcess.ProcessError.FailedToStart and done(127))
        process.start("bash", ["-c", props.convert_command(blender, item.file, obj, props.sandbox_works())])

    # ---------- the board as a solid
    def board_3d(self):
        item = self.current()
        if not item or not item.board or not item.board.is_file():
            return
        obj = self.project.root / item.group / ".grafit" / "previews" / (item.board.stem + "-3d.obj")
        try:
            self.project.ensure_kod()
            obj.parent.mkdir(parents=True, exist_ok=True)
            self.project.resolve(str(obj))
            self.project.resolve(str(obj.with_suffix(".mtl")))
        except (ToolError, OSError) as e:
            self.status.setText(str(e))
            return
        self.btn_board3d.setEnabled(False)
        self.status.setText(tr("KiCad przygotowuje model 3D płytki…"))

        def done(why, error):
            self.btn_board3d.setEnabled(True)
            if why or error:
                self.status.setText(tr("Nie powstał model 3D: %s") % (why or error))
                return
            self.kind = catalog.MODEL
            self.refresh(str(obj))
        background(self, done, pcb.model, item.board, obj)

    # ---------- files for ordering the board
    def make_production(self):
        item = self.current()
        if not item or not item.board:
            return
        try:
            self.project.resolve(str(item.board.parent / "produkcja"))
        except (ToolError, OSError) as e:
            self.status.setText(str(e))
            return
        self.btn_make.setEnabled(False)
        self.status.setText(tr("KiCad zapisuje pliki produkcyjne…"))

        def done(result, error):
            self.btn_make.setEnabled(True)
            self.status.setText(tr("Nie powstały pliki produkcyjne: %s") % error if error else describe(result))
        background(self, done, production.export, item.board)


def describe(result: dict) -> str:
    lines = [tr("Zapisane w %s:") % result["folder"]] + ["· " + f.rsplit("/", 1)[-1] for f in result["files"]]
    if result["errors"]:
        lines.append(tr("UWAGA: DRC zgłasza błędy (%d). Popraw płytkę przed zamówieniem.") % result["errors"])
    lines += result["warnings"]
    lines.append(tr("Przed zamówieniem sprawdź płytkę i numery nóżek z kartami katalogowymi."))
    return "\n".join(lines)
