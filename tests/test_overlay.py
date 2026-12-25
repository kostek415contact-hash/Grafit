"""Settings lie on the current page and give it back; "Auto" picks the kind of work."""
from grafit.dialogs import SettingsDialog
from grafit.overlay import Overlay
from grafit.workkind import PCB

from .test_agent import app, env, wait          # noqa: F401


def test_settings_return_to_where_you_were(env):
    win, _proj, _H = env
    win.open_git()
    page = win.page_widget
    win.open_settings()
    assert isinstance(win.page, Overlay) and isinstance(win.page_widget, SettingsDialog)
    win.open_testing()                          # another section of the same settings
    win.open_settings()                         # again: still one layer
    win.page_widget.reject()
    assert win.page_widget is page and win.pages.currentIndex() == 1
    win.open_settings()
    win.close_page()                            # e.g. a new chat: everything goes
    assert win.page is None and win.under is None and win.pages.currentIndex() == 0


def test_auto_kind(env):
    win, _proj, _H = env
    assert win.kind_box.currentText() == "Auto"
    win.input.setPlainText("Zrób płytkę: dzielnik napięcia")
    win.send()
    assert win.work_kind() == PCB and win.kind_box.currentText() == "Auto · PCB"
    win.stop_generation()
    win.kind_box.setCurrentIndex(1)
    assert win.work_kind() == 0
