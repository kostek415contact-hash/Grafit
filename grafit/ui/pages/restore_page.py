"""The list of restore points of the open project."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QListWidget, QListWidgetItem, QVBoxLayout

from ...workspace import restore
from ..hubparts import button, label
from ...core.i18n import tr


class RestorePage(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win, self.armed = win, ""
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(label(tr("Każde zadanie, w którym model zmienił pliki, ma tu punkt. Przywrócenie cofa pliki "
                          "do stanu sprzed tego zadania. Obecny stan też zostaje zapisany."), "muted", True))
        self.list = QListWidget(objectName="sections")
        self.list.currentItemChanged.connect(lambda *_: self._disarm())
        v.addWidget(self.list, 1)
        self.btn = button(tr("Przywróć pliki sprzed tego zadania"), self.restore, "primary")
        v.addWidget(self.btn)
        self.status = label("", "muted", True)
        v.addWidget(self.status)
        self.refresh()

    def refresh(self):
        self.list.clear()
        for pid, when, title, files in restore.points(self.win.projects.project) if self.win.projects.project else []:
            item = QListWidgetItem("%s   %s\n%s" % (when, title, ", ".join(files[:4]) + (" …" if len(files) > 4 else "")))
            item.setData(Qt.ItemDataRole.UserRole, pid)
            self.list.addItem(item)
        self.btn.setEnabled(bool(self.list.count()))
        if not self.win.projects.project:
            self.status.setText(tr("Najpierw otwórz projekt."))

    def _disarm(self):
        self.armed = ""
        self.btn.setText(tr("Przywróć pliki sprzed tego zadania"))

    def restore(self):
        item = self.list.currentItem()
        if not item:
            self.status.setText(tr("Zaznacz punkt na liście."))
            return
        if self.win.switches.busy:
            self.status.setText(tr("Poczekaj, aż model skończy pracę."))
            return
        pid = item.data(Qt.ItemDataRole.UserRole)
        if self.armed != pid:
            self.armed = pid
            self.btn.setText(tr("Na pewno? Kliknij jeszcze raz"))
            return
        self._disarm()
        try:
            done, problems = restore.restore(self.win.projects.project, pid)
        except (OSError, ValueError) as e:
            self.status.setText(tr("Nie przywrócono: %s") % e)
            return
        self.win.projects._update_summary()
        self.win.changes._refresh_tasks()
        self.refresh()
        self.status.setText(tr("Przywrócono plików: %d.%s") % (done, tr(" Pominięte: %s") % "; ".join(problems)
                                                          if problems else ""))
