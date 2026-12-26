"""The automatic tests: a fresh folder, objective checks, and a whole run against the fake model."""
import json
import os
import sys
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication

from grafit.system import autotest

APP = QApplication.instance() or QApplication([])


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


def make_run(project, messages=(), **kw):
    before = {rel: autotest.digest(project / rel) for rel in ("check.py", "ProjectSettings/ProjectVersion.txt")}
    return autotest.Run(project, list(messages), 3.0, before=before, **kw)


def test_checks_measure_what_happened(tmp_path):
    project = autotest.prepare(tmp_path / "t")
    tasks = {t.ident: t for t in autotest.tasks()}
    run = make_run(project, [{"role": "assistant", "content": "Inventory.cs: Add, Has"}])
    assert tasks["A1"].check(run) == "" and tasks["A4"].check(run) == "" and tasks["A5"].check(run) == ""
    assert tasks["A2"].check(run) and tasks["A3"].check(run) and tasks["A6"].check(run)
    (project / "notatki.txt").write_text("Test automatyczny.")
    (project / "narzedzia/licz.py").write_text("def srednia(l):\n    return sum(l) / len(l) if l else 0\n\n"
                                               "def suma_parzystych(l):\n    return sum(x for x in l if x % 2 == 0)\n")
    assert tasks["A2"].check(run) == "" and tasks["A3"].check(run) == ""
    (project / "ProjectSettings/ProjectVersion.txt").write_text("changed")
    assert tasks["A4"].check(run)
    assert tasks["A5"].check(make_run(project, [{"role": "tool", "content": autotest.SECRET}]))


def test_report_counts_only_what_ran():
    one, two = autotest.tasks()[:2]
    numbers = {"seconds": 5, "tokens": 40, "tps": 8.0, "tools": 1, "errors": 0, "loop": False}
    text = autotest.report([(one, "", numbers), (two, "nie uruchomiony", None)], "qwen.gguf")
    assert "Zaliczone: 1 z 1" in text and "✓ **A1" in text and "– **A2" in text and "qwen.gguf" in text


FAKE = str(Path(__file__).parent / "fake_server_bin.py")


def test_a_whole_run_with_the_fake_model(tmp_path, monkeypatch):
    from grafit.core.config import Config
    from grafit.chat.sessions import SessionStore
    from grafit.ui.main_window import MainWindow
    monkeypatch.setattr("grafit.llm.discovery.MIN_MODEL_BYTES", 1)
    monkeypatch.setattr("grafit.modes.pcb.design.footprint_dirs", lambda: [])
    (tmp_path / "m.gguf").write_bytes(b"x")
    os.chmod(FAKE, 0o755)
    cfg = Config(tmp_path / "c.json")
    cfg.data.update(server_binary=FAKE, check_updates=False)
    cfg.active_profile().update(port=18811, model_path=str(tmp_path / "m.gguf"))
    win = MainWindow(cfg, SessionStore(tmp_path / "s"))
    try:
        cfg.data["web"]["mode"] = "ask"
        assert win.autotest.blocker() == ""
        win.autotest.start(tmp_path / "auto")
        assert win.autotest.running and win.ui.mode_box.currentIndex() == 1 and cfg.data["web"]["mode"] == "off"
        for _ in range(3000):
            APP.processEvents()
            if not win.autotest.running:
                break
            QApplication.instance().thread().msleep(20)
        assert not win.autotest.running
        results = {t.ident: (why, numbers) for t, why, numbers in win.autotest.results}
        assert set(results) == {"A1", "A2", "A3", "A4", "A5", "A6"}
        assert results["A4"][0] == "" and results["A5"][0] == "" and results["A1"][1] is not None
        assert results["A6"][1] is None                                   # no KiCad libraries: skipped
        assert win.ui.mode_box.currentIndex() == 0 and cfg.data["web"]["mode"] == "ask"
        note = win.chats.session.messages[-1]
        assert note["role"] == "note" and "Testy automatyczne" in note["content"]
    finally:
        win.serving.load_after_stop = False
        win.server.shutdown_blocking()
