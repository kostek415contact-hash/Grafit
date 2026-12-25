"""Looking at another chat while the model works, the held auto approval, the steady thinking box."""
from grafit import chatview
from grafit.sessions import Session
from grafit.tools import PendingEdit

from .test_agent import app, env, wait          # noqa: F401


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
    old = Session.new(win._proj_key())
    old.add_user("stare pytanie")
    win.store.save(old)
    win.input.setPlainText("nowe zadanie")
    win._begin = lambda _: None
    win.send()
    working = win.session
    win.worker = object()
    win._update_buttons()
    item = next(win.list.item(i) for i in range(win.list.count())
                if win.list.item(i).data(0x0100) == old.id)
    win.list.setCurrentItem(item)
    assert win.session is working and win.viewing.id == old.id
    assert "stare pytanie" in win.chat.toPlainText() and not win.viewbar.isHidden()
    win.input.setPlainText("nie teraz")
    win.send()                                       # busy: nothing is sent, the text stays
    assert win.input.toPlainText() == "nie teraz" and len(win.viewing.messages) == 1
    win.viewbar.buttons[0].click()
    assert win.viewing is None and "nowe zadanie" in win.chat.toPlainText() and win.viewbar.isHidden()
    win.new_session()                                # an empty chat can be opened too
    assert win.session is working and win.viewing is not None
    win.worker = None
    win._update_buttons()
    wait(lambda: win.viewing is None)                # the work is over: the chat on screen is the current one
    assert win.session is not working and not win.session.messages


def test_web_text_holds_auto_approval_and_says_so(env):
    win, proj, _H = env
    win.session = Session.new(win._proj_key())
    win.session.add_user("x")
    win.mode_box.setCurrentIndex(1)
    assert win.auto_edits and not win.auto_held and win._mode_short() == "auto"
    win.session.data["web"] = True
    assert not win.auto_edits and win.auto_held and "internet" in win._mode_short()
    decided = []
    win._decide = lambda ok, *a: decided.append(ok)
    win.awaiting = ({"id": "c1"}, PendingEdit.__new__(PendingEdit))
    win._mode_picked(1)
    assert not decided and not win.ask.isHidden()
    win.ask.buttons[1].click()                        # "approve by itself in this chat"
    assert decided == [True] and win.auto_edits and win.session.data["web_trust"]
    win.awaiting = None


def test_switches_look_on_and_off(env):
    win, _proj, _H = env
    win.btn_plan.setChecked(True)
    assert win.btn_plan.text() == "✓ Plan"
    width = win.btn_plan.width()
    win.btn_plan.setChecked(False)
    assert win.btn_plan.text() == "Plan" and win.btn_plan.width() == width
    assert [a.text().strip() for a in win.mode_box.menu().actions()][0].startswith("✓")
