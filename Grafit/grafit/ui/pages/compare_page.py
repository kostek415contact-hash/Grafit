"""Choose two models and a task."""
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QPlainTextEdit, QVBoxLayout

from ...core.i18n import tr
from ..hubparts import button, label
from ..rows import Combo


class ComparePage(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(label(tr("To samo zadanie dostają dwa modele, po kolei. Każdy pracuje na osobnej kopii projektu, "
                             "więc Twoje pliki zostają bez zmian. Na końcu dostajesz czas, tok/s, zmienione pliki "
                             "i odpowiedzi obok siebie."), "muted", True))
        models = win.models.model_files()
        row = QHBoxLayout()
        self.first, self.second = Combo(), Combo()
        for box, start in ((self.first, 0), (self.second, 1)):
            for m in models:
                box.addItem(m["name"], m["path"])
            box.setCurrentIndex(min(start, len(models) - 1))
            row.addWidget(box, 1)
        v.addLayout(row)
        self.task = QPlainTextEdit(placeholderText=tr("Opisz jedno zadanie…"))
        v.addWidget(self.task, 1)
        row = QHBoxLayout()
        self.status = label("", "muted", True)
        row.addWidget(self.status, 1)
        row.addWidget(button(tr("Porównaj"), lambda _=False: self.start(), "primary"))
        v.addLayout(row)
        if len(models) < 2:
            self.status.setText(tr("Potrzebne są co najmniej dwa modele w Centrum modeli."))

    def start(self):
        why = self.win.comparer.start(self.first.currentData() or "", self.second.currentData() or "",
                                      self.task.toPlainText())
        if why:
            self.status.setText(why)
