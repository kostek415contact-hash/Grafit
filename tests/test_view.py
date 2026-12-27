"""Looking at another chat while the model works, the held auto approval, the steady thinking box."""
from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import QLabel

from grafit.ui import chatview
from grafit.chat.sessions import Session
from grafit.workspace.tool_types import PendingEdit

from .test_agent import app, env, wait  # noqa: F401


def test_the_thinking_box_keeps_its_height():
    text = "word " * 400
    seen = []
    for extra in range(0, 300, 7):
        box = chatview.live_box(text + "x" * (extra % 9) + " more" * extra, 60)
        seen.append(box.count("<br>") + 1)
    assert set(seen) == {chatview.LIVE_LINES}
    assert chatview.live_box("one", 60).count("<br>") + 1 == chatview.LIVE_LINES
    # new words never re-flow the lines already there
    a, b = chatview.live_box(text, 60).split("<br>"), chatview.live_box(text + "and more words " * 10, 60).split("<br>")
    assert any(a[:4] == b[i:i + 4] or a[i:i + 4] == b[:4] for i in range(len(a) - 3))


def test_another_chat_can_be_read_while_the_model_works(env):
    win, _proj, _H = env
    old = Session.new(win.switches._proj_key())
    old.add_user("stare pytanie")
    win.store.save(old)
    win.ui.input.setPlainText("nowe zadanie")
    win.answers._begin = lambda _: None
    win.chats.send()
    working = win.chats.session
    win.answers.worker = object()
    win.view._update_buttons()
    item = next(win.ui.list.item(i) for i in range(win.ui.list.count())
                if win.ui.list.item(i).data(0x0100) == old.id)
    win.ui.list.setCurrentItem(item)
    assert win.chats.session is working and win.chats.viewing.id == old.id
    assert "stare pytanie" in win.ui.chat.toPlainText() and not win.ui.viewbar.isHidden()
    win.ui.input.setPlainText("nie teraz")
    win.chats.send()                                       # busy: nothing is sent, the text stays
    assert win.ui.input.toPlainText() == "nie teraz" and len(win.chats.viewing.messages) == 1
    win.ui.viewbar.buttons[0].click()
    assert win.chats.viewing is None and "nowe zadanie" in win.ui.chat.toPlainText() and win.ui.viewbar.isHidden()
    win.chats.new_session()                                # an empty chat can be opened too
    assert win.chats.session is working and win.chats.viewing is not None
    win.answers.worker = None
    win.view._update_buttons()
    wait(lambda: win.chats.viewing is None)                # the work is over: the chat on screen is the current one
    assert win.chats.session is not working and not win.chats.session.messages


def test_automatic_means_automatic_even_after_the_internet(env):
    win, proj, _H = env
    win.chats.session = Session.new(win.switches._proj_key())
    win.chats.session.add_user("x")
    win.chats.session.data["web"] = True
    win.ui.mode_box.setCurrentIndex(1)
    assert win.switches.auto_edits and win.ui.mode_box.value() == "zatwierdzaj"
    decided = []
    win.changes._decide = lambda ok, *a: decided.append(ok)
    win.agent.awaiting = ({"id": "c1"}, PendingEdit.__new__(PendingEdit))
    win.switches._mode_picked(1)                              # chosen while a change waits
    assert decided == [True] and win.ui.ask.isHidden()
    win.agent.awaiting = None
    win.ui.mode_box.setCurrentIndex(0)
    assert not win.switches.auto_edits


def test_statistics_are_shown_under_an_answer(env):
    win, _proj, _H = env
    win.answers._begin = lambda _: None
    win.ui.input.setPlainText("policz")
    win.chats.send()
    win.answers.t_start = 0
    win.chats.session.append_assistant("content", "gotowe")
    win.answers._keep_run({"tokens": 100, "tps": 25.0, "ctx_used": 5000,
                   "timings": {"predicted_n": 100, "predicted_per_second": 25.0, "prompt_n": 1200,
                               "cache_n": 3800, "prompt_ms": 3000}})
    win.chats.session.finish()
    win.view.render()
    before = win.ui.chat.toPlainText()
    assert "25.0 tok/s" in before and "3 800" not in before          # only the button with the speed
    win.view._link(QUrl("stats:1"))
    card = win.ui.stats_card
    shown = " ".join(x.text() for x in card.findChildren(QLabel) if not x.isHidden())
    assert not card.isHidden() and card.window() is win              # a card over the chat, not a window
    assert "400.0 tok/s" in shown and "3 800" in shown and "5 000" in shown and "3.00 s" in shown
    assert win.ui.chat.toPlainText() == before                          # nothing in the chat moved
    win.view._link(QUrl("stats:1"))
    assert card.isHidden()
    assert all("runs" not in m for m in win.chats.session.api_messages())


def test_too_much_thinking_is_asked_again_without_it(env):
    win, _proj, _H = env
    begun, stopped = [], []
    win.answers._begin = begun.append
    win.cfg.active_profile()["think_limit"] = 5
    win.ui.input.setPlainText("zrób")
    win.chats.send()
    win.answers.worker = type("W", (), {"stop": lambda self: stopped.append(1), "wait": lambda self, ms: None,
                                "deleteLater": lambda self: None})()
    for _ in range(9):
        win.answers.on_chunk("reasoning", "hmm ")
    assert stopped == [1] and win.answers.overthought
    win.answers.on_done({"finish": None, "stopped": True, "tokens": 9, "tps": 1.0, "tool_calls": []})
    assert len(begun) == 2 and "Act now" in win.answers.think_note


def test_prompt_progress(env):
    win, _proj, _H = env
    win.answers.chunks = 0
    win.answers.on_progress({"total": 1000, "cache": 200, "processed": 600})
    assert "50%" in win.answers._progress_text()


def test_switches_look_on_and_off(env):
    win, _proj, _H = env
    win.ui.btn_plan.setChecked(True)
    assert win.ui.btn_plan.text() == "✓ Plan"
    width = win.ui.btn_plan.width()
    win.ui.btn_plan.setChecked(False)
    assert win.ui.btn_plan.text() == "Plan" and win.ui.btn_plan.width() == width
    assert [a.text().strip() for a in win.ui.mode_box.menu().actions()][0].startswith("✓")


def test_dragging_the_scrollbar_is_not_interrupted(env):
    win, _proj, _H = env
    win.chats.session = Session.new(win.switches._proj_key())
    for i in range(60):
        win.chats.session.add_user("linia %d" % i)
    win.resize(900, 600)
    win.show()
    win.view.render()
    bar = win.ui.chat.verticalScrollBar()
    assert wait(lambda: bar.maximum() > 0)
    bar.setSliderDown(True)
    bar.setValue(10)
    win.chats.session.add_user("nowe słowa w trakcie przeciągania")
    win.view.render()
    assert bar.value() == 10 and "przeciągania" not in win.ui.chat.toPlainText()
    bar.setSliderDown(False)
    win.view._chat_released()
    assert "przeciągania" in win.ui.chat.toPlainText() and bar.value() == 10 and not win.view.follow
