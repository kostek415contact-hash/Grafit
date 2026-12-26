"""Make a copy of settings and chats, or bring one back. Everything stays in this window."""
import json
import zipfile

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QListWidget, QListWidgetItem, QVBoxLayout

from ...system import backup
from ..hubparts import button, label
from ...core.i18n import tr


class BackupPage(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win, self.armed, self.restored = win, None, False
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(label(tr("Kopia zawiera ustawienia, profile modeli i czaty. Tokenów, kluczy i zgód na programy "
                          "pluginów w niej nie ma. Pliki są w %s") % backup.folder(), "muted", True))
        v.addWidget(button(tr("Zrób kopię teraz"), self.make, "primary"))
        self.list = QListWidget(objectName="sections")
        self.list.currentItemChanged.connect(lambda *_: self._disarm())
        v.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.btn_restore = button(tr("Przywróć zaznaczoną"), self.restore)
        self.btn_restart = button(tr("Uruchom Grafit ponownie"), win.pages.restart, "primary")
        self.btn_restart.hide()
        row.addWidget(self.btn_restore)
        row.addWidget(self.btn_restart)
        row.addStretch(1)
        v.addLayout(row)
        self.status = label("", "muted", True)
        v.addWidget(self.status)
        self.refresh()

    def refresh(self):
        self.list.clear()
        for path in backup.copies():
            item = QListWidgetItem(path.name)
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            self.list.addItem(item)
        self.btn_restore.setEnabled(bool(self.list.count()))

    def _disarm(self):
        self.armed = None
        self.btn_restore.setText(tr("Przywróć zaznaczoną"))

    def make(self):
        try:
            path = backup.make(self.win.cfg, self.win.store)
        except OSError as e:
            self.status.setText(tr("Nie zapisano kopii: %s") % e)
            return
        self.refresh()
        self.status.setText(tr("Zapisano %s") % path)

    def restore(self):
        item = self.list.currentItem()
        if not item:
            self.status.setText(tr("Zaznacz kopię na liście."))
            return
        if self.win.switches.busy:
            self.status.setText(tr("Poczekaj, aż model skończy pracę."))
            return
        path = item.data(Qt.ItemDataRole.UserRole)
        if self.armed != path:
            self.armed = path
            self.btn_restore.setText(tr("Zastąpić ustawienia? Kliknij jeszcze raz"))
            return
        self._disarm()
        try:
            added = backup.restore(self.win.cfg, self.win.store, path)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile, json.JSONDecodeError) as e:
            self.status.setText(tr("Nie przywrócono: %s") % e)
            return
        self.restored = True
        self.btn_restart.show()
        self.status.setText(tr("Przywrócono ustawienia i %d brakujących czatów. Uruchom Grafit ponownie.") % added)
