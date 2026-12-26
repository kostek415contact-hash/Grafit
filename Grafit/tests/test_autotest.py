"""The automatic tests of the app: a fresh folder, the report, and whole runs (also against the fake model)."""
import os
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication

from grafit.chat.sessions import SessionStore
from grafit.core.config import Config
from grafit.system import autotest, testplan
from grafit.ui import autotests
from grafit.ui.main_window import MainWindow

APP = QApplication.instance() or QApplication([])
FAKE = str(Path(__file__).parent / "fake_server_bin.py")


def test_only_its_own_folder_is_made_anew(tmp_path):
    project = autotest.prepare(tmp_path / "t")
    (project / "stare.txt").write_text("x")
    assert not (autotest.prepare(tmp_path / "t") / "stare.txt").exists()
    mine = tmp_path / "mine"
    mine.mkdir()
    (mine / "praca.txt").write_text("nie ruszać")
    with pytest.raises(OSError):
        autotest.prepare(mine)
    assert (mine / "praca.txt").read_text() == "nie ruszać"


def test_every_test_of_the_list_is_automatic_or_named_as_yours():
    listed = {c.ident for c in testplan.load()}
    automatic = {c.ident for c in autotests.load()}
    assert not automatic - listed
    assert not listed - automatic - set(autotest.MANUAL), "add the case or say why a person has to do it"
    assert not automatic & set(autotest.MANUAL)


def test_report_puts_failures_first():
    rows = [autotest.Result("T01", "a", autotest.OK), autotest.Result("T04", "b", autotest.BAD, "źle", {
        "seconds": 5, "tokens": 40, "tps": 8.0, "tools": 1, "errors": 0, "loop": False}),
        autotest.Result("T32", "c", autotest.SKIP, "nie ma ComfyUI")]
    text = autotest.report(rows, "qwen.gguf", {"T45": "Dyktowanie"})
    assert "Zaliczone: 1, niezaliczone: 1, pominięte: 1" in text and "qwen.gguf" in text
    assert text.index("✗ **T04") < text.index("✓ **T01") and "T45 Dyktowanie" in text


@pytest.fixture
def window(tmp_path, monkeypatch):
    monkeypatch.setattr("grafit.llm.discovery.MIN_MODEL_BYTES", 1)
    monkeypatch.setattr("grafit.modes.pcb.design.footprint_dirs", lambda: [])
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "home").mkdir()
    (tmp_path / "m.gguf").write_bytes(b"x")
    os.chmod(FAKE, 0o755)
    cfg = Config(tmp_path / "c.json")
    cfg.data.update(server_binary=FAKE, check_updates=False)
    cfg.active_profile().update(port=18811, model_path=str(tmp_path / "m.gguf"))
    win = MainWindow(cfg, SessionStore(tmp_path / "s"))
    yield win
    win.driver.timer.stop()
    win.serving.load_after_stop = False
    win.server.shutdown_blocking()


def finish(win, seconds: int = 240):
    for _ in range(seconds * 50):
        APP.processEvents()
        if not win.autotest.running:
            return
        APP.thread().msleep(20)
    raise AssertionError("the tests did not finish; at " + str(win.autotest.current))


def test_the_tests_without_a_model(window, tmp_path):
    win = window
    theme = dict(win.cfg.data.get("theme") or {})
    win.autotest.start("quick", False, tmp_path / "auto")
    finish(win)
    bad = {r.ident: r.note for r in win.autotest.results if r.state == autotest.BAD}
    assert not bad, bad
    assert sum(r.state == autotest.OK for r in win.autotest.results) >= 20
    assert not win.projects.project and (win.cfg.data.get("theme") or {}).get("name", "Grafit") == theme.get("name", "Grafit")
    note = win.chats.session.messages[-1]
    assert note["role"] == "note" and "Testy automatyczne" in note["content"]


def test_a_whole_run_with_the_fake_model(window, tmp_path):
    """The fake model cannot pass the tests; what matters is that each one ends and the window is put back."""
    win = window
    win.cfg.data["web"]["mode"] = "ask"
    assert win.autotest.blocker() == ""
    win.autotest.limit = 25
    win.autotest.start("all", False, tmp_path / "auto")
    assert win.autotest.running and win.driver.running
    win.ui.input.setPlainText("moje")
    win.chats.send()                                        # you cannot slip a message into a running test
    assert win.ui.input.toPlainText() == "moje"
    finish(win, 900)
    results = {r.ident: r for r in win.autotest.results}
    assert set(results) == {c.ident for c in autotests.load()}
    assert results["T03"].state == autotest.OK and results["T14"].state == autotest.OK
    assert results["T15"].state == autotest.OK and results["T35"].state == autotest.SKIP
    assert win.ui.mode_box.currentIndex() == 0 and win.cfg.data["web"]["mode"] == "ask"
    for ident, r in sorted(results.items()):
        print(ident, r.state, r.note)


def test_stop_ends_the_whole_run(window, tmp_path):
    win = window
    win.autotest.start("all", False, tmp_path / "auto")
    win.answers.stop_generation()
    finish(win, 30)
    assert [r.state for r in win.autotest.results] == [autotest.SKIP]


def test_a_loop_stop_fails_one_test_and_the_run_goes_on(window, tmp_path):
    win = window
    win.autotest.start("all", False, tmp_path / "auto", only=("T07", "T08"))
    loop = win.agent.loop
    loop.cancelled, loop.halted = True, "loop found"      # what ToolLoop._stop leaves behind
    finish(win, 60)
    states = [(r.state, r.note) for r in win.autotest.results]
    assert states[0] == (autotest.BAD, "loop found") and len(states) == 2 and states[1][0] == autotest.OK
