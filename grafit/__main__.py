import os
import sys
import threading
import time
import traceback

from PyQt6.QtWidgets import QApplication

from .system import report, single
from .ui import theme
from .core.config import Config
from .core.paths import data_dir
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


def bring_forward(win, message: dict):
    """A second start was asked for: show the window that is already open."""
    token = str(message.get("token") or "")
    if token:
        os.environ["XDG_ACTIVATION_TOKEN"] = token       # without it Wayland does not let a window come forward
    win.showNormal()
    win.raise_()
    win.activateWindow()
    QApplication.alert(win)                              # and if it still may not, the taskbar shows it
    folder = str(message.get("open") or "")
    if folder and os.path.isdir(folder):
        win.projects.open_project(folder)


def main() -> int:
    sys.excepthook = log_error
    threading.excepthook = lambda a: log_error(a.exc_type, a.exc_value, a.exc_traceback)
    app = QApplication(sys.argv)
    app.setApplicationName("Grafit")
    app.setDesktopFileName("grafit")
    app.setStyle("Fusion")
    instance = single.Instance(data_dir())
    if not instance.acquire():
        instance.send({"open": os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else "",
                       "token": os.environ.get("XDG_ACTIVATION_TOKEN", "")})
        return 0
    cfg = Config()
    theme.use(cfg.data.get("theme"))
    app.setStyleSheet(theme.stylesheet())
    win = MainWindow(cfg, SessionStore())
    win.show()
    instance.asked.connect(lambda message: bring_forward(win, message))
    win.view.start_tray()
    win.pages.show_whats_new()
    if len(sys.argv) > 1:
        win.projects.open_project(sys.argv[1])
    if win.cfg.data.get("check_updates", True):
        win.pages.check_updates_quietly()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
