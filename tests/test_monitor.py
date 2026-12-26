import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QApplication

from grafit.system import sysstats
from grafit.core.config import Config
from grafit.ui.main_window import MainWindow
from grafit.ui.pages.monitor import MonitorPage
from grafit.chat.sessions import SessionStore

app = QApplication.instance() or QApplication([])


def test_readouts():
    a = sysstats.cpu_times("cpu  10 0 10 80 0 0 0 0\ncpu0 10 0 10 80 0 0 0 0\nintr 1\n")
    b = sysstats.cpu_times("cpu  60 0 10 130 0 0 0 0\ncpu0 60 0 10 130 0 0 0 0\n")
    assert sysstats.cpu_percent(a, b) == [50.0, 50.0]
    m = sysstats.memory("MemTotal: 2097152 kB\nMemAvailable: 1048576 kB\nSwapTotal: 1048576 kB\nSwapFree: 524288 kB\n")
    assert (m["total"], m["used"], m["swap_used"]) == (2.0, 1.0, 0.5)
    net = "h\nh\n lo: 9 0 0 0 0 0 0 0 9\n eth0: 100 0 0 0 0 0 0 0 200\n"
    assert sysstats.net_bytes(net) == (100, 200)
    disks = "8 0 sda 1 0 2 0 1 0 4 0 0\n8 1 sda1 1 0 2 0 1 0 4 0 0\n259 0 nvme0n1 1 0 2 0 1 0 4 0 0\n"
    assert sysstats.disk_bytes(disks) == (2048, 4096)
    assert sysstats.rate(10) == "10 B/s" and sysstats.rate(2_100_000) == "2.1 MB/s"


@pytest.fixture
def win(tmp_path):
    cfg = Config(tmp_path / "c.json")
    cfg.data["check_updates"] = False
    w = MainWindow(cfg, SessionStore(tmp_path / "s"))
    yield w
    w.pages.close_page()
    w.close()                       # stops the GPU poller and the timers
    app.processEvents()


def test_monitor_shows_requests_and_stops_when_left(win):
    win.ui.input.setPlainText("")
    win.chats.new_session()
    win.chats.session.messages.append({"role": "user", "content": "<b>Napisz klasę</b>"})
    win.answers.request_ctx = 1000
    win.answers._log_request({"tokens": 30, "first_token_s": 0.5,
                      "timings": {"prompt_n": 100, "cache_n": 200, "predicted_n": 30,
                                  "prompt_per_second": 500, "predicted_per_second": 25}})
    win.pages.open_monitor()
    page = win.pages.page_widget
    assert isinstance(page, MonitorPage) and page.timer.isActive()
    assert page.tiles["requests"][0].text() == "1" and page.ctx_rows["free"].text() == "670"
    assert "&lt;b&gt;" in page.recent.text() and page.tiles["first"][0].text() == "0.50"
    page.show_gpu("NVIDIA GeForce RTX 3050, 28, 46, 14.0, 7301, 8192\n")
    assert page.gpu_head.text() == "RTX 3050" and "7.13 / 8.00" in page.vram.text()
    page.show_gpu("")
    assert "nvidia-smi" in page.gpu_info.text()
    win.pages.close_page()
    assert not page.timer.isActive()


def test_settings_search_keeps_matching_rows(win):
    win.pages.open_settings()
    nav = win.pages.page_widget.sections
    assert nav.names()[0] == "Ogólne" and "Wczytywanie modelu" not in nav.names()
    nav.search.setText("zasobnika")
    assert nav.menu.currentItem().text() == "Ogólne"
    nav.search.setText("searxng")
    assert nav.menu.currentItem().text() == "Internet"
    nav.search.setText("")
    assert not any(nav.menu.item(i).isHidden() for i in range(nav.menu.count()))
