import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QApplication

from grafit.config import Config, DEFAULT_PROFILE
from grafit.dialogs import HELP, ModelSettingsDialog
from grafit.main_window import MainWindow
from grafit.sessions import SessionStore

app = QApplication.instance() or QApplication([])


def test_every_model_keeps_its_own_settings(tmp_path):
    cfg = Config(tmp_path / "c.json")
    cfg.select_model("/m/a.gguf")                     # the empty first profile takes the model
    assert len(cfg.profiles) == 1
    cfg.active_profile()["ctx"] = 100000
    cfg.select_model("/m/b.gguf")
    assert cfg.active_profile()["ctx"] == DEFAULT_PROFILE["ctx"]
    cfg.active_profile()["ctx"] = 4096
    cfg.select_model("/m/a.gguf")
    assert cfg.active_profile()["ctx"] == 100000 and len(cfg.profiles) == 2


def test_profiles_of_a_model(tmp_path):
    cfg = Config(tmp_path / "c.json")
    cfg.select_model("/m/a.gguf")
    cfg.select_model("/m/b.gguf")
    d = ModelSettingsDialog(cfg, path="/m/a.gguf")    # editing a model that is not the active one
    d.widgets["ctx"].setValue(8192)
    d.add_profile("Długi")
    d.widgets["ctx"].setValue(65536)
    d.switch_profile(0)
    assert d.widgets["ctx"].value() == 8192
    d.switch_profile(1)
    cfg.store_model_profiles("/m/a.gguf", *d.profiles_to_save())
    assert cfg.active_profile()["model_path"] == "/m/b.gguf"
    cfg.select_model("/m/a.gguf")
    assert (cfg.active_profile()["name"], cfg.active_profile()["ctx"]) == ("Długi", 65536)
    cfg.save()
    assert Config(tmp_path / "c.json").profile_index("/m/a.gguf") == cfg.active_index
    d = ModelSettingsDialog(cfg)
    d.delete_profile()
    cfg.store_model_profiles("/m/a.gguf", *d.profiles_to_save())
    assert [cfg.profiles[i]["ctx"] for i in cfg.profiles_of("/m/a.gguf")] == [8192]
    assert cfg.active_profile()["ctx"] == 8192 and len(cfg.profiles_of("/m/b.gguf")) == 1


def test_every_setting_is_explained_and_can_be_reset(tmp_path):
    d = ModelSettingsDialog(Config(tmp_path / "c.json"))
    assert set(d.widgets) - {"name", "remember"} <= set(HELP)
    row = d.rows["temperature"]
    assert row.info.toolTip() and row.reset.isHidden()
    d.widgets["temperature"].setValue(1.2)
    assert not row.reset.isHidden()
    row.reset.click()
    assert d.widgets["temperature"].value() == DEFAULT_PROFILE["temperature"] and row.reset.isHidden()


def test_cancel_and_save_from_the_window(tmp_path):
    cfg = Config(tmp_path / "c.json")
    cfg.data["check_updates"] = False
    win = MainWindow(cfg, SessionStore(tmp_path / "s"))
    win.open_model_settings("")
    win.page_widget.widgets["ctx"].setValue(2048)
    win.page_widget.reject()
    assert win.profile()["ctx"] == DEFAULT_PROFILE["ctx"]
    win.open_model_settings("")
    win.page_widget.add_profile("Szybki")
    win.page_widget._finish("save")
    assert win.page is None and win.profile()["name"] == "Szybki" and win.profile_box.count() == 2
    win.profile_box.setCurrentIndex(0)
    assert win.profile()["name"] == "Kodowanie"
    win.close()
    app.processEvents()
