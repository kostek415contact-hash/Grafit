"""The permissions card and what each choice lets the model do."""
import os
import stat
import subprocess

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from grafit.modes import props
from grafit.workspace import isolate
from .test_agent import app, env, ask, wait  # noqa: F401

needs_bwrap = pytest.mark.skipif(not isolate.sandbox_works(), reason="bwrap does not work here")


def test_the_card_sets_the_permissions(env):
    win, _proj, _H = env
    win.show()
    pill = win.ui.mode_box
    pill.showPopup()
    assert pill.card.isVisible() and pill.card.parentWidget() is win and not pill.card.side.isVisible()
    pill.card.btn_level.click()
    assert pill.card.side.isVisible()
    pill.card.levels[1].click()
    assert win.cfg.data["sandbox_level"] == "high" and pill.card is None
    for index, edits, run in ((2, True, True), (1, True, False), (0, False, False)):
        pill.show_card(False)
        pill.card.modes[index].click()
        assert (win.cfg.data["auto_changes"], win.cfg.data["auto_run"]) == (edits, run)
        assert win.switches.auto_edits == edits and win.switches.runs_code == run
    pill.show_card(False)
    QTest.keyClick(pill.card, Qt.Key.Key_Escape)
    assert pill.card is None


def script(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


@needs_bwrap
def test_a_prop_script_reaches_only_its_stage(tmp_path, monkeypatch):
    home, root = tmp_path / "home", tmp_path / "project"
    (root / "Assets/Props").mkdir(parents=True)
    (root / "Assets/Props/door.prefab").write_text("original")
    home.mkdir()
    (home / "secret").write_text("secret")
    monkeypatch.setenv("HOME", str(home))
    (root / "Tools/Props").mkdir(parents=True)
    staged = props.stage(root, "Tools/Props/x.py")
    blender = script(tmp_path / "bin/blender", (
        'echo changed > %(r)s/Assets/Props/door.prefab\ncat %(h)s/secret > %(s)s/x.obj\n'
        'ln -s %(h)s/secret %(s)s/x.png\necho FBX > %(s)s/x.fbx\n') % {"r": root, "h": home, "s": staged})
    subprocess.run(props.command(blender, root / "Tools/Props/x.py", staged / "x.fbx", staged / "x.png", True),
                   shell=True, capture_output=True, timeout=60)
    fbx, png = root / "Assets/Props/x.fbx", root / ".grafit/previews/x.png"
    props.publish(staged, fbx, png)
    assert (root / "Assets/Props/door.prefab").read_text() == "original"
    assert fbx.read_text() == "FBX\n" and not png.exists()             # the link stayed behind
    assert not (png.with_suffix(".obj")).read_text()


@needs_bwrap
def test_the_high_level_isolates_tests_and_build(tmp_path, monkeypatch):
    home, root = tmp_path / "home", tmp_path / "project"
    for name in ("Assets", "ProjectSettings"):
        (root / name).mkdir(parents=True)
    (root / "ProjectSettings/ProjectVersion.txt").write_text("m_EditorVersion: 6000.0\n")
    (root / "Assets/Main.unity").write_text("scene")
    home.mkdir()
    (home / "secret").write_text("secret")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("MY_TOKEN", "abc")
    command = "cat %s/secret; echo bad > Assets/Main.unity; echo \"[$MY_TOKEN]\"; echo ok > out.txt" % home
    result = subprocess.run(isolate.wrap(command, root), shell=True, capture_output=True, text=True, timeout=60)
    assert "secret\n" not in result.stdout and "[]" in result.stdout
    assert (root / "Assets/Main.unity").read_text() == "scene" and (root / "out.txt").read_text() == "ok\n"
    assert isolate.wrap("true", home) == ""


@needs_bwrap
def test_run_automatically_starts_the_prop_without_asking(env, tmp_path):
    win, proj, H = env
    win.cfg.data["blender"] = script(tmp_path / "bin/blender", (
        'for a in "$@"; do l3="$l2"; l2="$l1"; l1="$a"; done\n'
        'echo FBX > "$l2"; echo PNG > "$l1"; echo "GRAFIT_OK objects=1"\n'))
    win.ui.kind_box.setCurrentIndex(2)
    win.ui.mode_box.choose(2)
    H.script = [{"tool_calls": [{"name": "create_file", "arguments": {"path": "Tools/Props/r.py", "content": "x\n"}}]},
                {"text": ["ok"]}]
    ask(win, "zrób skrzynię")
    fbx = proj.root / "Assets/Props/r.fbx"
    assert wait(lambda: fbx.exists() and not win.switches.busy, 20)
    assert not (proj.root / ".grafit/stage/r").exists()
