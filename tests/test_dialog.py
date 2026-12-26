import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QApplication
from grafit.core.config import Config
from grafit.ui.pages.model_settings import ModelSettingsDialog
from grafit.ui.pages.probe import ProbeWorker
from grafit.ui.pages.model_picker import ModelPickerDialog
from grafit.llm import discovery
from .test_discovery import fake_binary, make
import time

app = QApplication.instance() or QApplication([])


def test_settings_dialog_new_fields_and_preview(tmp_path):
    cfg = Config(tmp_path / "c.json")
    cfg.active_profile()["model_path"] = "/m/a.gguf"
    d = ModelSettingsDialog(cfg)
    d.widgets["ngl"].setValue(-1)
    d.widgets["fit"].setCurrentText("on")
    d.widgets["fit_target"].setText("800")
    p = d.collect_profile()
    assert p["ngl"] == -1 and p["fit"] == "on" and p["fit_target"] == "800"
    prev = d.preview.toPlainText()
    assert "-ngl" not in prev and "-fit on" in prev and "-fitt 800" in prev


def test_probe_worker_and_picker(tmp_path):
    w = ProbeWorker([fake_binary(tmp_path / "x"), fake_binary(tmp_path / "y", gpu=False)])
    got = []
    w.result.connect(got.append)
    w.start()
    t = time.monotonic()
    while not w.isFinished() and time.monotonic() - t < 15:
        app.processEvents(); time.sleep(0.02)
    app.processEvents()
    assert [g["gpu"] for g in got] == [True, False]
    make(tmp_path / "m/a-Q4.gguf", 60)
    make(tmp_path / "m/mmproj-x.gguf", 60)
    dlg = ModelPickerDialog(discovery.find_models([tmp_path / "m"]))
    assert dlg.list.count() == 2
    dlg.list.setCurrentRow(0)
    dlg._ok()
    assert dlg.selected.endswith("a-Q4.gguf")


def test_project_dialog_generic(tmp_path):
    from grafit.ui.pages.project_dialog import ProjectDialog
    (tmp_path / "p").mkdir()
    (tmp_path / "p/Cargo.toml").write_text("")
    d = ProjectDialog(Config(tmp_path / "c.json"), None)
    d.path.setText(str(tmp_path / "p"))
    assert "Rust" in d.info.text() and "target" in d.ignore.text() and "Unity" not in d.info.text()
    d.ignore.setText("target, out/")
    d.log.setText(str(tmp_path / "build.log"))
    d._ok()
    assert d.rules["ignore_dirs"] == ["target", "out"] and d.rules["log_path"].endswith("build.log")
