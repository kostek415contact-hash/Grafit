import sys
import threading
import time
import traceback

from PyQt6.QtWidgets import QApplication

from .system import report
from .ui import theme
from .core.config import Config
from .ui.main_window import MainWindow
from .chat.sessions import SessionStore


def log_error(kind, value, tb):
    """An unexpected error is written down and the app keeps running (PyQt would otherwise end it)."""
    text = "".join(traceback.format_exception(kind, value, tb))
    sys.__stderr__.write(text) if sys.__stderr__ else None
    try:
        path = report.errors_path()
        old = path.read_text(encoding="utf-8", errors="replace")[-100_000:] if path.exists() else ""
        path.write_text(old + "--- %s\n%s" % (time.strftime("%Y-%m-%d %H:%M:%S"), report.scrub(text)),
                        encoding="utf-8")
    except OSError:
        pass


def main() -> int:
    sys.excepthook = log_error
    threading.excepthook = lambda a: log_error(a.exc_type, a.exc_value, a.exc_traceback)
    app = QApplication(sys.argv)
    app.setApplicationName("Grafit")
    app.setDesktopFileName("grafit")
    app.setStyle("Fusion")
    cfg = Config()
    theme.use(cfg.data.get("theme"))
    app.setStyleSheet(theme.stylesheet())
    win = MainWindow(cfg, SessionStore())
    win.show()
    win.view.start_tray()
    win.pages.show_whats_new()
    if len(sys.argv) > 1:
        win.projects.open_project(sys.argv[1])
    if win.cfg.data.get("check_updates", True):
        win.pages.check_updates_quietly()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
