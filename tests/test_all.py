"""Git view, Unity errors, dropped files, chat search and export, the wallet, MCP tool choice, agents."""
import json
import shutil
import stat
import subprocess
import sys

import pytest
from PyQt6.QtGui import QColor, QImage

from grafit.extensions import agents, keyring, plugins, mcp
from grafit.workspace import gitrepo, unitycheck
from grafit.core.config import Config
from grafit.ui.pages.git_page import GitPage
from .test_agent import app, ask, env, roles, wait  # noqa: F401

needs_git = pytest.mark.skipif(not shutil.which("git"), reason="no git")


def git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.email=a@b", "-c", "user.name=a", *args], check=True,
                   capture_output=True)


@needs_git
def test_git_view_commits_and_discards(env, monkeypatch):
    win, proj, _H = env
    for k in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"):
        monkeypatch.setenv(k, "a")
    for k in ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
        monkeypatch.setenv(k, "a@b")
    root = proj.root
    git(root, "init")
    (root / "one.txt").write_text("1\n")
    git(root, "add", "-A")
    git(root, "commit", "-m", "start")
    hook = root / ".git" / "hooks" / "pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    (root / "one.txt").write_text("2\n")
    (root / "new file.txt").write_text("x\n")
    win.projects.open_git()
    page = win.pages.page_widget
    assert isinstance(page, GitPage) and sorted(page.checked())[:2] == ["new file.txt", "one.txt"]
    assert "+2" in gitrepo.diff(root, "one.txt")
    page.message.setPlainText("change")
    page.commit()                                            # repository hooks are off unless asked for
    assert "change" in page.status.text() and gitrepo.changes(root) == []
    (root / "one.txt").write_text("3\n")
    page.refresh()
    page.discard()
    assert (root / "one.txt").read_text() == "3\n"           # the first click only asks
    page.discard()
    assert (root / "one.txt").read_text() == "2\n"
    assert any(f.read_text() == "3\n" for f in (root / ".grafit/backups/git").iterdir())


def test_unity_errors_come_back(env, tmp_path, monkeypatch):
    win, proj, H = env
    log = tmp_path / "Editor.log"
    log.write_text("old\n*** Tundra build failed\n")
    monkeypatch.setattr(unitycheck, "log_path", lambda configured="", root=None: log)
    H.script = [{"tool_calls": [{"name": "edit_file", "arguments": {
        "path": "Assets/Scripts/Player.cs", "old_str": "void Jump() { }", "new_str": "void Jump() { y; }"}}]},
        {"text": ["Gotowe."]}, {"text": ["Poprawiam."]}]
    ask(win, "zmień")
    assert wait(lambda: win.agent.awaiting is not None)
    win.changes.approve_edit()
    assert wait(lambda: not win.switches.busy and win.projects.unity_timer.isActive())
    win.projects._unity_poll()
    assert win.ui.ask.isHidden()                                 # nothing compiled yet
    with open(log, "a") as f:
        f.write("Assets/Scripts/Player.cs(3,5): error CS0201: bad statement\n*** Tundra build failed\n")
    win.ui.ask.close_bar()
    win.projects._unity_poll()
    assert not win.ui.ask.isHidden() and "CS0201" in win.ui.ask.label.text()
    win.ui.ask.buttons[0].click()
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1]["content"] == "Poprawiam.")
    assert any("CS0201" in m.get("content", "") for m in win.chats.session.messages if m["role"] == "user")


def test_dropped_and_pasted_files(env, tmp_path):
    win, proj, _H = env
    outside = tmp_path / "notes from disk.txt"
    outside.write_text("hello")
    win.composer.attach_files([str(outside)])
    image = QImage(8, 8, QImage.Format.Format_RGB32)
    image.fill(QColor("red"))
    win.composer.attach_image(image)
    text = win.ui.input.toPlainText()
    assert '@".grafit/attachments/notes from disk.txt"' in text and "wklejone" not in text    # no path for pictures
    assert len(win.composer.pictures) == 1 and win.composer.pictures[0].startswith(".grafit/attachments/wklejone-")
    assert not win.ui.strip.isHidden()
    assert (proj.root / ".grafit/attachments/.gitignore").read_text() == "*\n"


