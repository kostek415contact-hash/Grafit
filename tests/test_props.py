import os, shutil, stat, subprocess
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
from grafit.workspace import attach
from grafit.modes import props
from grafit.workspace.project import Project
from grafit.workspace.tools import ToolBox
from .test_agent import app, env, ask, wait  # noqa: F401

SPACED = "Server room/Assets/Scripts/Networking/Players/NetworkPlayer.cs"


def nested(tmp_path):
    root = tmp_path / "games"
    (root / SPACED).parent.mkdir(parents=True)
    (root / SPACED).write_text("class NetworkPlayer {}\n")
    (root / "Server room/ProjectSettings").mkdir(parents=True)
    (root / "Server room/ProjectSettings/ProjectVersion.txt").write_text("m_EditorVersion: 6000.7.0f1\n")
    (root / "Server room/Library").mkdir()
    (root / "Server room/Library/junk.cs").write_text("class Junk {}\n")
    return Project(root)


def test_mentions_with_spaces(tmp_path):
    p = nested(tmp_path)
    for text in ('popraw @"%s" teraz' % SPACED, "popraw @%s teraz" % SPACED, "zobacz @%s, proszę" % SPACED):
        full, names = attach.expand(text, p)
        assert names == [SPACED] and "class NetworkPlayer" in full, text
    assert attach.quote(SPACED) == '@"%s"' % SPACED and attach.quote("a.cs") == "@a.cs"


def test_library_of_nested_unity_project_is_hidden(tmp_path):
    p = nested(tmp_path)
    assert not any("Library" in f for f in attach.list_files(p))
    t = ToolBox(p)
    assert "Junk" not in t.execute("search", {"pattern": "class"}).text
    assert "Junk" not in t.summary.text(p.root)


def test_completion_with_spaces_in_window(env, tmp_path):
    win, proj, H = env
    other = nested(tmp_path / "n")
    win.projects.open_project(other.root)
    win.ui.input.insertPlainText("popraw @Server room/Assets/Scripts/Netw")
    assert not win.ui.mentions.isHidden() and win.ui.mentions.item(0).text() == SPACED
    win.composer._insert_mention(SPACED)
    assert win.ui.input.toPlainText() == 'popraw @"%s" ' % SPACED and win.ui.mentions.isHidden()


@pytest.fixture
def boxed(monkeypatch):
    """The window's prop flow also where bwrap is missing (CI): the fake Blender then runs without it."""
    if not props.sandbox_works():
        real = props.command
        monkeypatch.setattr(props, "sandbox_works", lambda: True)
        monkeypatch.setattr(props, "command", lambda b, s, f, p, _: real(b, s, f, p, False))


def test_prop_paths_and_command(tmp_path):
    unity = nested(tmp_path).root / "Server room"
    fbx, png = props.outputs(unity, "Tools/Props/rack.py")
    assert fbx == unity / "Assets/Props/rack.fbx" and png.name == "rack.png"
    cmd = props.command("/usr/bin/blender", unity / "Tools/Props/rack.py", fbx, png, True)
    assert "--unshare-net" in cmd and "--ro-bind / /" in cmd and "'%s'" % fbx.parent in cmd
    assert "bwrap" not in props.command("/usr/bin/blender", unity / "a.py", fbx, png, False)
    assert props.report("x\nGRAFIT_OK objects=1\n") == "objects=1"


def fake_blender(path, ok=True):
    body = ('for a in "$@"; do last3="$last2"; last2="$last1"; last1="$a"; done\n'
            'echo FBX > "$last2"; echo PNG > "$last1"; echo "GRAFIT_OK objects=2 triangles=24"\n'
            if ok else 'echo "Traceback: NameError boxx"; exit 1\n')
    path.parent.mkdir(exist_ok=True)
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


