"""The testing page, the program check, the report and the test project."""
import io
import subprocess
import sys
import threading

import pytest

from grafit.system import health, report, testplan, testproject, voice
from grafit.__main__ import log_error
from .test_agent import app, ask, env, roles, wait  # noqa: F401


def test_every_case_is_complete():
    cases = testplan.load()
    assert [c.ident for c in cases] == ["T%02d" % i for i in range(1, len(cases) + 1)]
    assert len(cases) >= 40 and all(c.section and any("Ma być:" in x for x in c.body) for c in cases)
    assert any(c.prompts for c in cases)


def test_report_hides_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    try:
        raise ValueError("token=abc123secret")
    except ValueError:
        log_error(*sys.exc_info())
    settings = {"remote": {"url": "https://u:pw@host/v1", "key": "sk-aaaaaaaaaa"},
                "plugin_env": {"p": {"X": "zzzz"}}, "commands": {"a": {"test": "API_KEY=q1w2e3 run"}}, "ctx": 16384,
                "max_tokens": 100}
    text = report.build(settings, ["srv --api-key hunter22 ok", "Authorization: Bearer tok999"], "✓ T01",
                        [(health.OK, "git", "x")])
    for secret in ("abc123secret", "sk-aaaaaaaaaa", "u:pw@", "zzzz", "q1w2e3", "hunter22", "tok999"):
        assert secret not in text, secret
    assert "16384" in text and '"max_tokens": 100' in text and "T01" in text and "ValueError" in text


def test_sample_project(tmp_path):
    path = testproject.create(tmp_path / "t")
    run = lambda: subprocess.run([sys.executable, "check.py"], cwd=path, capture_output=True).returncode
    assert run() != 0                                   # the test prompt has something to repair
    (path / "check.py").write_text("mine")
    testproject.create(path)
    assert (path / "check.py").read_text() == "mine"    # an existing folder is left alone


def test_page(env, tmp_path, monkeypatch):
    win, _proj, _H = env
    monkeypatch.setattr(testproject, "folder", lambda: tmp_path / "Grafit-test")
    monkeypatch.setattr(report, "folder", lambda: tmp_path / "raporty")
    monkeypatch.setattr(health, "check", lambda cfg: [(health.OK, "git", "x")])
    win.pages.open_testing()
    page = win.pages.page_widget.sections.current_widget()
    page.note.setText("coś nie tak")
    page.buttons["bad"].click()
    assert testplan.results()["T01"]["result"] == "bad" and page.list.currentRow() == 1
    page.insert("prompt próbny")
    assert win.pages.page is None and win.ui.input.toPlainText() == "prompt próbny"
    win.pages.open_testing()
    win.pages.page_widget.sections.current_widget().open_test_project()
    assert win.projects.project.name == "Grafit-test" and win.offers._commands()["test"] == "python3 check.py"
    win.pages.page_widget.sections.current_widget().save_report()
    assert wait(lambda: list((tmp_path / "raporty").glob("*.txt")))
    assert "coś nie tak" in next((tmp_path / "raporty").glob("*.txt")).read_text()


def test_speech_model_download_is_one_and_shows_progress(env, monkeypatch):
    win, _proj, _H = env
    data = b"lmgg" + b"x" * 5_000_000
    gate, opened = threading.Event(), []

    class Reply(io.BytesIO):
        headers = {"Content-Length": str(len(data))}

        def read(self, n=-1):
            if self.tell() >= 2_000_000:
                gate.wait(10)
            return super().read(n)

    monkeypatch.setattr(voice.urllib.request, "urlopen", lambda *a, **k: opened.append(1) or Reply(data))
    win.pages.open_voice()
    win.pages.page_widget.sections.current_widget().btn.click()
    assert wait(lambda: not win.pages.page_widget.sections.current_widget().bar.isHidden() and win.pages.page_widget.sections.current_widget().bar.value() > 0)
    win.pages.close_page()
    win.pages.open_voice()                                      # back on the page while it still runs
    assert not win.pages.page_widget.sections.current_widget().btn.isEnabled() and not win.pages.page_widget.sections.current_widget().bar.isHidden()
    win.pages.page_widget.sections.current_widget().download()
    gate.set()
    assert wait(lambda: win.pages.page_widget.sections.current_widget().bar.isHidden() and voice.model())
    assert len(opened) == 1 and voice.model().stat().st_size == len(data)
    assert not list(voice.models_dir().glob("*.part"))


def test_cut_off_download_is_refused(monkeypatch):
    class Reply(io.BytesIO):
        headers = {"Content-Length": "9000000"}

    monkeypatch.setattr(voice.urllib.request, "urlopen", lambda *a, **k: Reply(b"lmgg" + b"x" * 2_000_000))
    with pytest.raises(RuntimeError):
        voice.download_model()
    assert voice.model() is None and not list(voice.models_dir().glob("*.part"))


def test_dictation_through_python_bindings(tmp_path, monkeypatch):
    pkg = tmp_path / "lib" / "pywhispercpp"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "model.py").write_text(
        "class Seg:\n    text = ' zażółć '\n\n\nclass Model:\n    def __init__(self, path, **kw): pass\n"
        "    def transcribe(self, path, language): return [Seg(), Seg()]\n")
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "lib"))
    monkeypatch.syspath_prepend(str(tmp_path / "lib"))
    monkeypatch.setattr(voice, "binary", lambda: None)
    sound = tmp_path / "a.wav"
    sound.write_bytes(b"x" * 8000)
    assert voice.transcribe(sound, tmp_path / "m.bin", "pl") == "zażółć zażółć" and not sound.exists()
