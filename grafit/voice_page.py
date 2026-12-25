"""What dictation needs and what is missing."""
from PyQt6.QtWidgets import QComboBox, QDialog, QVBoxLayout

from . import voice
from .hubparts import background, button, label
from .i18n import tr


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
        v.addStretch(1)
        self.refresh()

    def _language(self, _i):
        self.win.cfg.data["voice"]["language"] = self.language.currentData()
        self.win.cfg.save()

    def refresh(self):
        configured = self.win.cfg.data["voice"].get("model", "")
        lack = voice.missing(configured)
        self.state.setText(tr("Brakuje: ") + "; ".join(lack) if lack else
                           tr("Gotowe. Model: %s. Kliknij mikrofon przy polu czatu.") % voice.model(configured).name)
        self.btn.setVisible(not voice.model(configured))

    def download(self):
        self.btn.setEnabled(False)
        self.state.setText(tr("Pobieram model z Hugging Face…"))

        def done(result, error):
            self.btn.setEnabled(True)
            self.refresh()
            if error:
                self.state.setText(tr("Nie pobrano: %s") % error)
        background(self, done, voice.download_model)
