"""The testing page, the program check, the report and the test project."""
import subprocess
import sys

from grafit import health, report, testplan, testproject
from grafit.__main__ import log_error
from .test_agent import app, ask, env, roles, wait          # noqa: F401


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
    win.open_testing()
    page = win.page_widget
    page.note.setText("coś nie tak")
    page.buttons["bad"].click()
    assert testplan.results()["T01"]["result"] == "bad" and page.list.currentRow() == 1
    page.insert("prompt próbny")
    assert win.page is None and win.input.toPlainText() == "prompt próbny"
    win.open_testing()
    win.page_widget.open_test_project()
    assert win.project.name == "Grafit-test" and win._commands()["test"] == "python3 check.py"
    win.page_widget.save_report()
    assert wait(lambda: list((tmp_path / "raporty").glob("*.txt")))
    assert "coś nie tak" in next((tmp_path / "raporty").glob("*.txt")).read_text()
