"""What dictation needs and what is missing."""
from PyQt6 import sip
from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QDialog, QProgressBar, QVBoxLayout

from ...system import voice
from ..hubparts import button, label
from ...core.i18n import tr


class Download(QThread):
    """Belongs to the window, so it goes on when the page is closed and there is only ever one."""
    progress = pyqtSignal(int, int)          # bytes done, bytes in total (0 when unknown)
    ended = pyqtSignal(str)                  # "" on success, otherwise why not

    def __init__(self, parent):
        super().__init__(parent)
        self.done, self.total = 0, 0

    def run(self):
        def report(done, total):
            if done - self.done >= 2_000_000 or done == total:
                self.done, self.total = done, total
                self.progress.emit(done, total)
        try:
            voice.download_model(report, self.isInterruptionRequested)
            self.ended.emit("")
        except Exception as e:  # noqa: BLE001 - shown to the user
            self.ended.emit(str(e))


class VoicePage(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(label(tr("Dyktowanie działa na Twoim komputerze przez whisper.cpp. Nagranie nie wychodzi do "
                          "internetu i jest kasowane po zamianie na tekst."), "muted", True))
        self.state = label("", "", True)
        v.addWidget(self.state)
        self.language = QComboBox()
        for name, code in ((tr("Mówię po polsku"), "pl"), (tr("Mówię po angielsku"), "en"), (tr("Wykryj sam"), "auto")):
            self.language.addItem(name, code)
        self.language.setCurrentIndex(max(0, self.language.findData(win.cfg.data["voice"].get("language", "pl"))))
        self.language.currentIndexChanged.connect(self._language)
        v.addWidget(self.language)
        self.btn = button(tr("Pobierz model mowy (ok. 500 MB)"), self.download, "primary")
        v.addWidget(self.btn)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        v.addWidget(self.bar)
        self.btn_stop = button(tr("Przerwij pobieranie"), self.stop_download)
        v.addWidget(self.btn_stop)
        v.addStretch(1)
        self.refresh()
        self._follow()

    def _language(self, _i):
        self.win.cfg.data["voice"]["language"] = self.language.currentData()
        self.win.cfg.save()

    def refresh(self):
        configured = self.win.cfg.data["voice"].get("model", "")
        lack = voice.missing(configured)
        self.state.setText(tr("Brakuje: ") + "; ".join(lack) if lack else
                           tr("Gotowe. Model: %s. Kliknij mikrofon przy polu czatu.") % voice.model(configured).name)
        self.btn.setVisible(not voice.model(configured))

    def _running(self):
        d = self.win.composer.voice_download
        return d if d is not None and not sip.isdeleted(d) and d.isRunning() else None

    def _follow(self):
        """Show the download that is going on, if there is one."""
        d = self._running()
        self.bar.setVisible(bool(d))
        self.btn_stop.setVisible(bool(d))
        if not d:
            return
        self.btn.setVisible(True)
        self.btn.setEnabled(False)
        d.progress.connect(self._progress)          # Qt drops these when the page is deleted
        d.ended.connect(self._ended)
        self._progress(d.done, d.total)

    def download(self):
        if not self._running():
            self.win.composer.voice_download = Download(self.win)
            self.win.composer.voice_download.start()
        self._follow()

    def stop_download(self):
        if self._running():
            self._running().requestInterruption()

    def _progress(self, done: int, total: int):
        self.bar.setRange(0, 1000 if total else 0)
        if total:
            self.bar.setValue(done * 1000 // total)
            self.state.setText(tr("Pobieram model z Hugging Face: %d z %d MB (%d%%)")
                               % (done / 1e6, total / 1e6, done * 100 // total))
        else:
            self.state.setText(tr("Pobieram model z Hugging Face…"))

    def _ended(self, error: str):
        self.bar.hide()
        self.btn_stop.hide()
        self.btn.setEnabled(True)
        self.refresh()
        if error:
            self.state.setText(tr("Nie pobrano: %s") % error)
