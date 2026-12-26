"""The named profiles of one model, as the settings page edits them (nothing is stored until "Zapisz")."""
import copy
import os

from PyQt6.QtWidgets import QMenu

from ...core import profile_files
from ...core.i18n import tr
from ...llm.discovery import SPLIT_RE


class ProfileActions:
    """For ModelSettingsDialog: works on self.drafts and self.current, and refills the page."""

    # --- profiles
    def _refresh_profile_list(self):
        self.profile_list.clear()
        self.profile_list.addItems([p["name"] for p in self.drafts])
        self.profile_list.insertSeparator(len(self.drafts))
        self.profile_list.addItem(tr("Ustawienia domyślne"), "defaults")
        self.profile_list.setCurrentIndex(self.current)
        self.btn_delete.setEnabled(len(self.drafts) > 1)

    def _chose(self, index: int):
        if self.profile_list.itemData(index) == "defaults":
            self.use_defaults()
        else:
            self.switch_profile(index)

    def use_defaults(self):
        """A profile holding the default values; it is created the first time it is asked for."""
        index = next((i for i, p in enumerate(self.drafts) if p["name"] == tr("Domyślne")), None)
        if index is None:
            self.add_profile(tr("Domyślne"))
            self._reset([k for k in self.widgets if k not in ("name", "remember")], True)
        else:
            self.switch_profile(index)

    def rename(self):
        self.name_edit.setVisible(self.name_edit.isHidden())
        if not self.name_edit.isHidden():
            self.name_edit.setFocus()
            self.name_edit.selectAll()

    def _renamed(self):
        self.drafts[self.current] = self.collect_profile()
        self._refresh_profile_list()

    def switch_profile(self, index: int):
        """Keep the edits of the shown profile and show another one."""
        self.drafts[self.current] = self.collect_profile()
        self.current = index
        self._fill(self.drafts[index])
        self._refresh_profile_list()
        self._mode_changed()

    def add_profile(self, name: str = ""):
        self.drafts[self.current] = self.collect_profile()
        copy_of = copy.deepcopy(self.drafts[self.current])
        taken = {p["name"] for p in self.drafts}
        n = len(self.drafts) + 1
        while not name or name in taken:
            name, n = tr("Profil %d") % n, n + 1
        copy_of["name"] = name
        self.drafts.append(copy_of)
        self.current = len(self.drafts) - 1
        self._fill(copy_of)
        self._refresh_profile_list()

    def delete_profile(self):
        if len(self.drafts) < 2:
            return
        del self.drafts[self.current]
        self.current = max(0, self.current - 1)
        self._fill(self.drafts[self.current])
        self._refresh_profile_list()
        self._mode_changed()

    def profiles_to_save(self):
        self.drafts[self.current] = self.collect_profile()
        return self.drafts, self.current

    # --- profiles as files
    def files_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.addAction(tr("Eksportuj ten profil")).triggered.connect(lambda _=False: self.export_profile())
        sub = menu.addMenu(tr("Importuj profil"))
        for path in profile_files.files():
            sub.addAction(path.stem.replace("&", "&&")).triggered.connect(
                lambda _=False, p=path: self.import_profile(p))
        if sub.isEmpty():
            sub.addAction(tr("Brak plików w %s") % profile_files.folder()).setEnabled(False)
        return menu

    def export_profile(self):
        name = SPLIT_RE.sub("", os.path.basename(self.path)).removesuffix(".gguf")
        try:
            path = profile_files.export(self.collect_profile(), name)
        except OSError as e:
            self.status.setText(tr("Nie udało się zapisać: %s") % e)
            return
        self.status.setText(tr("Zapisano: %s") % path)

    def import_profile(self, path):
        """The file becomes one more profile of this model; "Zapisz" keeps it."""
        try:
            name, settings = profile_files.read(path)
        except (OSError, ValueError):
            self.status.setText(tr("To nie jest plik profilu Grafita."))
            return
        self.add_profile("" if name in {p["name"] for p in self.drafts} else name)
        self._fill(dict(self.collect_profile(), **settings))
        self._refresh_profile_list()
        self._mode_changed()
        self.status.setText(tr("Zaimportowano. Kliknij „Zapisz”, aby zachować."))