def test_search_in_chats_and_export(env, tmp_path, monkeypatch):
    win, _proj, H = env
    monkeypatch.setenv("HOME", str(tmp_path / "me"))
    H.script = [{"text": ["Odpowiedź o teleporcie."]}]
    ask(win, "pytanie")
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1]["content"])
    win.ui.search.setText("teleporcie")
    assert not win.ui.list.item(0).isHidden()
    win.ui.search.setText("czegoś takiego nie ma")
    assert win.ui.list.item(0).isHidden()
    win.chats.export_chat()
    saved = next((tmp_path / "me" / "Documents" / "Grafit").glob("*.md")).read_text()
    assert "## Ty" in saved and "teleporcie" in saved


def test_token_goes_to_the_wallet(tmp_path, monkeypatch):
    tool = tmp_path / "bin" / "secret-tool"
    tool.parent.mkdir()
    tool.write_text("""#!%s
import sys, pathlib
a = sys.argv[1:]
box = pathlib.Path(%r)
if a[0] == "store": box.write_text(sys.stdin.read())
elif a[0] == "lookup": sys.stdout.write(box.read_text() if box.exists() else "")
elif a[0] == "clear": box.unlink(missing_ok=True)
""" % (sys.executable, str(tmp_path / "wallet")))
    tool.chmod(tool.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", str(tool.parent))
    cfg = Config(tmp_path / "c.json")
    assert keyring.save(cfg, "p", "TOKEN", "s3cret") == "wallet"
    cfg.save()
    assert "s3cret" not in (tmp_path / "c.json").read_text()
    assert keyring.values(cfg.data["plugin_env"]["p"], "p") == {"TOKEN": "s3cret"}
    keyring.forget(cfg, "p")
    assert not (tmp_path / "wallet").exists()


def test_switched_off_mcp_tools_are_not_offered():
    class S:
        pid, name = "p", "srv"
        tools = [{"name": "a"}, {"name": "b", "description": "x" * 90}]
    assert list(mcp.schemas([S()], {"p": {"srv": ["b"]}})[1]) == ["mcp__srv__a"]
    assert mcp.tool_list(S())[1][1] > 30


def test_plugin_agent_reads_and_reports(env, monkeypatch, tmp_path):
    win, _proj, H = env
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    root = plugins.installed_dir() / "m--a"
    (root / "agents").mkdir(parents=True)
    (root / "agents" / "scout.md").write_text("---\nname: scout\ndescription: Finds things\n---\nBe brief.")
    assert agents.agents()["scout"]["body"] == "Be brief."
    seen = []

    def fake(self, messages, tools):
        seen.append(([t["function"]["name"] for t in tools], messages[0]["content"]))
        if len(seen) == 1:
            return {"tool_calls": [{"id": "1", "function": {"name": "create_file",
                                                             "arguments": json.dumps({"path": "x", "content": ""})}},
                                   {"id": "2", "function": {"name": "search",
                                                             "arguments": json.dumps({"pattern": "Jump"})}}]}
        seen.append([m["content"] for m in messages if m["role"] == "tool"])
        return {"content": "report: Player.cs"}
    monkeypatch.setattr(agents.AgentWorker, "_ask", fake)
    H.script = [{"tool_calls": [{"name": "run_agent", "arguments": {"name": "scout", "task": "find Jump"}}]},
                {"text": ["ok"]}]
    ask(win, "poszukaj")
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1]["content"] == "ok")
    assert win.chats.session.messages[2]["content"] == "report: Player.cs"
    assert seen[0][0] == ["list_dir", "api_summary", "read_file", "search"] and "Be brief." in seen[0][1]
    refused, found = seen[-1]
    assert refused.startswith("Error") and "Player.cs" in found
