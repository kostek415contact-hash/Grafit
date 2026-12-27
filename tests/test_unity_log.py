import os

from grafit.workspace import unitycheck, unityrun
from .test_agent import app, env, wait  # noqa: F401


def test_the_log_inside_the_project_is_read_when_it_is_the_newer_one(tmp_path, monkeypatch):
    """Newer editors write Logs/Editor.log in the project: compile errors were reported as none."""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "games"
    unity = root / "Server room"
    for folder in ("ProjectSettings", "Assets", "Logs"):
        (unity / folder).mkdir(parents=True)
    (unity / "ProjectSettings/ProjectVersion.txt").write_text("m_EditorVersion: 6000.7.0f1\n")
    (unity / "Assets/A.cs").write_text("")
    common = tmp_path / "home/.config/unity3d/Editor.log"
    common.parent.mkdir(parents=True)
    common.write_text("*** Tundra build success (1 seconds)\n")
    os.utime(common, (1, 1))
    log = unity / "Logs/Editor.log"
    error = "Assets/A.cs(10,6): error CS0246: The type or namespace name 'Header' could not be found"
    log.write_text(error + "\n*** Tundra build failed (0.5 seconds)\n")
    assert unitycheck.log_path(str(common), root) == log
    assert unitycheck.current(log, root) == [error]
    log.write_text(log.read_text() + "*** Tundra build success (0.5 seconds)\n")
    assert unitycheck.current(log, root) == []
    own = tmp_path / "Editor-mine.log"
    assert unitycheck.log_path(str(own), root) == own


def test_compiling_in_unity_after_the_model_changed_scripts(env, monkeypatch, tmp_path):
    win, proj, _H = env
    unity = proj.root
    (unity / "ProjectSettings").mkdir(exist_ok=True)
    (unity / "ProjectSettings/ProjectVersion.txt").write_text("m_EditorVersion: 6000.7.0f1\n")
    (unity / "Assets").mkdir(exist_ok=True)
    (unity / "Assets/A.cs").write_text("")
    error = "Assets/A.cs(1,1): error CS0246: missing"
    fake = tmp_path / "Unity"
    fake.write_text('#!/bin/sh\nwhile [ "$1" != -logFile ]; do shift; done\necho "%s" > "$2"\nexit 1\n' % error)
    fake.chmod(0o755)
    monkeypatch.setattr(unityrun, "find_editor", lambda _u: str(fake))
    monkeypatch.setattr(unityrun, "editor_open", lambda _u: False)
    sent = []
    monkeypatch.setattr(win.offers, "_send_errors", lambda *a: sent.append(a))
    win.projects.unity_mark = 0
    win.projects._unity_wait()
    assert not win.ui.ask.isHidden() and not sent               # asked first
    win.offers._compile_unity(unity)
    wait(lambda: sent)
    assert sent[0][2] == 1 and sent[0][3] == error
    # open editor with the helper script: it is told to refresh
    monkeypatch.setattr(unityrun, "editor_open", lambda _u: True)
    (unity / "Temp").mkdir(exist_ok=True)
    (unity / "Assets/Editor").mkdir(exist_ok=True)
    (unity / unityrun.HELPER).write_text(unityrun.HELPER_CODE)
    win.projects.unity_mark = 0
    win.projects._unity_wait()
    assert (unity / unityrun.FLAG).exists()
    win.projects.unity_timer.stop()
