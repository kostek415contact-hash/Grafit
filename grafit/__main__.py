import sys

from PyQt6.QtWidgets import QApplication

from .config import Config
from .main_window import MainWindow
from .sessions import SessionStore
from .theme import QSS


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Grafit")
    app.setDesktopFileName("grafit")
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)
    win = MainWindow(Config(), SessionStore())
    win.show()
    win.start_tray()
    if len(sys.argv) > 1:
        win.open_project(sys.argv[1])
    if win.cfg.data.get("check_updates", True):
        win.check_updates_quietly()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
