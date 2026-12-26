import json, os
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest

from grafit.modes import comfy
from grafit.llm import server as srv
from grafit.ui.pages.images_page import ImagesPage
from . import fake_comfy
from .test_agent import app, env, ask, wait  # noqa: F401
from .test_diag import fake_launch


@pytest.fixture
def ui(env):
    win, proj, H = env
    httpd = fake_comfy.start()
    win.imaging.comfy_url = "http://127.0.0.1:%d" % httpd.server_address[1]
    yield win, proj, H, fake_comfy.Handler
    httpd.shutdown()


def test_workflows(tmp_path):
    p = {"checkpoint": "m", "prompt": "a \"cat\"", "negative": "n", "width": 512, "height": 768, "steps": 5, "cfg": 7.0, "seed": 9}
    w = comfy.build_workflow(p)
    assert w["2"]["inputs"]["text"] == 'a "cat"' and w["5"]["inputs"]["seed"] == 9 and w["4"]["inputs"]["height"] == 768
    f = tmp_path / "w.json"
    f.write_text(json.dumps({"1": {"inputs": {"text": "{prompt}, hd", "seed": "{seed}", "neg": "{negative}", "l": ["1", 0]}}}))
    c = comfy.custom_workflow(str(f), p)["1"]["inputs"]
    assert c == {"text": 'a "cat", hd', "seed": 9, "neg": "n", "l": ["1", 0]}
    f.write_text('{"nodes": []}')
    with pytest.raises(ValueError):
        comfy.custom_workflow(str(f), p)


def params(**kw):
    return dict({"prompt": "server rack", "negative": "", "checkpoint": "", "width": 512, "height": 512,
                 "steps": 4, "cfg": 7.0, "seed": -1, "workflow": ""}, **kw)


def test_model_sleeps_while_drawing_and_wakes(ui):
    win, proj, H, C = ui
    fake_launch(win)
    win.serving.on_state(srv.READY, "")
    states = []
    win.server.state_changed.connect(lambda s, _: states.append(s))
    win.imaging.generate_image(params())
    assert win.switches.busy and not win.ui.btn_send.isEnabled()
    assert wait(lambda: win.imaging.image_job is None and win.server.state == srv.READY and win.serving.slot_worker is None
                and win.serving.hibernated is None, 20)
    assert states[0] == srv.STOPPED and states[-1] == srv.READY
    path = Path(win.imaging.last_image)
    assert path.parent == proj.root / "Assets" / "Generated" and path.read_bytes().startswith(b"\x89PNG")
    assert path.name.endswith("grafit_0001.png") and ".." not in path.name
    sent = [b for p, b in C.log if p == "/prompt"][0]["prompt"]
    assert sent["1"]["inputs"]["ckpt_name"] == "sd15.safetensors" and sent["5"]["inputs"]["seed"] > 0
    assert any(p == "/free" for p, _ in C.log)


def test_errors_and_missing_model_are_reported(ui):
    win, proj, H, C = ui
    win.server.state = srv.STOPPED
    C.fail = True
    win.imaging.generate_image(params(checkpoint="sd15.safetensors"))
    assert wait(lambda: win.imaging.image_job is None)
    assert "out of memory" in win.imaging.image_status
    C.names = []
    win.imaging.generate_image(params())
    assert wait(lambda: win.imaging.image_job is None)
    assert "hf_hub_download" in win.imaging.image_status


def test_images_page(ui):
    win, proj, H, C = ui
    win.server.state = srv.STOPPED
    win.imaging.open_images()
    page = win.pages.page_widget
    assert isinstance(page, ImagesPage) and page.checkpoint.currentText() == "sd15.safetensors"
    page.generate()
    assert "opisz" in page.status.text()
    page.prompt.setPlainText("rack")
    page.generate()
    assert wait(lambda: win.imaging.image_job is None and "Zapisano" in page.status.text())
    assert not page.preview.pixmap().isNull() and win.cfg.data["image"]["prompt"] == "rack"
    win.pages.close_page()
