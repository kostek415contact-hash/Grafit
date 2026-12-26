import os, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QApplication

from grafit.llm import server as srv
from grafit.core.config import Config
from grafit.ui.main_window import MainWindow
from grafit.chat.sessions import SessionStore
from . import fake_llama
from .test_tools import mk

app = QApplication.instance() or QApplication([])


def wait(cond, secs=10):
    t = time.monotonic()
    while time.monotonic() - t < secs:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture
def env(tmp_path):
    httpd = fake_llama.start()
    cfg = Config(tmp_path / "c.json")
    p = cfg.active_profile()
    p["port"] = httpd.server_address[1]
    proj = mk(tmp_path, unity=True)
    win = MainWindow(cfg, SessionStore(tmp_path / "s"))
    win.projects.open_project(proj.root)
    win.projects.project.rules["docs"] = False        # no extra step for the project notes here
    win.server.state = srv.READY           # pretend the model is loaded; the fake API answers
    yield win, proj, fake_llama.Handler
    win.server.state = srv.STOPPED
    win.close()
    httpd.shutdown()


def ask(win, text):
    win.ui.input.setPlainText(text)
    win.chats.send()


def roles(win):
    return [m["role"] for m in win.chats.session.messages]


def test_read_tool_then_answer(env):
    win, proj, H = env
    H.script = [{"tool_calls": [{"name": "read_file", "arguments": {"path": "Assets/Scripts/Player.cs", "start_line": 1, "end_line": 2}}]},
                {"text": ["Funkcja ", "Jump istnieje."]}]
    ask(win, "gdzie jest Jump?")
    assert wait(lambda: not win.switches.busy and len(win.chats.session.messages) >= 4)
    assert roles(win) == ["user", "assistant", "tool", "assistant"]
    tool = win.chats.session.messages[2]
    assert "void Jump" in tool["content"] and tool["ui"].startswith("wiersze")
    assert win.chats.session.messages[3]["content"] == "Funkcja Jump istnieje."
    # second request carried tools and the tool result
    reqs = [b for path, b in H.log if path == "/v1/chat/completions"]
    assert reqs[0]["tools"] and reqs[1]["messages"][-1]["role"] == "tool"
    assert reqs[1]["messages"][-2]["tool_calls"][0]["function"]["name"] == "read_file"
    assert reqs[0]["messages"][0]["role"] == "system" and "project root" in reqs[0]["messages"][0]["content"]
    assert "Jump" in win.ui.chat.toPlainText() and "czytam Assets/Scripts/Player.cs 1–2" in win.ui.chat.toPlainText()


def test_edit_requires_approval_and_applies(env):
    win, proj, H = env
    f = proj.root / "Assets/Scripts/Player.cs"
    H.script = [{"tool_calls": [{"name": "edit_file", "arguments": {"path": "Assets/Scripts/Player.cs", "old_str": "void Jump() { }", "new_str": "void Jump() { y = 1; }"}}]},
                {"text": ["Gotowe."]}]
    ask(win, "dodaj y")
    assert wait(lambda: win.agent.awaiting is not None)
    assert "y = 1" not in f.read_text() and win.ui.btn_ok.isEnabled() and win.ui.btn_send.isEnabled() is False
    assert "+  void Jump() { y = 1; }" in win.ui.diff.toPlainText()
    win.changes.approve_edit()
    assert wait(lambda: not win.switches.busy and roles(win)[-1] == "assistant" and win.chats.session.messages[-1]["content"] == "Gotowe.")
    assert "y = 1" in f.read_text()
    assert win.chats.session.messages[2]["ui"] == "zatwierdzono"
    win.ui.edit_list.setCurrentRow(0)
    win.changes.undo_edit()
    assert "y = 1" not in f.read_text() and win.changes.edits[0].status == "undone"


def test_reject_tells_model(env):
    win, proj, H = env
    f = proj.root / "Assets/Scripts/Player.cs"
    before = f.read_text()
    H.script = [{"tool_calls": [{"name": "edit_file", "arguments": {"path": "Assets/Scripts/Player.cs", "old_str": "Move", "new_str": "Run"}}]},
                {"text": ["Rozumiem."]}]
    ask(win, "zmień nazwę")
    assert wait(lambda: win.agent.awaiting is not None)
    win.changes.reject_edit()
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1].get("content") == "Rozumiem.")
    assert f.read_text() == before
    assert "rejected" in win.chats.session.messages[2]["content"] and win.chats.session.messages[2]["ui"] == "odrzucono"


def test_auto_accept_mode_and_protected_error(env):
    win, proj, H = env
    win.ui.mode_box.setCurrentIndex(1)
    f = proj.root / "Assets/Scripts/Player.cs"
    H.script = [{"tool_calls": [{"name": "edit_file", "arguments": {"path": "Assets/Scripts/Player.cs", "old_str": "Move", "new_str": "Run"}},
                                {"name": "edit_file", "arguments": {"path": "Assets/Scripts/Player.cs.meta", "old_str": "1", "new_str": "2"}},
                                {"name": "read_file", "arguments": "not-an-object"}]},
                {"text": ["ok"]}]
    ask(win, "dwie zmiany")
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1].get("content") == "ok")
    assert "Run()" in f.read_text()
    tools = [m for m in win.chats.session.messages if m["role"] == "tool"]
    assert [t["ui"] for t in tools][0] == "zatwierdzono"
    assert "BLOCKED" in tools[1]["content"] and tools[1]["ui"].startswith("ZABLOKOWANE") and "valid JSON" in tools[2]["content"] or "Missing" in tools[2]["content"]
    assert sum(1 for p, _ in H.log if p == "/v1/chat/completions") == 2   # exactly one continuation


