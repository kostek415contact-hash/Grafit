"""Description pages: a local model, its settings inside the hub, a plugin."""
import json
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from grafit.extensions import model_pages
from grafit.extensions import plugins
from grafit.core.config import Config
from grafit.ui.pages.model_settings import ModelSettingsDialog
from grafit.llm.discovery import MIN_MODEL_BYTES, find_models
from grafit.ui.main_window import MainWindow
from grafit.chat.sessions import SessionStore

app = QApplication.instance() or QApplication([])


def wait(cond, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def fake_model(path):
    with open(path, "wb") as f:
        f.truncate(MIN_MODEL_BYTES + 1)          # sparse: takes no room


def test_readme_keeps_pictures():
    text = model_pages.clean_markdown(
        '---\nlicense: x\n---\n<div align="center">\n    <a href="https://d.example"><img src="assets/a b.png"></a>\n'
        '</div>\n![x](./c.png) [](https://e.example)\n```\n<keep>\n```', "https://hf/r/resolve/main/")
    assert "[![](https://hf/r/resolve/main/assets/a%20b.png)](https://d.example)" in text
    assert "![x](https://hf/r/resolve/main/c.png)" in text and "e.example" not in text and "<keep>" in text
    assert len(model_pages.pictures(text)) == 2


def test_downloaded_model_knows_its_repo(tmp_path):
    marked = tmp_path / "a" / "b"
    marked.mkdir(parents=True)
    (marked / ".grafit-repo").write_text("me/Thing")
    fake_model(marked / "one.gguf")
    old = tmp_path / "unsloth" / "X-GGUF"
    old.mkdir(parents=True)
    fake_model(old / "two.gguf")
    repos = {m["path"].rsplit("/", 1)[-1]: m["repo"] for m in find_models([str(tmp_path)])}
    assert repos == {"one.gguf": "me/Thing", "two.gguf": "unsloth/X-GGUF"}


def test_local_card_opens_description_and_settings_stay_in_hub(tmp_path):
    folder = tmp_path / "models" / "unsloth" / "Thing-GGUF"
    folder.mkdir(parents=True)
    path = folder / "Thing-Q4_K_M.gguf"
    fake_model(path)
    cfg = Config(tmp_path / "c.json")
    cfg.data.update(models_dir=str(tmp_path / "models"), check_updates=False, hub_tab=0)
    win = MainWindow(cfg, SessionStore(tmp_path / "s"))
    win.models.open_library()
    hub = win.pages.page_widget
    card = next(c for c in hub.cards if c.key == "unsloth/Thing-GGUF")
    card.clicked.emit()                                  # without the internet the file on disk stays runnable
    store = hub.download
    assert hub.stack.currentIndex() == 1 and store.row["repo"] == card.key
    assert wait(lambda: store._chosen() and store.local_path(card.key, store._chosen()) == str(path))
    store.back()
    assert hub.stack.currentIndex() == 0
    card.gear.click()
    assert win.pages.page_widget is hub and win.ui.model_panel.isHidden()
    view = hub.settings_frame.findChild(ModelSettingsDialog)
    view._finish("save")
    assert win.pages.page_widget is hub and hub.settings_frame is not None
    view.reject()
    assert hub.settings_frame is None and hub.stack.currentIndex() == 0


def test_plugin_has_a_description_page(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    root = plugins.installed_dir() / "m--demo"
    (root / "commands").mkdir(parents=True)
    (root / "commands" / "go.md").write_text("---\ndescription: Starts the thing\n---\nbody")
    (root / "plugin.json").write_text(json.dumps({"name": "demo", "description": "A demo", "market": "a/b",
                                                  "commands": 1, "skills": 0, "skipped": ["hooks"]}))
    cfg = Config(tmp_path / "c.json")
    cfg.data["check_updates"] = False
    win = MainWindow(cfg, SessionStore(tmp_path / "s"))
    win.pages.open_plugins()
    page = win.pages.page_widget
    page.cards["m--demo"].clicked.emit()
    assert page.stack.currentIndex() == 2
    assert wait(lambda: "Starts the thing" in page.d_text.toPlainText())
    assert "/go" in page.d_text.toPlainText() and "hooks" in page.d_text.toPlainText()
    page.close_detail()
    assert page.stack.currentIndex() == 0


def test_project_page_cards(tmp_path):
    from grafit.ui.pages.project_dialog import ProjectDialog
    for name in ("one", "two"):
        (tmp_path / name).mkdir()
    cfg = Config(tmp_path / "c.json")
    cfg.data["recent_projects"] = [str(tmp_path / "one"), str(tmp_path / "two")]
    d = ProjectDialog(cfg, None)
    assert d.name.text() == "one" and d.cards[str(tmp_path / "one")].property("active")
    d.cards[str(tmp_path / "two")].clicked.emit()
    assert d.name.text() == "two" and d.ok.isEnabled()
    d.removers[str(tmp_path / "one")].click()
    assert list(d.cards) == [str(tmp_path / "two")] and (tmp_path / "one").is_dir()
    d.add_folder()
    assert not d.ok.isEnabled() and d.options.isHidden()
