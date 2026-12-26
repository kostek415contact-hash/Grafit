"""News card, plan mode, restore points, code search, the terminal and dictation."""
import os
import stat
import sys

from grafit.ui.pages.update_panel import UpdatePanel
from grafit.workspace import codeindex, restore
from grafit.ui import news
from grafit.system import updater, voice
from .test_agent import app, ask, env, roles, wait  # noqa: F401


def script_file(path, text):
    path.write_text("#!%s\n%s" % (sys.executable, text))
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def test_changelog_and_cards(env):
    win, _proj, _H = env
    text = "# x\n## 2.0.0\n- <b>nowe</b>\n## 1.0.0\n- stare\n"
    assert news.between(text, "1.0.0", "2.0.0") == ["<b>nowe</b>"]
    assert news.between(news.local(), "0.18.0", "0.19.0")
    win.pages.show_new_version("99.0.0", "## 99.0.0\n- <b>nowe</b>\n")
    assert "<b>nowe</b>" in win.pages.news_card.text.text() and len(win.pages.news_card.buttons) == 3
    win.pages.news_card.buttons[0].click()
    assert isinstance(win.pages.page_widget.sections.current_widget(), news.NewsPage)
    win.cfg.data["seen_version"] = "0.18.0"
    win.pages.show_whats_new()
    assert win.pages.news_card.text.text().startswith("• ")
    win.pages.news_card.buttons[-1].click()


def test_update_button_opens_updates(env, monkeypatch):
    win, _proj, _H = env
    ran = []
    monkeypatch.setattr(UpdatePanel, "run_install", lambda self: ran.append(self.latest))
    win.pages.show_new_version("99.0.0", "")
    win.pages.news_card.buttons[-1].click()
    assert ran == ["99.0.0"]


def test_plan_first_then_work_and_restore(env):
    win, proj, H = env
    script = proj.root / "Assets/Scripts/Player.cs"
    before = script.read_text()
    H.log.clear()
    edit = {"name": "edit_file", "arguments": {"path": "Assets/Scripts/Player.cs", "old_str": "void Jump() { }",
                                              "new_str": "void Jump() { y(); }"}}
    H.script = [{"tool_calls": [edit]}, {"text": ["1. Zmienię Jump."]}, {"tool_calls": [edit]},
                {"text": ["Gotowe."]}]
    win.ui.btn_plan.setChecked(True)
    ask(win, "zmień skok")
    assert wait(lambda: not win.switches.busy and not win.ui.ask.isHidden())
    assert script.read_text() == before and "tryb planu" in win.chats.session.messages[2]["ui"]
    offered = [t["function"]["name"] for t in [b for p, b in H.log if p == "/v1/chat/completions" and b.get("tools")][0]["tools"]]
    assert "edit_file" not in offered and "find_code" in offered
    win.ui.ask.buttons[0].click()
    assert not win.ui.btn_plan.isChecked()
    assert wait(lambda: win.agent.awaiting is not None)
    win.changes.approve_edit()
    assert wait(lambda: not win.switches.busy)
    assert "y();" in script.read_text()
    (point, _when, _title, files), = restore.points(proj)
    assert files == ["Assets/Scripts/Player.cs"]
    assert restore.restore(proj, point) == (1, []) and script.read_text() == before
    assert len(restore.points(proj)) == 2                      # the restore can be undone as well
    assert restore.restore(proj, restore.points(proj)[0][0])[0] == 1 and "y();" in script.read_text()
    win.pages.open_restore()
    assert win.pages.page_widget.sections.current_widget().list.count() >= 2


def test_find_code(env):
    win, proj, _H = env
    (proj.root / "Assets/Scripts/Door.cs").write_text("class Door {\n    void OpenDoor() { }\n}\n")
    out = win.projects.toolbox.execute("find_code", {"query": "open door"})
    assert out.text.startswith("Assets/Scripts/Door.cs:1-")
    assert codeindex.words("NetworkPlayer_id2") [:3] == ["networkplayer", "network", "player"]


def test_terminal(env):
    win, proj, _H = env
    win.pages.open_terminal()
    page = win.pages.page_widget
    page.input.setText("echo czesc; pwd")
    page.run()
    assert wait(lambda: not win.pages.shell.running)
    assert "czesc" in win.pages.shell.last and str(proj.root) in win.pages.shell.last
    page.input.setText("sleep 30 & sleep 30")
    page.run()
    assert win.pages.shell.running
    win.pages.shell.stop()
    assert wait(lambda: not win.pages.shell.running)
    page.send_to_model()
    assert "sleep 30" in win.ui.input.toPlainText() or win.ui.input.toPlainText() == ""


def test_dictation(env, tmp_path, monkeypatch):
    win, _proj, _H = env
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    script_file(bin_dir / "pw-record", """import sys, time, signal
open(sys.argv[-1], "wb").write(b"RIFF" + b"0" * 8000)
signal.signal(signal.SIGINT, lambda *a: sys.exit(0))
time.sleep(30)
""")
    script_file(bin_dir / "whisper-cli", "print('  dodaj skok  ')\n")
    model = tmp_path / "ggml-test.bin"
    model.write_bytes(b"lmgg")
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ["PATH"])
    win.cfg.data["voice"]["model"] = str(model)
    win.composer.toggle_dictation()
    path = win.composer.recording.path
    assert wait(lambda: path.stat().st_size > 4000)
    win.composer.toggle_dictation()
    assert wait(lambda: win.ui.input.toPlainText() == "dodaj skok")
    assert not path.exists()
    assert voice.missing(str(model)) == []
    win.pages.open_voice()
    assert "Gotowe" in win.pages.page_widget.sections.current_widget().state.text()
