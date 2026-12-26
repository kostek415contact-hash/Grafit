"""Settings lie on the current page and give it back; "Auto" picks the kind of work."""
from grafit.ui.pages.app_settings import SettingsDialog
from grafit.ui.overlay import Overlay
from grafit.modes.workkind import PCB

from .test_agent import app, env, wait  # noqa: F401


def test_settings_return_to_where_you_were(env):
    win, _proj, _H = env
    win.projects.open_git()
    page = win.pages.page_widget
    win.pages.open_settings()
    assert isinstance(win.pages.page, Overlay) and isinstance(win.pages.page_widget, SettingsDialog)
    win.pages.open_testing()                          # another section of the same settings
    win.pages.open_settings()                         # again: still one layer
    win.pages.page_widget.reject()
    assert win.pages.page_widget is page and win.ui.pages.currentIndex() == 1
    win.pages.open_settings()
    win.pages.close_page()                            # e.g. a new chat: everything goes
    assert win.pages.page is None and win.pages.under is None and win.ui.pages.currentIndex() == 0


def test_auto_kind(env):
    win, _proj, _H = env
    assert win.ui.kind_box.currentText() == "Auto"
    win.ui.input.setPlainText("Zrób płytkę: dzielnik napięcia")
    win.chats.send()
    assert win.switches.work_kind() == PCB and win.ui.kind_box.currentText() == "PCB · auto"
    win.answers.stop_generation()
    win.ui.kind_box.setCurrentIndex(1)
    assert win.switches.work_kind() == 0


def test_a_looping_model_is_stopped_and_asked_once_more(env):
    win, _proj, _H = env
    stopped, begun = [], []
    win.answers._begin = begun.append
    win.ui.input.setPlainText("zrób coś")
    win.chats.send()
    for attempt in range(2):
        win.answers.loop_guard.__init__()
        win.answers.looped = False
        win.answers.worker = type("W", (), {"stop": lambda _: stopped.append(1), "wait": lambda *_: True,
                                    "deleteLater": lambda _: None})()
        for _ in range(60):
            win.answers.on_chunk("reasoning", "wait ICSP1 = MOSI = PB3? no). ICSP: 1 = MOSI (PB3? no PB2... ")
        assert win.answers.looped and len(stopped) == attempt + 1
        win.answers.on_done({"stopped": True, "tokens": 0, "tps": 0, "finish": None, "tool_calls": []})
    assert len(begun) == 2                       # the first request and one retry, no third
    assert not win.chats.session.has_partial and "zapętlił" in str(win.chats.session.messages[-1])