def test_stop_while_waiting_cancels_cleanly(env):
    win, proj, H = env
    H.script = [{"tool_calls": [{"name": "edit_file", "arguments": {"path": "Assets/Scripts/Player.cs", "old_str": "Move", "new_str": "Run"}},
                                {"name": "read_file", "arguments": {"path": "Assets/Scripts/Player.cs"}}]}]
    ask(win, "x")
    assert wait(lambda: win.agent.awaiting is not None)
    win.answers.stop_generation()
    assert wait(lambda: not win.switches.busy)
    msgs = win.chats.session.messages
    assert roles(win) == ["user", "assistant", "tool", "tool"]
    assert {m["tool_call_id"] for m in msgs if m["role"] == "tool"} == {c["id"] for c in msgs[1]["tool_calls"]}
    assert sum(1 for p, _ in H.log if p == "/v1/chat/completions") == 1


def test_repair_after_crash(env, tmp_path):
    win, proj, H = env
    H.script = [{"tool_calls": [{"name": "edit_file", "arguments": {"path": "Assets/Scripts/Player.cs", "old_str": "Move", "new_str": "Run"}}]}]
    ask(win, "x")
    assert wait(lambda: win.agent.awaiting is not None)
    sid = win.chats.session.id
    win.chats._save_now()
    loaded = win.store.load(sid)                      # as after a crash: call without result
    assert [m["role"] for m in loaded.messages] == ["user", "assistant", "tool"]
    assert "interrupted" in loaded.messages[2]["content"]
    win.answers.stop_generation()


def test_sessions_filtered_by_project(env, tmp_path):
    win, proj, H = env
    H.script = [{"text": ["a"]}]
    ask(win, "pierwsza")
    assert wait(lambda: not win.switches.busy)
    assert win.ui.list.count() == 1
    other = tmp_path / "other"
    other.mkdir()
    win.projects.open_project(other)
    assert win.ui.list.count() == 0 and win.chats.session is None
    win.projects.open_project(proj.root)
    assert win.ui.list.count() == 1 and win.chats.session.messages[0]["content"] == "pierwsza"


def test_tool_call_ids_unique_and_status_lines(env):
    win, proj, H = env
    one = {"name": "read_file", "arguments": {"path": "Assets/Scripts/Player.cs"}}
    two = {"name": "search", "arguments": {"pattern": "Move"}}
    H.script = [{"tool_calls": [one]}, {"tool_calls": [two]}, {"text": ["koniec"]}]   # fake reuses id call_0
    ask(win, "x")
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1].get("content") == "koniec")
    ids = [c["id"] for m in win.chats.session.messages if m.get("tool_calls") for c in m["tool_calls"]]
    assert len(ids) == len(set(ids)) == 2
    text = win.ui.chat.toPlainText()
    assert "wiersze 1–4 z 4" in text and "1 trafień" in text


def test_context_meter_and_remembered_speed(env):
    win, proj, H = env
    win.switches.profile()["model_path"] = "/m/q.gguf"
    win.serving.launched = dict(win.switches.profile())
    ask(win, "hej")                                  # default fake answer carries timings
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1].get("content") == "Hello world")
    assert "1.0k / 16.4k" in win.ui.lbl_ctx.text()
    assert win.cfg.recall_model("/m/q.gguf")["tps"] == 42.5


def test_project_docs_created_and_summary_follows_edits(env):
    win, proj, H = env
    win.projects.project.rules["docs"] = True
    assert (proj.root / "CLAUDE.md").is_file() and (proj.root / "ROADMAP.md").is_file()
    summary = proj.root / "API_SUMMARY.md"
    assert "void Move()" in summary.read_text()
    H.script = [{"tool_calls": [{"name": "edit_file", "arguments": {"path": "Assets/Scripts/Player.cs", "old_str": "Move", "new_str": "Run"}}]},
                {"text": ["ok"]}]
    ask(win, "zmień")
    assert wait(lambda: win.agent.awaiting is not None)
    assert not win.ui.changes.isHidden()
    win.changes.approve_edit()
    assert wait(lambda: not win.switches.busy)
    assert "void Run()" in summary.read_text() and "void Move()" not in summary.read_text()
    system = [b for p, b in H.log if p == "/v1/chat/completions"][0]["messages"][0]["content"]
    assert "Project instructions (CLAUDE.md)" in system


def test_endless_broken_arguments_stop(env):
    win, proj, H = env
    H.script = [{"tool_calls": [{"name": "read_file", "arguments": "not an object"}]} for _ in range(12)]
    ask(win, "a")
    assert wait(lambda: not win.switches.busy and "pętla" in [m.get("ui") for m in win.chats.session.messages])
    assert len(H.script) == 7 and "5 razy" in win.ui.lbl_stats.text()
    sent = [b for path, b in H.log if path == "/v1/chat/completions"][-1]["messages"]
    assert {c["function"]["arguments"] for m in sent for c in m.get("tool_calls", [])} == {"{}"}