def test_prop_flow_asks_first_and_adds_unity_script(env, tmp_path, boxed):
    win, proj, H = env
    win.cfg.data["blender"] = fake_blender(tmp_path / "bin/blender")
    win.ui.kind_box.setCurrentIndex(2)
    win.ui.mode_box.setCurrentIndex(1)                          # even auto-accept must ask before running
    H.script = [{"tool_calls": [{"name": "create_file", "arguments": {"path": "Tools/Props/rack.py", "content": "import bpy\n"}}]},
                {"text": ["szafa gotowa"]}]
    ask(win, "zrób szafę rack")
    assert wait(lambda: not win.switches.busy and not win.ui.ask.isHidden())
    fbx = proj.root / "Assets/Props/rack.fbx"
    assert not fbx.exists() and "Tools/Props/rack.py" in win.ui.ask.label.text()
    system = [b for p, b in H.log if p == "/v1/chat/completions"][0]["messages"][0]["content"]
    assert "Mode: 3D prop" in system
    win.ui.ask.buttons[0].click()
    assert wait(lambda: win.offers.checking is None and fbx.exists(), 20)
    note = win.chats.session.messages[-1]
    assert note["role"] == "note" and "triangles=24" in note["content"]
    assert all(m["role"] != "note" for m in win.chats.session.api_messages())
    assert win.ui.ask.buttons[0].text() == "Dodaj skrypt"
    win.ui.ask.buttons[0].click()
    assert (proj.root / props.UNITY_SCRIPT).read_text().count("SaveAsPrefabAsset") == 1


def test_prop_error_goes_back_to_model(env, tmp_path, boxed):
    win, proj, H = env
    win.cfg.data["blender"] = fake_blender(tmp_path / "bin/blender", ok=False)
    H.script = [{"tool_calls": [{"name": "create_file", "arguments": {"path": "Tools/Props/x.py", "content": "boxx\n"}}]},
                {"text": ["ok"]}, {"text": ["poprawiam"]}]
    ask(win, "zrób")
    assert wait(lambda: win.agent.awaiting is not None)
    win.changes.approve_edit()
    assert wait(lambda: not win.switches.busy and not win.ui.ask.isHidden())
    win.ui.ask.buttons[0].click()
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1].get("content") == "poprawiam", 20)
    sent = [b for p, b in H.log if p == "/v1/chat/completions"][-1]["messages"][-1]["content"]
    assert "NameError boxx" in sent


def test_one_consent_covers_a_prop_and_stops_after_three_failures(env, tmp_path, boxed):
    win, proj, H = env
    win.cfg.data["blender"] = fake_blender(tmp_path / "bin/blender", ok=False)
    fix = [{"tool_calls": [{"name": "edit_file", "arguments": {"path": "Tools/Props/x.py", "old_str": "v%d" % n,
                                                               "new_str": "v%d" % (n + 1)}}]} for n in (0, 1)]
    H.script = [{"tool_calls": [{"name": "create_file", "arguments": {"path": "Tools/Props/x.py", "content": "v0\n"}}]},
                {"text": ["ok"]}, fix[0], {"text": ["ok"]}, fix[1], {"text": ["ok"]}]
    win.ui.mode_box.setCurrentIndex(1)
    ask(win, "zrób")
    assert wait(lambda: not win.switches.busy and not win.ui.ask.isHidden())
    win.ui.ask.buttons[0].click()                               # the only consent
    assert wait(lambda: not H.script and not win.switches.busy and not win.ui.ask.isHidden()
                and win.offers.prop_tries.get("Tools/Props/x.py") == 3, 30)
    assert "3" in win.ui.ask.label.text() and win.ui.ask.buttons[0].text() == "Próbuj dalej"
    win.offers.forget_answer()
    assert not win.offers.prop_allowed


def test_no_sandbox_no_run(env, tmp_path, monkeypatch):
    win, proj, _H = env
    win.cfg.data["blender"] = fake_blender(tmp_path / "bin/blender")
    monkeypatch.setattr(props, "sandbox_works", lambda: False)
    win.ui.mode_box.setCurrentIndex(2)
    win.offers.prop_script = "Tools/Props/x.py"
    win.offers._offer_prop()
    win.offers._run_prop("Tools/Props/x.py", win.cfg.data["blender"], False)
    assert win.ui.ask.isHidden() and not win.offers.runner.running and "bwrap" in win.ui.lbl_stats.text()


