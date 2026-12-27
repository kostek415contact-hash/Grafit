"""The application settings page and the log view."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QDialogButtonBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from ...llm import discovery
from .appearance import AppearancePanel
from ..rows import Form, SettingsNav, Switch
from .update_panel import UpdatePanel
from ..widgets import ContextPanel, InternetPanel, PathField, RemotePanel, ToolsPanel
from ...core.i18n import tr
from .probe import ProbeWorker, _ACTIVE


class SettingsDialog(QDialog):
    """Settings of the application itself; those of a model live in ModelSettingsDialog."""

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Ustawienia"))
        self.cfg = cfg
        self.mode = None            # "save"
        tabs = self.sections = SettingsNav()
        tabs.addGroup(tr("Aplikacja"))

        app_tab = QWidget()
        f0 = Form(app_tab)
        f0.setContentsMargins(0, 0, 0, 0)
        self.binary = QLineEdit(cfg.data["server_binary"])
        f0.addRow(tr("Plik llama-server"), self._with_browse(self.binary),
                  tr("Pełna ścieżka albo nazwa z PATH."))
        self.btn_detect = QPushButton(tr("Wykryj automatycznie"))
        self.btn_detect.clicked.connect(self._detect_binaries)
        self.detect_status = QLabel("")
        self.found = QListWidget()
        self.found.setMaximumHeight(150)
        self.found.itemClicked.connect(lambda it: self.binary.setText(it.data(Qt.ItemDataRole.UserRole)))
        f0.addRow(self.btn_detect, self.detect_status)
        f0.addRow(self.found)
        self.found.hide()
        f0.addRow(QLabel(tr("Działanie"), objectName="group"))
        self.notify = self._app_switch("notify", True)
        f0.addRow(tr("Powiadomienia systemowe"), self.notify, tr("Długa odpowiedź, czekająca zgoda, gotowy obraz."))
        self.keep_prefix = self._app_switch("keep_prefix", True)
        f0.addRow(tr("Szybszy prompt w długim czacie"), self.keep_prefix,
                  tr("Zostawia myślenie modelu z poprzednich zadań i notatki projektu z początku czatu, więc serwer "
                     "nie czyta historii od nowa. Kontekst zapełnia się szybciej."))
        self.tray = self._app_switch("close_to_tray", False)
        f0.addRow(tr("Zamykaj do zasobnika"), self.tray,
                  tr("Zamknięcie okna chowa Grafit, a model zostaje w pamięci."))
        self.git_auto = self._app_switch("git_auto_message", True)
        f0.addRow(tr("Sam opisuj commity"), self.git_auto,
                  tr("Gdy opis na stronie Git jest pusty, Grafit wpisze nazwy zmienionych plików."))
        tabs.addTab(app_tab, tr("Ogólne"), "settings", tr("Preferencje całej aplikacji."))
        tabs.addTab(ContextPanel(cfg), tr("Kontekst"), "logs", tr("Co dzieje się, gdy czat robi się długi."))
        self.appearance = AppearancePanel(cfg, getattr(getattr(parent, "view", None), "apply_theme", None))
        tabs.addTab(self.appearance, tr("Wygląd"), "image", tr("Motyw, kolory i widok czatu."))
        tabs.addGroup(tr("Agent i połączenia"))
        tabs.addTab(ToolsPanel(cfg), tr("Narzędzia"), "folder", tr("Programy, z których korzysta Grafit."))
        tabs.addTab(InternetPanel(cfg), "Internet", "search", tr("Dostęp modelu do sieci."))
        tabs.addTab(RemotePanel(cfg), tr("Model sieciowy"), "panel", tr("Opcjonalny model zgodny z API OpenAI."))

        tabs.addGroup(tr("Pomoc i programy"))
        tabs.addTab(UpdatePanel(cfg), tr("Aktualizacje"), "new", tr("Nowe wersje Grafit."))
        for name, icon_name, factory in getattr(getattr(parent, "pages", None), "tool_pages", lambda: [])():
            tabs.addPage(name, factory, icon_name)

        btns = QDialogButtonBox()
        b_save = btns.addButton(tr("Zapisz"), QDialogButtonBox.ButtonRole.AcceptRole)
        b_cancel = btns.addButton(tr("Anuluj"), QDialogButtonBox.ButtonRole.RejectRole)
        b_save.clicked.connect(lambda: self._finish("save"))
        b_cancel.clicked.connect(self.reject)

        card = QFrame(objectName="setcard")
        card.setMaximumWidth(1120)
        cv = QVBoxLayout(card)
        cv.setContentsMargins(1, 1, 1, 1)
        cv.setSpacing(0)
        self.btn_close = QPushButton("✕", objectName="iconbtn")
        self.btn_close.setToolTip(tr("Zamknij (Esc)"))
        self.btn_close.clicked.connect(self.reject)
        cv.addWidget(tabs, 1)
        foot = QHBoxLayout()
        foot.setContentsMargins(16, 8, 16, 12)
        foot.addStretch(1)
        foot.addWidget(btns)
        cv.addLayout(foot)
        tabs.shown.connect(lambda whole: btns.setVisible(not whole))
        # the close button floats over the top right corner of the card
        self.btn_close.setParent(card)
        self.btn_close.resize(34, 32)
        self.card = card

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addStretch(1)
        lay.addWidget(card, 100)
        lay.addStretch(1)

    def stop(self):
        self.sections.stop()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.layout().activate()
        self.btn_close.move(self.card.width() - 46, 10)
        self.btn_close.raise_()

    def showEvent(self, e):
        super().showEvent(e)
        self.btn_close.move(self.card.width() - 46, 10)
        self.btn_close.raise_()

    def _app_switch(self, key, default):
        box = Switch()
        box.setChecked(bool(self.cfg.data.get(key, default)))

        def save(on):
            self.cfg.data[key] = bool(on)
            self.cfg.save()
        box.toggled.connect(save)
        return box

    def _with_browse(self, edit):
        return PathField(edit, start="/usr/local/bin")

    def _finish(self, mode):
        self.mode = mode
        self.accept()

    def _detect_binaries(self):
        paths = discovery.find_binaries([self.binary.text().strip()])
        self.found.clear()
        self.found.setVisible(bool(paths))
        if not paths:
            self.detect_status.setText(tr("Nie znaleziono llama-server. Zbuduj go albo wskaż plik ręcznie."))
            return
        self.detect_status.setText(tr("Sprawdzam %d plików…") % len(paths))
        self.btn_detect.setEnabled(False)
        w = ProbeWorker(paths)
        _ACTIVE.add(w)
        w.result.connect(self._on_probe)
        w.finished.connect(lambda: (_ACTIVE.discard(w), self._probe_done()))
        w.start()

    def _on_probe(self, info):
        if info["gpu"]:
            txt = "%s\n%s · GPU: %s" % (info["path"], info["version"] or "?", "; ".join(info["devices"]))
        elif info["ok"]:
            txt = tr("%s\n%s · BRAK GPU (tylko CPU)") % (info["path"], info["version"] or "?")
        else:
            txt = tr("%s\nnie uruchamia się") % info["path"]
        it = QListWidgetItem(txt)
        it.setData(Qt.ItemDataRole.UserRole, info["path"])
        self.found.addItem(it)
        if info["gpu"] and not self.found.currentItem():
            self.found.setCurrentItem(it)
            self.binary.setText(info["path"])

    def _probe_done(self):
        self.btn_detect.setEnabled(True)
        self.detect_status.setText(tr("Gotowe. Kliknij wpis, żeby go wybrać (zaznaczono pierwszy z GPU)."))

    def binary_path(self) -> str:
        return self.binary.text().strip()


class LogsDialog(QDialog):
    def __init__(self, server, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Logi llama-server"))
        self.resize(820, 520)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setMaximumBlockCount(5000)
        self.view.setPlainText("\n".join(server.lines))
        lay = QVBoxLayout(self)
        lay.addWidget(self.view)
        server.log.connect(self.view.appendPlainText)
