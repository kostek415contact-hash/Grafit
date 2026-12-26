"""Settings lie on the current page and give it back; "Auto" picks the kind of work."""
from grafit.ui.pages.app_settings import SettingsDialog
from grafit.ui.overlay import Overlay
from grafit.modes.workkind import PCB

from .test_agent import app, env, wait  # noqa: F401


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
    assert win.work_kind() == PCB and win.kind_box.currentText() == "PCB · auto"
    win.stop_generation()
    win.kind_box.setCurrentIndex(1)
    assert win.work_kind() == 0


def test_a_looping_model_is_stopped_and_asked_once_more(env):
    win, _proj, _H = env
    stopped, begun = [], []
    win._begin = begun.append
    win.input.setPlainText("zrób coś")
    win.send()
    for attempt in range(2):
        win.loop_guard.__init__()
        win.looped = False
        win.worker = type("W", (), {"stop": lambda _: stopped.append(1), "wait": lambda *_: True,
                                    "deleteLater": lambda _: None})()
        for _ in range(60):
            win.on_chunk("reasoning", "wait ICSP1 = MOSI = PB3? no). ICSP: 1 = MOSI (PB3? no PB2... ")
        assert win.looped and len(stopped) == attempt + 1
        win.on_done({"stopped": True, "tokens": 0, "tps": 0, "finish": None, "tool_calls": []})
    assert len(begun) == 2                       # the first request and one retry, no third
    assert not win.session.has_partial and "zapętlił" in str(win.session.messages[-1])
