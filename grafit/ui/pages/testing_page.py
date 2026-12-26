"""Testing: check the programs, make the test project, go through the test list and save a report."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLineEdit, QListWidget, QPlainTextEdit,
                             QVBoxLayout, QWidget)

from ...system import health, report, testplan, testproject
from ..hubparts import background, button, label, scroller
from ...core.i18n import tr


class TestingPage(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win, self.cases, self.rows = win, testplan.load(), []
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)

        self.btn_auto = button(tr("Testuj automatycznie"), lambda _=False: self.win.autotest.ask_to_start(), "primary",
                               tr("Model sam wykonuje sześć zadań w osobnym folderze, a Grafit sprawdza wyniki."))
        first = QHBoxLayout()
        first.addWidget(self.btn_auto)
        first.addStretch(1)
        self.count = label("", "muted")
        first.addWidget(self.count)
        v.addLayout(first)
        top = QHBoxLayout()
        self.btn_check = button(tr("Sprawdź wszystko"), self.check, "chip")
        top.addWidget(self.btn_check)
        top.addWidget(button(tr("Otwórz projekt testowy"), self.open_test_project, "chip",
                             tr("Folder ~/Grafit-test. Istniejący nie jest zmieniany.")))
        self.btn_report = button(tr("Zapisz raport błędu"), self.save_report, "chip",
                                 tr("Jeden plik z logami i wersjami, bez czatów, haseł i tokenów."))
        top.addWidget(self.btn_report)
        top.addStretch(1)
        v.addLayout(top)
        self.status = label("", "", True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.status.hide()
        v.addWidget(self.status)

        middle = QHBoxLayout()
        self.list = QListWidget()
        self.list.setFixedWidth(300)
        self.list.currentRowChanged.connect(self.show_case)
        middle.addWidget(self.list)
        self.area = scroller()
        middle.addWidget(self.area, 1)
        v.addLayout(middle, 1)

        bottom = QHBoxLayout()
        self.note = QLineEdit(placeholderText=tr("Co poszło nie tak? (opcjonalnie)"))
        bottom.addWidget(self.note, 1)
        self.buttons = {}
        for key, text, style in (("skip", tr("Pomiń"), "chip"), ("bad", tr("Nie działa"), "chip"),
                                 ("ok", tr("Działa"), "primary")):
            self.buttons[key] = button(text, lambda _=False, k=key: self.mark(k), style)
            bottom.addWidget(self.buttons[key])
        v.addLayout(bottom)

        self.refresh()
        done = testplan.results()
        first = next((i for i, c in enumerate(self.cases) if c.ident not in done), 0)
        wanted = next((i for i, c in enumerate(self.cases) if c.ident == win.pages.test_case), first)
        if self.cases:
            self.list.setCurrentRow(wanted)
        else:
            self.count.setText(tr("Brak pliku docs/testy.md."))

    def refresh(self):
        done = testplan.results()
        row = self.list.currentRow()
        self.list.blockSignals(True)
        self.list.clear()
        for c in self.cases:
            mark = testplan.RESULTS.get(done.get(c.ident, {}).get("result"), "·")
            self.list.addItem("%s  %s  %s" % (mark, c.ident, c.title))
        self.list.setCurrentRow(row)
        self.list.blockSignals(False)
        self.count.setText(tr("Zrobione: %d z %d") % (sum(c.ident in done for c in self.cases), len(self.cases)))

    def show_case(self, row: int):
        if not 0 <= row < len(self.cases):
            return
        case = self.cases[row]
        self.win.pages.test_case = case.ident
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(8, 0, 8, 0)
        v.addWidget(label(case.section, "muted"))
        v.addWidget(label("%s  %s" % (case.ident, case.title), "section", True))
        body = label("\n".join(case.body).strip().replace("**", "").replace("`", ""), "", True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(body)
        for prompt in case.prompts:
            field = QPlainTextEdit(prompt, readOnly=True)
            field.setFixedHeight(min(150, 36 + 20 * (prompt.count("\n") + len(prompt) // 70)))
            v.addWidget(field)
            line = QHBoxLayout()
            line.addStretch(1)
            line.addWidget(button(tr("Kopiuj"), lambda _=False, t=prompt: QApplication.clipboard().setText(t)))
            line.addWidget(button(tr("Wstaw do czatu"), lambda _=False, t=prompt: self.insert(t), "primary"))
            v.addLayout(line)
        v.addStretch(1)
        self.area.setWidget(box)
        self.note.setText(testplan.results().get(case.ident, {}).get("note", ""))

    def insert(self, prompt: str):
        win = self.win
        win.pages.close_page()
        win.ui.input.setPlainText(prompt)
        win.ui.input.moveCursor(win.ui.input.textCursor().MoveOperation.End)
        win.ui.input.setFocus()

    def mark(self, result: str):
        row = self.list.currentRow()
        if not 0 <= row < len(self.cases):
            return
        testplan.mark(self.cases[row].ident, result, self.note.text())
        self.refresh()
        if row + 1 < len(self.cases):
            self.list.setCurrentRow(row + 1)

    def _say(self, text: str):
        self.status.setText(text)
        self.status.show()

    def check(self, then=None):
        self.btn_check.setEnabled(False)
        self._say(tr("Sprawdzam…"))

        def done(rows, error):
            self.btn_check.setEnabled(True)
            self.rows = rows or []
            self._say(health.text(self.rows) if not error else tr("Nie udało się sprawdzić: ") + str(error))
            if callable(then):
                then()
        background(self, done, health.check, dict(self.win.cfg.data))

    def save_report(self):
        def write():
            content = report.build(self.win.cfg.data, self.win.server.lines,
                                   testplan.summary(self.cases), self.rows)
            try:
                path = report.save(content)
            except OSError as e:
                self._say(tr("Nie zapisano raportu: %s") % e)
                return
            self._say(tr("Raport zapisany: %s") % path)
        self.check(then=write)

    def open_test_project(self):
        if self.win.switches.busy:
            self._say(tr("Poczekaj, aż model skończy pracę."))
            return
        try:
            path = testproject.create()
        except OSError as e:
            self._say(tr("Nie utworzono projektu testowego: %s") % e)
            return
        win = self.win
        win.projects.open_project(str(path))                        # this closes the page
        commands = win.cfg.data["commands"]
        if win.projects.project and not commands.get(win.switches._proj_key()):
            commands[win.switches._proj_key()] = {"test": "python3 check.py", "build": ""}
            win.cfg.save()
        win.pages.open_testing()
        win.ui.lbl_stats.setText(tr("Otwarty projekt testowy: %s") % path)
