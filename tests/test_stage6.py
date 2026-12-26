import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QKeyEvent

from grafit.workspace import attach
from grafit.llm import server as srv
from grafit.workspace.project import Project
from grafit.chat.sessions import Session
from .test_agent import app, env, ask, wait  # noqa: F401
from .test_tools import mk

PLAYER = "Assets/Scripts/Player.cs"


def test_match_and_expand(tmp_path):
    p = mk(tmp_path, unity=True)
    files = attach.list_files(p)
    assert PLAYER in files and not any(f.startswith("Library/") for f in files)
    assert attach.match(files, "play")[0] == PLAYER
    (tmp_path / "secret.txt").write_text("TAJNE")
    full, names = attach.expand("zobacz @%s, oraz @../secret.txt i @brak" % PLAYER, p)
    assert names == [PLAYER] and "void Jump" in full and "TAJNE" not in full and full.startswith("zobacz @")
    assert attach.expand("a@b.pl", p) == ("a@b.pl", [])


def test_summary_replaces_old_history_only_for_the_model():
    s = Session.new()
    s.add_user("pierwsze")
    s.start_assistant(); s.append_assistant("content", "odp 1"); s.finish()
    assert s.compact_point() is None
    s.add_user("drugie")
    s.start_assistant(); s.append_assistant("content", "odp 2"); s.finish()
    assert s.compact_point() == 2 and "odp 1" in s.transcript(2, 1000)
    s.set_summary("SKRÓT", 2)
    msgs = s.api_messages()
    assert [m["role"] for m in msgs] == ["user", "assistant"] and "SKRÓT" in msgs[0]["content"] and "drugie" in msgs[0]["content"]
    assert len(s.messages) == 4 and s.compact_point() is None
    s.drop_summary()
    assert len(s.api_messages()) == 4


def test_mention_completion_and_attachment(env):
    win, proj, H = env
    win.ui.input.insertPlainText("popraw @Play")
    assert not win.ui.mentions.isHidden() and win.ui.mentions.item(0).text() == PLAYER
    app.sendEvent(win.ui.input, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))
    assert win.ui.input.toPlainText() == "popraw @%s " % PLAYER and win.ui.mentions.isHidden()
    H.script = [{"text": ["ok"]}]
    win.chats.send()
    assert wait(lambda: not win.switches.busy)
    sent = [b for p, b in H.log if p == "/v1/chat/completions"][-1]["messages"][-1]["content"]
    assert "Attached file %s" % PLAYER in sent and "void Jump" in sent
    shown = win.ui.chat.toPlainText()
    assert "+ " + PLAYER in shown and "void Jump" not in shown and win.chats.session.title.startswith("popraw @")


def test_auto_and_manual_compaction(env):
    win, proj, H = env
    win.serving.launched = dict(win.switches.profile())
    win.server.n_ctx = 16384
    H.script = [{"text": ["jeden"]}, {"text": ["dwa"]}]
    ask(win, "pierwsze")
    assert wait(lambda: not win.switches.busy)
    win.answers.ctx_used = 15000                                  # over the 80 % threshold
    ask(win, "drugie")
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1].get("content") == "dwa")
    assert win.chats.session.data["summary"]["text"] == "STRESZCZENIE"
    sent = [b for p, b in H.log if p == "/v1/chat/completions"][-1]["messages"]
    assert "STRESZCZENIE" in sent[1]["content"] and all("pierwsze" not in m["content"] for m in sent)
    assert "streszczona dla modelu" in win.ui.chat.toPlainText() and "pierwsze" in win.ui.chat.toPlainText()
    from PyQt6.QtCore import QUrl
    win.view._link(QUrl("uncompact"))
    assert "summary" not in win.chats.session.data
    assert not win.ui.btn_compact.isHidden()
    win.answers.compact()
    assert wait(lambda: win.answers.summary_worker is None and "summary" in win.chats.session.data)


def test_undo_whole_task(env):
    win, proj, H = env
    f = proj.root / PLAYER
    before = f.read_text()
    win.ui.mode_box.setCurrentIndex(1)
    edit = lambda a, b: {"name": "edit_file", "arguments": {"path": PLAYER, "old_str": a, "new_str": b}}
    H.script = [{"tool_calls": [edit("Move", "Run")]}, {"tool_calls": [edit("Run", "Sprint"),
                {"name": "create_file", "arguments": {"path": "Assets/Scripts/New.cs", "content": "class N {}\n"}}]},
                {"text": ["gotowe"]}]
    ask(win, "przerób")
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1].get("content") == "gotowe")
    assert "Sprint" in f.read_text() and (proj.root / "Assets/Scripts/New.cs").exists()
    assert win.ui.btn_undo_task.isEnabled()
    win.changes.undo_task()
    assert f.read_text() == before and not (proj.root / "Assets/Scripts/New.cs").exists()
    assert not win.ui.btn_undo_task.isEnabled()
