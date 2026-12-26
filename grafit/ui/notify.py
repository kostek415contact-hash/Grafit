"""System tray icon and notifications."""
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from .icons import icon
from ..core.i18n import tr


class Tray:
    def __init__(self, win):
        self.win = win
        self.icon = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.icon = QSystemTrayIcon(icon("model", "#6f8fb0", 32), win)
        self.icon.setToolTip("Grafit")
        menu = QMenu(win)
        for text, slot in ((tr("Pokaż Grafit"), self.show_window), (tr("Uruchom / zatrzymaj model"), win.serving.toggle_server),
                           (tr("Hibernuj / wybudź"), win.serving.toggle_hibernation), (tr("Zakończ"), self.quit)):
            action = QAction(text, menu)
            action.triggered.connect(lambda _=False, f=slot: f())
            menu.addAction(action)
        self.icon.setContextMenu(menu)
        self.icon.activated.connect(lambda reason: reason == QSystemTrayIcon.ActivationReason.Trigger and self.show_window())
        self.icon.messageClicked.connect(self.show_window)
        self.icon.show()

    def show_window(self):
        self.win.showNormal()
        self.win.raise_()
        self.win.activateWindow()

    def quit(self):
        self.win.pages.quitting = True
        self.win.close()
        QApplication.quit()

    def message(self, text: str):
        if self.icon is not None:
            self.icon.showMessage("Grafit", text, self.icon.icon(), 8000)
