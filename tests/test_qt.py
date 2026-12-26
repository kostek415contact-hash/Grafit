import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
pytest.importorskip("PyQt6")
from PyQt6.QtCore import QEventLoop, QTimer
from PyQt6.QtWidgets import QApplication

from grafit.llm.client import StreamWorker
from grafit.core.config import DEFAULT_PROFILE
from grafit.llm.server import build_args
from . import fake_llama

app = QApplication.instance() or QApplication([])


def run_worker(mode, partial=None):
    httpd = fake_llama.start()
    port = httpd.server_address[1]
    w = StreamWorker("127.0.0.1", port, mode, [{"role": "user", "content": "hi"}], partial, dict(DEFAULT_PROFILE))
    got, result = [], {}
    loop = QEventLoop()
    w.chunk.connect(lambda k, t: got.append((k, t)))
    w.done.connect(lambda i: (result.update(i), loop.quit()))
    w.failed.connect(lambda e: (result.update(error=e), loop.quit()))
    QTimer.singleShot(5000, loop.quit)
    w.start()
    loop.exec()
    w.wait(2000)
    httpd.shutdown()
    return got, result


def test_chat_stream():
    got, r = run_worker("chat")
    assert "".join(t for _, t in got) == "Hello world"
    assert r["finish"] == "stop" and r["tps"] == 42.5 and not r["stopped"]


def test_continue_is_prefilled_by_the_server():
    got, r = run_worker("continue", partial={"content": "Hello", "reasoning": "r"})
    assert "".join(t for _, t in got) == " and more" and r["finish"] == "stop"
    (path, body), = fake_llama.Handler.log
    assert path == "/v1/chat/completions" and body["continue_final_message"] is True
    assert body["messages"][-1] == {"role": "assistant", "content": "Hello", "reasoning_content": "r"}


def test_connection_error_reports_failure():
    w = StreamWorker("127.0.0.1", 1, "chat", [], None, dict(DEFAULT_PROFILE))
    res = {}
    loop = QEventLoop()
    w.failed.connect(lambda e: (res.update(e=e), loop.quit()))
    QTimer.singleShot(5000, loop.quit)
    w.start()
    loop.exec()
    w.wait(2000)
    assert "e" in res


def test_build_args():
    p = dict(DEFAULT_PROFILE, model_path="/m/a.gguf", n_cpu_moe=30, cache_v="f16", extra_args="--no-mmap -np 1")
    a = build_args(p, "/bin/llama-server")
    assert a[:3] == ["/bin/llama-server", "-m", "/m/a.gguf"]
    assert ["--n-cpu-moe", "30"] == a[a.index("--n-cpu-moe"):a.index("--n-cpu-moe") + 2]
    assert "-ctk" in a and "-ctv" not in a and "--jinja" in a and a[-3:] == ["--no-mmap", "-np", "1"]
