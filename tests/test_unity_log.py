import os

from grafit.workspace import unitycheck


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
