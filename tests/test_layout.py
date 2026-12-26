import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QApplication

from grafit.llm import server as srv
from grafit.ui import sidepanel
from grafit.core.config import Config
from grafit.ui.main_window import MainWindow
from grafit.chat.sessions import SessionStore

app = QApplication.instance() or QApplication([])
FAKE = os.path.join(os.path.dirname(__file__), "fake_server_bin.py")


def wait(cond, secs=10):
    t = time.monotonic()
    while time.monotonic() - t < secs:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def win(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setattr("grafit.llm.discovery.MIN_MODEL_BYTES", 1)
    monkeypatch.setattr("grafit.llm.discovery.default_model_roots", lambda d: [tmp_path / "models"])
    (tmp_path / "models").mkdir()
    for name in ("alpha.gguf", "beta.gguf"):
        (tmp_path / "models" / name).write_bytes(b"x")
    cfg = Config(tmp_path / "c.json")
    cfg.data.update(server_binary=FAKE, check_updates=False)
    cfg.active_profile()["port"] = 18797
    w = MainWindow(cfg, SessionStore(tmp_path / "s"))
    yield w
    w.serving.load_after_stop = False
    w.server.shutdown_blocking()


def pick(w, start):
    w.models.show_model_menu()
    panel = w.ui.model_panel
    assert panel.isVisibleTo(w)
    if start == "Zwolnij":
        panel.btn_unload.click()
    else:
        next(r for r in panel.cards if r.name.startswith(start)).clicked.emit()
    assert not panel.isVisibleTo(w)


def loaded(w, name):
    return lambda: (w.server.state == srv.READY and not w.serving.load_after_stop
                    and w.serving.launched["model_path"].endswith(name))


def test_picking_a_model_loads_and_switches_it(win):
    assert win.server.state == srv.STOPPED and "Wybierz model" in win.ui.btn_model.text()
    pick(win, "alpha")
    assert wait(loaded(win, "alpha.gguf"))
    pick(win, "beta")
    assert wait(loaded(win, "beta.gguf"))
    assert wait(lambda: "beta" in win.ui.btn_model.text())
    pick(win, "Zwolnij")
    assert wait(lambda: win.server.state == srv.STOPPED)
    assert wait(lambda: "Wybierz model" in win.ui.btn_model.text())


def test_unloading_during_a_switch_does_not_start_again(win):
    pick(win, "alpha")
    assert wait(loaded(win, "alpha.gguf"))
    pick(win, "beta")
    win.serving.toggle_server()
    assert wait(lambda: win.server.state == srv.STOPPED)
    assert not wait(lambda: win.server.state != srv.STOPPED, 1)


def test_side_panel(win, tmp_path):
    proj = tmp_path / "proj"
    (proj / ".grafit" / "previews").mkdir(parents=True)
    (proj / "ROADMAP.md").write_text("# Plan\n- [ ] <b>task</b> ![x](secret.png)\n", encoding="utf-8")
    (proj / ".grafit" / "previews" / "menu.png").write_bytes(b"x")
    win.projects.open_project(str(proj))
    panel = win.ui.changes
    text = panel.roadmap.toPlainText()
    assert "<b>task</b>" in text and "☐" in text           # shown as text, not interpreted
    panel.show_tab(sidepanel.PREVIEWS)
    assert [panel.files.item(i).text() for i in range(panel.files.count())] == ["menu.png"]
    before = panel.isVisibleTo(win)
    win.projects.toggle_panel()
    assert panel.isVisibleTo(win) is not before


def test_tools_switch_is_remembered(win):
    assert win.cfg.data["tools_on"]
    win.ui.btn_tools.click()
    assert not win.cfg.data["tools_on"]
