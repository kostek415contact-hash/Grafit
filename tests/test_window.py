import os, sys, copy, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QApplication

from grafit.llm import server as srv
from grafit.core.config import Config
from grafit.ui.main_window import MainWindow
from grafit.chat.sessions import SessionStore

app = QApplication.instance() or QApplication([])


def wait(cond, secs=10):
    t = time.monotonic()
    while time.monotonic() - t < secs:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_full_flow(tmp_path):
    model = tmp_path / "m.gguf"
    model.write_bytes(b"x")
    cfg = Config(tmp_path / "c.json")
    cfg.data["server_binary"] = os.path.join(os.path.dirname(__file__), "fake_server_bin.py")
    p = cfg.active_profile()
    p["model_path"] = str(model)
    p["port"] = 18791
    win = MainWindow(cfg, SessionStore(tmp_path / "s"))
    assert not win.ui.btn_stop.isEnabled() and not win.ui.btn_cont.isEnabled()

    # sending with the model stopped starts it and waits for readiness
    win.ui.input.setPlainText("hello")
    win.chats.send()
    assert win.serving.pending == "chat" and win.server.state == srv.LOADING
    assert wait(lambda: win.answers.worker is not None, 10)
    assert wait(lambda: win.answers.worker is None, 10)
    s = win.chats.session
    assert [m["role"] for m in s.messages] == ["user", "assistant"]
    assert s.messages[1]["content"] == "Hello world" and not s.has_partial
    assert "tok/s" in win.ui.lbl_stats.text()
    assert any("fake llama-server starting" in l for l in win.server.lines)

    # simulate an interrupted answer and continue it
    s.add_user("again")
    s.start_assistant()
    s.append_assistant("content", "Hello")
    win.chats._save_now()
    win.view._update_buttons()
    assert win.ui.btn_cont.isEnabled()
    win.answers.continue_generation()
    assert wait(lambda: win.answers.worker is None and not win.serving.pending, 10)
    assert s.messages[-1]["content"] == "Hello and more" and not s.has_partial

    # persisted to disk
    assert SessionStore(tmp_path / "s").load(s.id).messages[-1]["content"] == "Hello and more"

    # stop model
    win.serving.toggle_server()
    assert wait(lambda: win.server.state == srv.STOPPED, 10)
    assert win.ui.pill.text() == "Zatrzymany" and "Wybierz model" in win.ui.btn_model.text()
    win.close()


def test_missing_binary_shows_error(tmp_path):
    cfg = Config(tmp_path / "c.json")
    cfg.data["server_binary"] = "/nonexistent/llama-server"
    win = MainWindow(cfg, SessionStore(tmp_path / "s"))
    win.serving.toggle_server()
    assert win.server.state == srv.ERROR and "llama-server" in win.ui.lbl_stats.text()
    win.close()
