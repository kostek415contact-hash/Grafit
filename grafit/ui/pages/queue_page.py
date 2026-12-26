"""The task queue: write what is to be done, then leave."""
from PyQt6.QtCore import Qt, QTime
from PyQt6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QListWidget, QListWidgetItem, QPlainTextEdit,
                             QTimeEdit, QVBoxLayout)

from ...core.i18n import tr
from ...system import taskqueue
from ..hubparts import button, label


class QueuePage(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(label(tr("Model robi zadania po kolei, każde w osobnym czacie. Zmiany w plikach wchodzą bez "
                             "pytania (cofniesz je w Punktach przywracania). Pliki chronione zostają zablokowane, "
                             "internet jest wyłączony, a na inne pytania odpowiedź brzmi „nie”."), "muted", True))
        row = QHBoxLayout()
        self.text = QPlainTextEdit(placeholderText=tr("Opisz jedno zadanie…"))
        self.text.setFixedHeight(80)
        row.addWidget(self.text, 1)
        row.addWidget(button(tr("Dodaj do kolejki"), lambda _=False: self.add(), "primary"), 0, Qt.AlignmentFlag.AlignBottom)
        v.addLayout(row)
        project = win.projects.project
        v.addWidget(label(tr("Nowe zadania dotyczą projektu: %s") % (project.name if project else tr("brak")), "muted"))
        self.list = QListWidget()
        self.list.setWordWrap(True)
        v.addWidget(self.list, 1)
        row = QHBoxLayout()
        for text, slot in (("↑", lambda _=False: self.move(-1)), ("↓", lambda _=False: self.move(1)),
                           (tr("Usuń"), lambda _=False: self.remove()),
                           (tr("Usuń zrobione"), lambda _=False: self.clear_done())):
            row.addWidget(button(text, slot, "chip"))
        row.addStretch(1)
        v.addLayout(row)
        self.run_code = QCheckBox(tr("Uruchamiaj testy projektu i Blendera (kod modelu wykona się na komputerze)"))
        self.sleep_after = QCheckBox(tr("Po wszystkim uśpij model (zwolni VRAM)"))
        v.addWidget(self.run_code)
        v.addWidget(self.sleep_after)
        row = QHBoxLayout()
        row.addStretch(1)
        self.when = QTimeEdit(QTime(2, 0))
        self.when.setDisplayFormat("HH:mm")
        self.btn_later = button("", lambda _=False: self.later(), "chip")
        row.addWidget(self.when)
        row.addWidget(self.btn_later)
        self.btn_start = button(tr("Uruchom kolejkę"), lambda _=False: self.start(), "primary")
        row.addWidget(self.btn_start)
        v.addLayout(row)
        self.status = label("", "muted", True)
        v.addWidget(self.status)
        self._show_plan()
        self.refresh()

    def refresh(self, select: str = ""):
        self.list.clear()
        for r in taskqueue.load():
            name = r["project"].rsplit("/", 1)[-1] if r["project"] else tr("bez projektu")
            text = "%s  [%s]  %s%s" % (taskqueue.MARKS[r["state"]], name, " ".join(r["text"].split())[:200],
                                       "  — " + r["result"] if r["result"] else "")
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, r["id"])
            item.setToolTip(r["text"])
            self.list.addItem(item)
            if r["id"] == select:
                self.list.setCurrentItem(item)

    def selected(self) -> str:
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else ""

    def add(self):
        text = self.text.toPlainText().strip()
        if not text:
            return
        project = self.win.projects.project
        taskqueue.add(text, str(project.root) if project else "")
        self.text.clear()
        self.refresh()

    def move(self, step: int):
        ident = self.selected()
        if ident:
            taskqueue.move(ident, step)
            self.refresh(ident)

    def remove(self):
        if self.selected():
            taskqueue.remove(self.selected())
            self.refresh()

    def clear_done(self):
        taskqueue.save([r for r in taskqueue.load() if r["state"] != taskqueue.DONE])
        self.refresh()

    def _show_plan(self):
        planned = self.win.taskrunner.planned
        self.btn_later.setText(tr("Anuluj start o %s") % planned if planned else tr("Uruchom o tej godzinie"))
        self.when.setEnabled(not planned)

    def later(self):
        runner = self.win.taskrunner
        if runner.planned:
            runner.cancel()
            self.status.setText("")
        else:
            why = runner.blocker()
            if why:
                self.status.setText(why)
                return
            time = self.when.time()
            runner.schedule(time.hour(), time.minute(), self.run_code.isChecked(), self.sleep_after.isChecked())
            self.status.setText(tr("Kolejka wystartuje o %s. Nie zamykaj Grafita.") % runner.planned)
        self._show_plan()

    def start(self):
        why = self.win.taskrunner.blocker()
        if why:
            self.status.setText(why)
            return
        self.win.taskrunner.start(self.run_code.isChecked(), self.sleep_after.isChecked())
