import io, os, subprocess, zipfile
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from grafit.workspace import tasks
from grafit.system import updater
from grafit.core.config import Config
from grafit.workspace.runner import CommandRunner
from .test_agent import env, ask, wait, roles  # noqa: F401  (fixture)

app = QApplication.instance() or QApplication([])
ROOT = Path(__file__).resolve().parent.parent

ROADMAP = """# R

## Teraz
- [ ] pierwsze
- [x] drugie

## Następne
- [ ] kiedyś
"""


def test_tasks_parse_update():
    assert [(d, t) for _, d, t in tasks.parse(ROADMAP)] == [(False, "pierwsze"), (True, "drugie")]
    out = tasks.update(ROADMAP, add=["trzecie", "Drugie"], done=["PIERWSZE", "nie ma"])
    assert [(d, t) for _, d, t in tasks.parse(out)] == [(True, "pierwsze"), (True, "drugie"), (False, "trzecie")]
    assert out.index("trzecie") < out.index("## Następne")
    assert tasks.update(ROADMAP) == ROADMAP
    assert "## Teraz" in tasks.update("# pusto\n", add=["a"])


def test_update_tasks_tool_and_card(env):
    win, proj, H = env
    H.script = [{"tool_calls": [{"name": "update_tasks", "arguments": {"add": ["napraw skok", "dodaj dźwięk"]}}]},
                {"text": ["plan gotowy"]}]
    ask(win, "zaplanuj")
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1].get("content") == "plan gotowy")
    assert "- [ ] napraw skok" in (proj.root / "ROADMAP.md").read_text()
    assert win.ui.tasks.list.count() == 2 and not win.ui.tasks.isHidden() and not win.offers.run_changed
    win.ui.tasks.list.item(0).setCheckState(Qt.CheckState.Checked)
    assert wait(lambda: "- [x] napraw skok" in (proj.root / "ROADMAP.md").read_text())
    assert "1/2" in win.ui.tasks.head.text()


EDIT = {"name": "edit_file", "arguments": {"path": "Assets/Scripts/Player.cs", "old_str": "Move", "new_str": "Run"}}
FIX = {"name": "edit_file", "arguments": {"path": "Assets/Scripts/Player.cs", "old_str": "Run", "new_str": "RunFixed"}}


def test_checks_need_consent_and_errors_go_back(env):
    win, proj, H = env
    marker = proj.root / "ran.txt"
    cmd = "echo x >> ran.txt; grep -q RunFixed Assets/Scripts/Player.cs || { echo BLAD-KOMPILACJI; exit 1; }"
    win.cfg.data["commands"][str(proj.root)] = {"test": cmd, "build": ""}
    H.script = [{"tool_calls": [EDIT]}, {"text": ["zrobione"]}, {"tool_calls": [FIX]}, {"text": ["poprawione"]}]
    ask(win, "zmień")
    assert wait(lambda: win.agent.awaiting is not None)
    win.changes.approve_edit()
    assert wait(lambda: not win.switches.busy and not win.ui.ask.isHidden())
    assert not marker.exists() and cmd in win.ui.ask.label.text()          # nothing ran without consent
    assert [b.text() for b in win.ui.ask.buttons] == ["Uruchom testy", "Pomiń"]
    win.ui.ask.check.setChecked(True)
    win.ui.ask.buttons[0].click()
    assert wait(lambda: win.agent.awaiting is not None, 15)                    # model got the error and proposes a fix
    sent = [b for p, b in H.log if p == "/v1/chat/completions"][-1]["messages"][-1]["content"]
    assert "BLAD-KOMPILACJI" in sent and "exit code 1" in sent
    win.changes.approve_edit()                                                   # "don't ask again" -> runs by itself
    assert wait(lambda: not win.switches.busy and "OK" in win.ui.lbl_stats.text(), 15)
    assert marker.read_text().count("x") == 2
    assert "nieudane" in win.ui.chat.toPlainText()


def test_auto_accept_edits_always_asks_before_running(env):
    win, proj, H = env
    win.cfg.data["commands"][str(proj.root)] = {"test": "touch ran.txt"}
    win.offers.auto_check = "test"
    win.ui.mode_box.setCurrentIndex(1)
    H.script = [{"tool_calls": [EDIT]}, {"text": ["ok"]}]
    ask(win, "x")
    assert wait(lambda: not win.switches.busy and not win.ui.ask.isHidden())
    assert not (proj.root / "ran.txt").exists() and win.ui.ask.check.isHidden()


