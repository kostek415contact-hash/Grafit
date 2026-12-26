import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QApplication

from grafit.core.config import Config, DEFAULT_PROFILE
from grafit.ui.pages.model_settings import ModelSettingsDialog
from grafit.ui.pages.settings_fields import HELP
from grafit.ui.main_window import MainWindow
from grafit.chat.sessions import SessionStore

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


def test_cancel_and_save_in_the_panel(tmp_path):
    cfg = Config(tmp_path / "c.json")
    cfg.data["check_updates"] = False
    win = MainWindow(cfg, SessionStore(tmp_path / "s"))
    panel = win.ui.model_panel
    win.pages.open_model_settings("")
    panel.settings.widgets["ctx"].setValue(2048)
    panel.settings.reject()                            # back to the list, nothing stored
    assert panel.settings is None and win.switches.profile()["ctx"] == DEFAULT_PROFILE["ctx"]
    win.pages.open_model_settings("")
    panel.settings.add_profile("Szybki")
    panel.settings._finish("save")
    assert panel.settings is not None and panel.settings.status.text() == "Zapisano."
    assert win.switches.profile()["name"] == "Szybki" and win.ui.profile_box.count() == 2
    win.ui.profile_box.setCurrentIndex(0)
    assert win.switches.profile()["name"] == "Kodowanie"
    panel.close_panel()
    assert panel.isHidden() and panel.settings is None
    win.close()
    app.processEvents()


def test_the_list_offers_each_models_profiles(tmp_path, monkeypatch):
    models = tmp_path / "models"
    models.mkdir()
    (models / "alpha.gguf").write_bytes(b"x")
    path = str(models / "alpha.gguf")
    monkeypatch.setattr("grafit.llm.discovery.MIN_MODEL_BYTES", 1)
    monkeypatch.setattr("grafit.llm.discovery.default_model_roots", lambda d: [models])
    cfg = Config(tmp_path / "c.json")
    cfg.data["check_updates"] = False
    cfg.select_model(path)
    long = dict(cfg.active_profile(), name="Długi", ctx=65536)
    cfg.profiles.append(long)
    win = MainWindow(cfg, SessionStore(tmp_path / "s"))
    loads = []
    win.models.load_model = lambda p, reload=False: loads.append((p, reload))
    win.models.show_model_menu()
    row = win.ui.model_panel.cards[0]
    assert row.own == ["Kodowanie", "Długi"] and row.profile.text().startswith("Kodowanie")
    menu = win.ui.model_panel.profile_menu(path)
    next(a for a in menu.actions() if a.text() == "Długi").trigger()
    assert win.switches.profile()["name"] == "Długi" and loads == [(path, False)]
    win.pages.open_model_settings(path)
    d = win.ui.model_panel.settings
    d.profile_list.activated.emit(d.profile_list.count() - 1)      # "Ustawienia domyślne"
    assert d.widgets["name"].text() == "Domyślne" and d.widgets["ctx"].value() == DEFAULT_PROFILE["ctx"]
    d._finish("load")
    assert win.switches.profile()["name"] == "Domyślne" and win.ui.model_panel.isHidden()
    win.close()
    app.processEvents()
