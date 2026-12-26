"""Settings → Updates: check for a new version and install it."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from ..rows import Switch
from ... import __version__
from ...core.i18n import tr
from ...system.updater import REPO, UpdateWorker, is_system_install, newer, start_worker


class UpdatePanel(QWidget):
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(QLabel(tr("Zainstalowana wersja: %s") % __version__))
        v.addWidget(QLabel(tr("Źródło: github.com/%s (gałąź main)") % REPO))
        self.status = QLabel("")
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        self.btn_check = QPushButton(tr("Sprawdź aktualizacje"))
        self.btn_check.clicked.connect(self.check)
        self.btn_install = QPushButton(tr("Pobierz i zainstaluj"), objectName="primary")
        self.btn_install.clicked.connect(self.run_install)
        self.btn_install.hide()
        self.auto = Switch(tr("Sprawdzaj przy starcie (instalacja zawsze po kliknięciu)"))
        self.auto.setChecked(bool(cfg.data.get("check_updates", True)))
        self.auto.toggled.connect(self._auto)
        for w in (self.btn_check, self.btn_install, self.auto):
            v.addWidget(w, 0, Qt.AlignmentFlag.AlignLeft)
        v.addStretch(1)

    def _auto(self, on):
        self.cfg.data["check_updates"] = bool(on)
        self.cfg.save()

    def check(self):
        self.status.setText(tr("Sprawdzam…"))
        w = UpdateWorker()
        w.checked.connect(self._checked)
        start_worker(w)

    def _checked(self, latest, error, changelog=""):
        if error:
            self.status.setText(tr("Nie udało się sprawdzić: ") + error)
            return
        is_new = newer(latest, __version__)
        self.status.setText(tr("Dostępna wersja %s.") % latest if is_new else tr("Masz najnowszą wersję."))
        self.latest = latest
        if is_system_install():
            self.btn_install.setText(tr("Pobierz i zainstaluj (poprosi o hasło)"))
        self.btn_install.setVisible(is_new)

    def run_install(self):
        self.btn_install.setEnabled(False)
        self.status.setText(tr("Pobieram i instaluję. Po instalacji Grafit uruchomi się ponownie."))
        if is_system_install():
            w = UpdateWorker(rpm_version=self.latest)
            w.manual.connect(self._manual)
        else:
            w = UpdateWorker(do_install=True)
        win = self.window()                      # this page may be closed before the download ends
        w.installed.connect(self._installed)
        w.installed.connect(lambda v, error, win=win: None if error or not hasattr(win.pages, "request_restart")
                            else win.pages.request_restart(v))
        start_worker(w)

    def _manual(self, command, why):
        self.btn_install.setEnabled(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.status.setText(tr("Pobrano, ale nie zainstalowano (%s). Wpisz w terminalu i uruchom Grafit "
                            "ponownie:\n%s") % (why, command))

    def _installed(self, version, error):
        self.btn_install.setEnabled(True)
        if error:
            self.status.setText(tr("Nie zainstalowano: ") + error)
        else:
            self.btn_install.hide()
            self.status.setText(tr("Zainstalowano %s.") % version)