def test_runner_stop_kills_child_processes(tmp_path):
    r = CommandRunner()
    got = []
    r.finished.connect(lambda c, o: got.append(c))
    r.start("echo start; (sleep 3; touch late.txt) & sleep 30", str(tmp_path))
    wait(lambda: False, 0.5)
    r.kill()
    assert wait(lambda: got, 5)
    wait(lambda: False, 3.2)
    assert got[0] != 0 and not (tmp_path / "late.txt").exists()


def test_settings_and_other_views_open_inside_the_window(env):
    win, proj, H = env
    for opener in (win.pages.open_settings, win.pages.open_logs, win.projects.open_project_dialog, win.models.open_library):
        opener()
        app.processEvents()
        assert win.pages.page is not None and not win.pages.page_widget.isWindow()
        win.pages.close_page()
        assert win.ui.pages.currentIndex() == 0
    win.pages.open_settings()
    win.pages.page_widget.reject()                         # Esc / cancel
    assert win.pages.page is None and win.ui.pages.currentIndex() == 0
    win.pages.open_model_settings()
    win.ui.model_panel.settings.widgets["ctx"].setValue(8192)
    win.ui.model_panel.settings._finish("save")
    assert win.switches.profile()["ctx"] == 8192
    win.pages.open_settings()
    win.chats.new_session()
    assert win.pages.page is None


def make_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, d in files.items():
            z.writestr(n, d)
    return buf.getvalue()


def test_updater_installs_safely(tmp_path):
    root = tmp_path / "app"
    (root / "grafit").mkdir(parents=True)
    (root / "grafit/__init__.py").write_text('__version__ = "0.7.0"\n')
    good = make_zip({"Grafit-main/grafit/__init__.py": '__version__ = "0.8.0"\n', "Grafit-main/grafit/new.py": "x = 1\n",
                     "Grafit-main/README.md": "r", "Grafit-main/other/evil.sh": "no"})
    assert updater.install(good, root, tmp_path / "bak") == "0.8.0"
    assert (root / "grafit/new.py").exists() and not (root / "other").exists()
    assert "0.7.0" in (tmp_path / "bak/__init__.py").read_text()
    assert updater.newer("0.10.0", "0.9.1") and not updater.newer("0.7.0", "0.7.0")
    for bad in ({"a/readme": "x"},
                {"G/grafit/__init__.py": '__version__="1.0"', "G/grafit/../../x": "y"},
                {"G/grafit/__init__.py": '__version__="1.0"', "G/grafit/broken.py": "def ("}):
        with pytest.raises((ValueError, SyntaxError)):
            updater.install(make_zip(bad), root, tmp_path / "bak2")
    assert "0.8.0" in (root / "grafit/__init__.py").read_text()
    (root / ".git").mkdir()
    with pytest.raises(ValueError, match="git"):
        updater.install(good, root, tmp_path / "bak3")


def test_install_script_and_migration(tmp_path):
    home = tmp_path / "home"
    old = home / ".config/kod-lokalny"
    old.mkdir(parents=True)
    (old / "config.json").write_text('{"server_binary": "/moj/llama-server"}')
    (home / ".local/share/kod-lokalny/sessions").mkdir(parents=True)
    (home / ".local/share/kod-lokalny/sessions/a.json").write_text("{}")
    environ = dict(os.environ, HOME=str(home))
    environ.pop("XDG_CONFIG_HOME", None)
    environ.pop("XDG_DATA_HOME", None)
    subprocess.run(["sh", str(ROOT / "install.sh")], check=True, env=environ, capture_output=True)
    assert (home / ".local/bin/grafit").exists() and (home / ".local/share/grafit/app/grafit/__main__.py").exists()
    code = ("import sys; sys.path.insert(0, %r); from grafit.core.paths import config_dir, data_dir; "
            "print((config_dir()/'config.json').read_text()); print((data_dir()/'sessions/a.json').exists())"
            % str(home / ".local/share/grafit/app"))
    out = subprocess.run(["python3", "-c", code], env=environ, capture_output=True, text=True, check=True).stdout
    assert "/moj/llama-server" in out and "True" in out
