import os
import types

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QApplication

from grafit.system import updater
from grafit.core.config import Config
from grafit.ui.main_window import MainWindow
from grafit.ui.modelhub import ModelHub
from grafit.ui.modelcards import group, quant_of
from grafit.chat.sessions import SessionStore
from .test_agent import wait

app = QApplication.instance() or QApplication([])


def row(path, repo="", name=None, kind="model", size=1024 ** 3):
    return {"path": path, "repo": repo, "name": name or path.rsplit("/", 1)[-1][:-5], "kind": kind,
            "size": size, "parts": 1, "info": {"tools": True}, "memory": None}


ROWS = [row("/h/q4.gguf", "unsloth/Qwen-35B-A3B-GGUF", "Qwen-35B-A3B-Q4_K_M"),
        row("/h/q8.gguf", "unsloth/Qwen-35B-A3B-GGUF", "Qwen-35B-A3B-Q8_0"),
        row("/m/granite-tiny.gguf"), row("/m/mmproj-x.gguf", kind="mmproj")]


def test_grouping():
    g = group(ROWS)
    assert [(x["name"], x["publisher"], x["label"], len(x["variants"])) for x in g] == [
        ("granite-tiny", "m", "", 1), ("Qwen-35B-A3B-GGUF", "unsloth", "35B", 2)]
    assert g[1]["bytes"] == 2 * 1024 ** 3
    assert quant_of("Qwen-35B-A3B-UD-IQ4_XS") == "UD-IQ4_XS" and quant_of("a-Q8_0") == "Q8_0"


def test_favorites_layout_and_choice(tmp_path):
    cfg = Config(tmp_path / "c.json")
    hub = ModelHub(ROWS, cfg, current="/h/q8.gguf")
    big = next(c for c in hub.cards if c.quant)
    assert big.property("active") and big.quant.currentData() == "/h/q8.gguf"
    big.star.click()
    assert cfg.data["favorites"] == ["unsloth/Qwen-35B-A3B-GGUF"] and hub.cards[0].key == cfg.data["favorites"][0]
    hub.set_columns(1)
    assert Config(tmp_path / "c.json").data["model_columns"] == 1
    hub.cards[0].gear.click()
    assert hub.selected == "/h/q8.gguf" and hub.configure


def test_restart_after_update(tmp_path):
    win = MainWindow(Config(tmp_path / "c.json"), SessionStore(tmp_path / "s"))
    started = []
    win.pages.spawn = lambda *a: started.append(a)
    win.ui.input.setPlainText("niewysłane")
    win.pages.request_restart("9.0.0")
    assert not win.ui.ask.isHidden() and not started
    win.ui.ask.close_bar()
    win.ui.input.clear()
    win.pages.request_restart("9.0.0")
    assert wait(lambda: started, 5)
    program, args, cwd = started[0]
    assert args[0] == "-c" and str(updater.APP_ROOT) in args[1]


def test_rpm_install_reports_refusal(monkeypatch, tmp_path):
    monkeypatch.setattr(updater.shutil, "which", lambda name: "/usr/bin/pkexec")
    monkeypatch.setattr(updater.subprocess, "run",
                        lambda *a, **k: types.SimpleNamespace(returncode=126, stdout="", stderr=""))
    assert updater.install_rpm(tmp_path / "x.rpm") == "nie podano hasła"
    monkeypatch.setattr(updater.subprocess, "run",
                        lambda cmd, **k: types.SimpleNamespace(returncode=0, stdout="", stderr=""))
    assert updater.install_rpm(tmp_path / "x.rpm") == ""