@pytest.mark.skipif(not (shutil.which("blender") and props.sandbox_works()), reason="needs Blender and bwrap")
def test_real_blender_cannot_leave_its_stage(tmp_path, monkeypatch):
    home, root = tmp_path / "home", tmp_path / "project"
    (root / "Assets/Props").mkdir(parents=True)
    (root / "Assets/Props/door.prefab").write_text("original")
    (root / "Tools/Props").mkdir(parents=True)
    home.mkdir()
    (home / "secret").write_text("secret")
    monkeypatch.setenv("HOME", str(home))
    script = root / "Tools/Props/x.py"
    script.write_text(
        "import bpy\nbpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))\n"
        "for path, mode in ((%r, 'w'), (%r, 'r')):\n"
        "    try:\n        open(path, mode).close()\n        print('REACHED', mode)\n"
        "    except OSError:\n        print('KEPT OUT', mode)\n"
        % (str(root / "Assets/Props/door.prefab"), str(home / "secret")))
    staged = props.stage(root, "Tools/Props/x.py")
    r = subprocess.run(props.command(shutil.which("blender"), script, staged / "x.fbx", staged / "x.png", True),
                       shell=True, capture_output=True, text=True, timeout=250)
    assert r.returncode == 0 and "REACHED" not in r.stdout and r.stdout.count("KEPT OUT") == 2, r.stdout + r.stderr
    props.publish(staged, root / "Assets/Props/x.fbx", root / ".grafit/previews/x.png")
    assert (root / "Assets/Props/x.fbx").stat().st_size > 1000
    assert (root / "Assets/Props/door.prefab").read_text() == "original"


@pytest.mark.skipif(not shutil.which("blender"), reason="Blender not installed")
def test_real_blender_exports_fbx(tmp_path):
    script = tmp_path / "Tools/Props/crate.py"
    script.parent.mkdir(parents=True)
    script.write_text("import bpy\nbpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))\n")
    fbx, png = props.outputs(tmp_path, "Tools/Props/crate.py")
    fbx.parent.mkdir(parents=True), png.parent.mkdir(parents=True)
    r = subprocess.run(props.command(shutil.which("blender"), script, fbx, png, props.sandbox_works()),
                       shell=True, capture_output=True, text=True, timeout=250)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "triangles=12" in props.report(r.stdout) and fbx.stat().st_size > 1000 and png.stat().st_size > 1000


@pytest.mark.skipif(not (shutil.which("blender") and props.sandbox_works()), reason="needs Blender and bwrap")
def test_real_blender_finds_faces_in_one_plane(tmp_path):
    script = tmp_path / "Tools/Props/x.py"
    script.parent.mkdir(parents=True)
    template = (
        "import bpy\n"
        "def box(name, size, at):\n"
        "    bpy.ops.mesh.primitive_cube_add(size=1, location=at)\n"
        "    o = bpy.context.object\n    o.name, o.scale = name, size\n"
        "box('body', (0.6, 0.6, 0.7), (0, 0, 0.35))\n"
        "box('frame', (0.5, 0.02, 0.1), (0, %s, 0.6))\n"
        "box('foot', (0.1, 0.1, 0.05), (0, 0, 0.725))\n")           # touches the body back to back
    for front, flickers in (("-0.29", True), ("-0.292", False)):
        script.write_text(template % front)
        staged = props.stage(tmp_path, "Tools/Props/x.py")
        r = subprocess.run(props.command(shutil.which("blender"), script, staged / "x.fbx", staged / "x.png", True),
                           shell=True, capture_output=True, text=True, timeout=250)
        found = props.defects(r.stdout)
        assert r.returncode == 0 and ("'body' and 'frame'" in found) == flickers, r.stdout + r.stderr
        assert "foot" not in found
