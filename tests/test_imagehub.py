"""The model centre for pictures (no internet: Hugging Face is replaced)."""
import json
import time

from grafit.modes import comfy
from grafit.extensions import market
from grafit.ui.pages.images_page import ImagesPage

from .test_agent import app, env  # noqa: F401  (fixture)

TREE = [{"type": "file", "path": "v1-5-pruned-emaonly-fp16.safetensors", "size": 2_132_000_000},
        {"type": "file", "path": "detail-lora.safetensors", "size": 2_000_000_000},
        {"type": "file", "path": "small.safetensors", "size": 300_000_000},
        {"type": "file", "path": "unet/model.safetensors", "size": 3_000_000_000}]
FOUND = [{"id": "a/full", "tags": [], "siblings": [{"rfilename": "full.safetensors"}]},
         {"id": "a/addon", "tags": ["lora"], "siblings": [{"rfilename": "x.safetensors"}]},
         {"id": "a/parts", "tags": [], "siblings": [{"rfilename": "unet/model.safetensors"}]}]


def fake(url, limit=0):
    if "/tree/" in url:
        return json.dumps(TREE).encode()
    if "/api/models?" in url:
        return json.dumps(FOUND).encode()
    return b"# Opis"


def wait(cond, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not cond():
        app.processEvents()
        time.sleep(0.02)
    return cond()


def test_only_whole_models(monkeypatch):
    monkeypatch.setattr(market, "fetch", fake)
    assert [r["repo"] for r in market.search_images("")] == ["a/full"]
    assert [m["label"] for m in market.checkpoint_files("a/full")["models"]] == ["v1-5-pruned-emaonly-fp16.safetensors"]


def test_centre_picks_a_model_and_sets_it_up(env, monkeypatch, tmp_path):
    win, _proj, _H = env
    monkeypatch.setattr(market, "fetch", fake)
    monkeypatch.setattr(market, "avatar", lambda org: "")
    (tmp_path / "main.py").write_text("")
    folder = comfy.checkpoint_folder(str(tmp_path))
    folder.mkdir(parents=True)
    (folder / "sd_xl_base_1.0.safetensors").write_bytes(b"x")
    monkeypatch.setattr(comfy, "find_comfy", lambda configured="": str(tmp_path))
    monkeypatch.setattr(comfy, "alive", lambda url: False)
    win.show()
    win.open_images()
    page = win.page_widget
    assert isinstance(page, ImagesPage) and page.models is None
    page.show_tab(1)
    hub = page.models
    assert list(hub.cards) == ["sd_xl_base_1.0.safetensors"]
    hub.show_tab(0)
    assert wait(lambda: "a/full" in hub.panel.cards)
    hub.panel.open_model({"repo": "a/full"})
    assert wait(lambda: hub.panel.run.text() == "Pobierz")
    hub.chosen.emit("sd_xl_base_1.0.safetensors")
    assert page.stack.currentIndex() == 0
    assert page.params()["checkpoint"] == "sd_xl_base_1.0.safetensors"
    assert (page.params()["width"], page.params()["steps"]) == (1024, 25)
    page.prompt.setPlainText("szafa serwerowa, żółta")
    assert not page.english.isHidden()
    win.close_page()
    assert hub.sync not in win.downloads.watchers
