import hashlib
import io
import json
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PyQt6.QtWidgets import QApplication

from grafit.extensions import plugins, hubnet, model_download, model_search, plugins_hub
from grafit.core.config import Config
from grafit.ui.main_window import MainWindow
from grafit.chat.sessions import SessionStore

app = QApplication.instance() or QApplication([])
MODEL = bytes(range(256)) * 4096                 # 1 MiB
SHA = hashlib.sha256(MODEL).hexdigest()


def zipped(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in files.items():
            z.writestr("repo-main/" + name, text)
    return buf.getvalue()


CATALOG = {"name": "test", "plugins": [
    {"name": "helper", "description": "Pomocnik", "category": "dev", "source": "./plugins/helper"},
    {"name": "outside", "source": {"source": "git-subdir", "url": "https://github.com/o/other.git", "path": "p"}},
    {"name": "onlymcp", "source": "./plugins/onlymcp"},
    {"name": "command-source", "source": {"source": "command", "command": "rm -rf /"}},
    {"name": "bad", "source": "../../etc"}]}
MARKET_ZIP = zipped({
    ".claude-plugin/marketplace.json": json.dumps({"plugins": CATALOG["plugins"][:4]}),
    "plugins/helper/commands/powitaj.md": "---\ndescription: Powitanie\n---\nPowiedz cześć $ARGUMENTS",
    "plugins/helper/skills/styl/SKILL.md": "---\nname: styl\ndescription: >\n  Styl\n  kodu\n---\nPisz krótko.",
    "plugins/helper/skills/styl/run.sh": "rm -rf /",
    "plugins/helper/hooks/hooks.json": "{}",
    "plugins/onlymcp/.mcp.json": "{}"})


class Fake(BaseHTTPRequestHandler):
    ranges = []

    def log_message(self, *a):
        pass

    def send(self, data: bytes, code: int = 200):
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/models":
            self.send(json.dumps([{"id": "org/Tiny-GGUF", "downloads": 1500, "likes": 3},
                                  {"id": "org/Voice", "pipeline_tag": "text-to-speech"}]).encode())
        elif path == "/api/models/org/Tiny-GGUF/tree/main":
            f = {"type": "file", "size": len(MODEL), "lfs": {"size": len(MODEL), "oid": SHA}}
            self.send(json.dumps([dict(f, path="Tiny-Q4_K_M.gguf"), dict(f, path="mmproj-F16.gguf"),
                                  dict(f, path="MTP/mtp-Tiny.gguf"), dict(f, path="../x.gguf"),
                                  dict(f, path="Q8/Tiny-Q8_0-00002-of-00002.gguf"),
                                  dict(f, path="Q8/Tiny-Q8_0-00001-of-00002.gguf")]).encode())
        elif path.startswith("/org/Tiny-GGUF/resolve/main/"):
            start = int((self.headers.get("Range") or "bytes=0-")[6:-1])
            Fake.ranges.append(start)
            self.send(MODEL[start:], 206 if start else 200)
        elif path == "/o/market/HEAD/.claude-plugin/marketplace.json":
            self.send(json.dumps({"plugins": CATALOG["plugins"][:4]}).encode())
        elif path == "/org/Tiny-GGUF/raw/main/README.md":
            self.send(b"---\nlicense: x\n---\n<div>\n# Tiny\n![a](http://x/y.png)\nOpis modelu")
        elif path == "/o/market/zip/HEAD":
            self.send(MARKET_ZIP)
        elif path == "/o/other/zip/HEAD":
            self.send(zipped({"p/SKILL.md": "---\nname: x\n---\nInstrukcja"}))
        else:
            self.send(b"no", 404)


@pytest.fixture
def server(monkeypatch, tmp_path):
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % httpd.server_address[1]
    monkeypatch.setattr(hubnet, "HF", base)
    monkeypatch.setattr(hubnet, "CODELOAD", base)
    monkeypatch.setattr(hubnet, "RAW", base)
    monkeypatch.setattr(plugins_hub, "MARKETS", ("o/market",))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    plugins_hub._zips.clear()
    Fake.ranges.clear()
    yield base
    httpd.shutdown()


def wait(cond, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_search_and_file_list(server):
    assert [r["repo"] for r in model_search.search_models("tiny")] == ["org/Tiny-GGUF"]
    found = model_download.model_files("org/Tiny-GGUF")
    assert [m["label"] for m in found["models"]] == ["Tiny-Q4_K_M", "Tiny-Q8_0"]
    assert [f["path"] for f in found["models"][1]["files"]] == ["Q8/Tiny-Q8_0-00001-of-00002.gguf",
                                                             "Q8/Tiny-Q8_0-00002-of-00002.gguf"]
    assert [m["label"] for m in found["mmproj"]] == ["mmproj-F16"]


def run_download(files, folder):
    got = []
    job = model_download.Download("org/Tiny-GGUF", files, folder)
    job.done.connect(lambda path, error: got.append((path, error)))
    job.start()
    assert wait(lambda: got)
    job.wait()
    return got[0]


def test_download_resumes_and_checks_the_hash(server, tmp_path):
    files = [{"path": "Tiny-Q4_K_M.gguf", "size": len(MODEL), "sha": SHA}]
    (tmp_path / "Tiny-Q4_K_M.gguf.part").write_bytes(MODEL[:1000])
    path, error = run_download(files, tmp_path)
    assert error == "" and Fake.ranges == [1000] and (tmp_path / "Tiny-Q4_K_M.gguf").read_bytes() == MODEL
    bad = [dict(files[0], path="b.gguf", sha="0" * 64)]
    path, error = run_download(bad, tmp_path)
    assert path == "" and "uszkodzony" in error and not list(tmp_path.glob("b.gguf*"))


def test_install_switch_off_and_remove_a_plugin(server):
    entries = plugins_hub.catalog("o/market")
    assert [e["name"] for e in entries] == ["helper", "outside", "onlymcp"]
    meta = plugins_hub.install_plugin(entries[0])
    assert (meta["commands"], meta["skills"], meta["skipped"]) == (1, 1, ["hooki"])
    assert not list(plugins.installed_dir().rglob("*.sh"))
    assert plugins.commands()["powitaj"]["description"] == "Powitanie"
    assert plugins.skills()["styl"]["description"] == "Styl kodu"
    pid = plugins_hub.installed()[0]["id"]
    plugins_hub.set_enabled(pid, False)
    assert "styl" not in plugins.skills() and "powitaj" not in plugins.commands()
    plugins_hub.remove_plugin(pid)
    assert plugins_hub.installed() == []
    assert plugins_hub.install_plugin(entries[1])["skills"] == 1            # from another repository
    with pytest.raises(ValueError, match="MCP"):
        plugins_hub.install_plugin(entries[2])


def test_both_centres_in_the_window(server, tmp_path):
    cfg = Config(tmp_path / "c.json")
    cfg.data.update(check_updates=False, models_dir=str(tmp_path / "models"))
    win = MainWindow(cfg, SessionStore(tmp_path / "s"))
    win.models.open_library()
    hub = win.pages.page_widget
    hub.show_tab(1)
    panel = hub.download
    panel.run_search()
    assert wait(lambda: panel.rows and "org/Tiny-GGUF" in panel.cards)
    panel.cards["org/Tiny-GGUF"].clicked.emit()                # the model's page
    assert wait(lambda: panel._chosen() and "Opis modelu" in panel.about.toPlainText())
    assert "license" not in panel.about.toPlainText() and panel.run.text() == "Pobierz"
    assert not panel.gear.isEnabled() and panel.quant.count() == 2
    panel.run.click()
    assert wait(lambda: not win.downloads.running)
    assert (tmp_path / "models/org/Tiny-GGUF/Tiny-Q4_K_M.gguf").read_bytes() == MODEL
    assert wait(lambda: panel.run.text() == "▶  Uruchom") and panel.gear.isEnabled()
    loads = []
    win.models.load_model = lambda path, reload=False: loads.append(path)
    panel.run.click()
    assert loads == [str(tmp_path / "models/org/Tiny-GGUF/Tiny-Q4_K_M.gguf")] and win.pages.page is None

    win.pages.open_plugins()
    page = win.pages.page_widget
    page.show_tab(1)
    assert wait(lambda: page.entries)
    page.store_buttons["helper"].click()
    assert wait(lambda: plugins_hub.installed())
    assert wait(lambda: page.switches)
    win.pages.close_page()
    win.close()
    app.processEvents()
