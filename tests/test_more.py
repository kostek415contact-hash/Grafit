"""Editing and repeating messages, chat names, colours, pull and branches, game errors, backup."""
import json
import re
import shutil
import subprocess
import zipfile

import pytest

from grafit.system import backup
from grafit.workspace import gitrepo, playlog
from grafit.ui.highlight import colorize, diff_line
from .test_agent import app, ask, env, roles, wait  # noqa: F401


def plain(html):
    return re.sub(r"<[^>]+>", "", html)


def answered(win, text):
    return wait(lambda: not win.switches.busy and win.chats.session.messages[-1].get("content") == text)


def test_edit_and_regenerate(env):
    win, _proj, H = env
    H.script = [{"text": ["jeden"]}, {"text": ["dwa"]}, {"text": ["trzy"]}, {"text": ["cztery"]}]
    ask(win, "pytanie A")
    assert answered(win, "jeden")
    ask(win, "pytanie B")
    assert answered(win, "dwa")
    win.chats.regenerate()
    assert answered(win, "trzy") and roles(win) == ["user", "assistant"] * 2
    win.chats.edit_message(0)
    assert win.ui.input.toPlainText() == "pytanie A" and len(win.chats.session.messages) == 4    # nothing lost yet
    win.ui.input.setPlainText("pytanie C")
    win.chats.send()
    assert answered(win, "cztery")
    assert [m["content"] for m in win.chats.session.messages] == ["pytanie C", "cztery"]
    assert 'href="msg:0"' in win.ui.chat.toHtml() and 'href="regen:"' in win.ui.chat.toHtml()


def test_rename_chat(env):
    win, _proj, H = env
    H.script = [{"text": ["ok"]}]
    ask(win, "pierwsza wiadomość")
    assert answered(win, "ok")
    win.chats.rename_session(win.ui.list.item(0))
    win.ui.list.item(0).setText("Moja nazwa")
    assert win.chats.session.title == "Moja nazwa" and win.store.load(win.chats.session.id).title == "Moja nazwa"
    win.chats.edit_message(0)
    win.ui.input.setPlainText("inaczej")
    H.script = [{"text": ["ok2"]}]
    win.chats.send()
    assert answered(win, "ok2") and win.chats.session.title == "Moja nazwa"


def test_colours_keep_the_text():
    code = 'public void Jump() { var s = "<a> // no"; // yes\n  return 12; }'
    assert plain(colorize(code, "cs")).replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"') == code
    assert colorize(code, "cs").count("<span") >= 5 and "<span" not in colorize(code, "")
    assert "<span" in diff_line("+x = 1", "py") and plain(diff_line("+x = 1", "py")) == "+x = 1"


@pytest.mark.skipif(not shutil.which("git"), reason="no git")
def test_pull_and_branches(tmp_path):
    def git(root, *args):
        subprocess.run(["git", "-C", str(root), "-c", "user.email=a@b", "-c", "user.name=a", *args], check=True,
                       capture_output=True)
    server, first, second = tmp_path / "server.git", tmp_path / "one", tmp_path / "two"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(server)], check=True, capture_output=True)
    for d in (first, second):
        subprocess.run(["git", "clone", str(server), str(d)], check=True, capture_output=True)
    (first / "a.txt").write_text("1\n")
    git(first, "add", "-A")
    git(first, "commit", "-m", "a")
    git(first, "push", "origin", "HEAD:main")
    git(second, "fetch")
    git(second, "switch", "main")
    (first / "a.txt").write_text("2\n")
    git(first, "commit", "-am", "b")
    git(first, "push", "origin", "HEAD:main")
    assert gitrepo.pull(second) == "pobrano zmiany" and (second / "a.txt").read_text() == "2\n"
    gitrepo.switch(second, "nowa", create=True)
    assert gitrepo.branch(second) == "nowa" and {"main", "nowa"} <= set(gitrepo.branches(second))
    with pytest.raises(gitrepo.GitError):
        gitrepo.switch(second, "--force")


def test_errors_of_the_running_game(env, tmp_path, monkeypatch):
    win, proj, H = env
    log = tmp_path / "Editor.log"
    log.write_text("start\nNullReferenceException: Object reference not set\n"
                   "  at Player.Update () [0x0] in <x>:0\nPlayer.Update () (at Assets/Scripts/Player.cs:3)\n\n"
                   "no health\nUnityEngine.Debug:LogError (object)\nPlayer:Start () (at Assets/Scripts/Player.cs:9)\n\n")
    found, size = playlog.errors(log)
    assert [m.split(":")[0] for m, _f, _n in found] == ["NullReferenceException", "no health"]
    assert playlog.errors(log, size)[0] == []
    monkeypatch.setattr(win.projects, "_unity_log", lambda: log)
    H.script = [{"text": ["Poprawiam."]}]
    win.projects.play_errors()
    win.ui.ask.buttons[0].click()
    assert answered(win, "Poprawiam.")
    assert "Player.cs:3" in win.chats.session.messages[0]["content"]
    win.projects.play_errors()
    assert win.ui.ask.isHidden()                                  # already passed on


def test_backup_and_restore(env, tmp_path, monkeypatch):
    win, _proj, H = env
    monkeypatch.setenv("HOME", str(tmp_path / "me"))
    H.script = [{"text": ["ok"]}]
    ask(win, "zapamiętaj")
    assert answered(win, "ok")
    win.cfg.data["plugin_env"] = {"p": {"TOKEN": "s3cret"}}
    win.cfg.data["remote"]["key"] = "k3y"
    path = backup.make(win.cfg, win.store)
    with zipfile.ZipFile(path) as z:
        text = z.read("config.json").decode()
    assert "s3cret" not in text and "k3y" not in text
    sid = win.chats.session.id
    win.store.delete(sid)
    win.cfg.data["compact_at"] = 55
    assert backup.restore(win.cfg, win.store, path) == 1
    assert win.cfg.data["compact_at"] == 80 and win.store.load(sid).title == "zapamiętaj"
    assert win.cfg.data["remote"]["key"] == "k3y" and win.cfg.data["plugin_env"]["p"]["TOKEN"] == "s3cret"
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("config.json", json.dumps({"profiles": [], "plugin_run": {"x": {"hooks": True}}}))
        z.writestr("sessions/../../evil.json", "{}")
    assert backup.restore(win.cfg, win.store, bad) == 0 and "x" not in win.cfg.data["plugin_run"]
    win.pages.open_backup()
    win.pages.open_help()
    assert win.pages.page is not None
