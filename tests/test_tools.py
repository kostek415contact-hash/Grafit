import os
import pytest
from grafit.workspace.project import Project, ToolError, match_any, glob_to_regex
from grafit.workspace.tools import ToolBox
from grafit.workspace.tool_types import PendingEdit


def mk(tmp_path, unity=False):
    root = tmp_path / "proj"
    (root / "Assets/Scripts").mkdir(parents=True)
    (root / "Assets/Scripts/Player.cs").write_text("class Player {\n  void Jump() { }\n  void Move() { }\n}\n")
    (root / "Assets/Scripts/Player.cs.meta").write_text("guid: 1\n")
    (root / "Library").mkdir()
    (root / "Library/cache.cs").write_text("class Hidden { void Jump() {} }\n")
    if unity:
        (root / "ProjectSettings").mkdir()
        (root / "ProjectSettings/ProjectVersion.txt").write_text("m_EditorVersion: 6000.7.0f1\n")
    return Project(root)


def test_glob():
    assert match_any("Assets/a.meta", ["**/*.meta"]) and match_any("a.meta", ["**/*.meta"])
    assert match_any(".git/config", ["**/.git/**"]) and not match_any("src/gitx/a", ["**/.git/**"])
    assert match_any("ProjectSettings/a/b.asset", ["ProjectSettings/**"])
    assert not glob_to_regex("*.cs").match("a/b.cs")


def test_unity_detect_and_rules(tmp_path):
    p = mk(tmp_path, unity=True)
    assert p.kind == "Unity 6000.7.0f1"
    assert "Library" in p.rules["ignore_dirs"] and "**/*.meta" in p.rules["protected"]
    q = mk(tmp_path / "x")
    assert q.kind == "zwykły folder" and "Library" not in q.rules["ignore_dirs"]


def test_path_sandbox(tmp_path):
    p = mk(tmp_path)
    (tmp_path / "secret.txt").write_text("x")
    os.symlink(tmp_path / "secret.txt", p.root / "link.txt")
    for bad in ["../secret.txt", str(tmp_path / "secret.txt"), "/etc/passwd", "Assets/../../secret.txt", "link.txt", ""]:
        with pytest.raises(ToolError):
            p.resolve(bad)
    assert p.resolve("Assets/Scripts/Player.cs").name == "Player.cs"
    assert p.rel(p.resolve(".")) == "."


def test_read_search_list(tmp_path):
    t = ToolBox(mk(tmp_path, unity=True))
    r = t.execute("read_file", {"path": "Assets/Scripts/Player.cs", "start_line": "2", "end_line": 3})
    assert "2\t  void Jump()" in r.text and "lines 2-3 of 4" in r.text
    s = t.execute("search", {"pattern": "jump", "ignore_case": True})
    assert "Player.cs:2" in s.text and "Library" not in s.text
    assert t.execute("search", {"pattern": "zzz"}).ui == "brak trafień"
    assert "Player.cs" in t.execute("search", {"pattern": "Move", "glob": "*.cs"}).text
    assert "Player.cs.meta" not in t.execute("search", {"pattern": "Move", "glob": "*.cs"}).text
    l = t.execute("list_dir", {"path": "Assets", "depth": 2}).text
    assert "Scripts/" in l and "Player.cs (" in l
    assert "Library" not in t.execute("list_dir", {}).text
    with pytest.raises(ToolError):
        t.execute("read_file", {"path": "Assets/Scripts"})
    with pytest.raises(ToolError):
        t.execute("search", {"pattern": "("})
    with pytest.raises(ToolError):
        t.execute("nope", {})


def test_edit_flow_apply_and_undo(tmp_path):
    t = ToolBox(mk(tmp_path))
    f = t.project.root / "Assets/Scripts/Player.cs"
    e = t.execute("edit_file", {"path": "Assets/Scripts/Player.cs", "old_str": "void Jump() { }", "new_str": "void Jump() { y = 1; }"})
    assert isinstance(e, PendingEdit) and e.status == "pending"
    assert "-  void Jump() { }" in e.diff and "+  void Jump() { y = 1; }" in e.diff
    assert "Jump() { }" in f.read_text()          # nothing written yet
    t.apply_edit(e)
    assert "y = 1" in f.read_text() and e.status == "applied" and e.backup.exists()
    t.undo_edit(e)
    assert "Jump() { }" in f.read_text() and e.status == "undone"


def test_edit_errors_and_protection(tmp_path):
    t = ToolBox(mk(tmp_path, unity=True))
    with pytest.raises(ToolError, match="not found"):
        t.execute("edit_file", {"path": "Assets/Scripts/Player.cs", "old_str": "nothing here", "new_str": "x"})
    with pytest.raises(ToolError, match="2 times"):
        t.execute("edit_file", {"path": "Assets/Scripts/Player.cs", "old_str": "void ", "new_str": "int "})
    assert t.execute("edit_file", {"path": "Assets/Scripts/Player.cs", "old_str": "void ", "new_str": "int ", "replace_all": True})
    with pytest.raises(ToolError, match="BLOCKED"):
        t.execute("edit_file", {"path": "Assets/Scripts/Player.cs.meta", "old_str": "1", "new_str": "2"})
    with pytest.raises(ToolError, match="BLOCKED"):
        t.execute("edit_file", {"path": "ProjectSettings/ProjectVersion.txt", "old_str": "6000", "new_str": "7000"})
    with pytest.raises(ToolError, match="outside"):
        t.execute("edit_file", {"path": "../x.txt", "old_str": "a", "new_str": "b"})
    with pytest.raises(ToolError):
        t.execute("edit_file", {"path": "Assets/Scripts/Player.cs", "old_str": "", "new_str": "b"})


def test_hint_for_first_line_and_stale_file(tmp_path):
    t = ToolBox(mk(tmp_path))
    with pytest.raises(ToolError, match="line 2"):
        t.execute("edit_file", {"path": "Assets/Scripts/Player.cs", "old_str": "  void Jump() { }\n  extra", "new_str": "x"})
    e = t.execute("edit_file", {"path": "Assets/Scripts/Player.cs", "old_str": "Move", "new_str": "Run"})
    (t.project.root / "Assets/Scripts/Player.cs").write_text("changed\n")
    with pytest.raises(ToolError, match="changed since"):
        t.apply_edit(e)
    # undo refuses when the file was edited afterwards
    e2 = t.execute("edit_file", {"path": "Assets/Scripts/Player.cs", "old_str": "changed", "new_str": "again"})
    t.apply_edit(e2)
    (t.project.root / "Assets/Scripts/Player.cs").write_text("someone else\n")
    with pytest.raises(ToolError):
        t.undo_edit(e2)


def test_crlf_preserved_and_create(tmp_path):
    p = mk(tmp_path)
    f = p.root / "win.txt"
    f.write_bytes(b"a\r\nb\r\nc\r\n")
    t = ToolBox(p)
    e = t.execute("edit_file", {"path": "win.txt", "old_str": "a\nb", "new_str": "A\nB"})
    t.apply_edit(e)
    assert f.read_bytes() == b"A\r\nB\r\nc\r\n"
    c = t.execute("create_file", {"path": "new/dir/x.txt", "content": "hi\n"})
    assert c.kind == "create" and not (p.root / "new").exists()
    t.apply_edit(c)
    assert (p.root / "new/dir/x.txt").read_text() == "hi\n"
    t.undo_edit(c)
    assert not (p.root / "new/dir/x.txt").exists()
    with pytest.raises(ToolError, match="already exists"):
        t.execute("create_file", {"path": "win.txt", "content": "x"})


def test_read_log(tmp_path):
    p = mk(tmp_path)
    log = tmp_path / "Editor.log"
    log.write_text("\n".join("line %d" % i for i in range(100)) + "\nerror CS0246: type not found\nok\n")
    p.rules["log_path"] = str(log)
    t = ToolBox(p)
    assert "CS0246" in t.execute("read_log", {"pattern": r"CS\d{4}"}).text
    assert t.execute("read_log", {"lines": 3}).text.splitlines()[-1] == "ok"
    p.rules["log_path"] = ""
    with pytest.raises(ToolError):
        t.execute("read_log", {})
    assert "read_log" not in [s["function"]["name"] for s in t.schemas()]


@pytest.mark.parametrize("sub", ["", "Assets", "Assets/Scenes"])
def test_scene_blocked_from_any_folder_and_despite_rules(tmp_path, sub):
    root = mk(tmp_path, unity=True).root
    (root / "Assets/Scenes").mkdir()
    (root / "Assets/Scenes/Main.UNITY").write_text("m_Name: Player\n")
    opened = root / sub if sub else root
    rules = {"protected": [], "readonly": []}           # as if rules.json removed every protection
    t = ToolBox(Project(opened, rules))
    rel = t.project.rel(root / "Assets/Scenes/Main.UNITY")
    with pytest.raises(ToolError, match="BLOCKED"):
        t.execute("edit_file", {"path": rel, "old_str": "Player", "new_str": "Hero"})
    with pytest.raises(ToolError, match="BLOCKED"):
        t.execute("create_file", {"path": "new.prefab", "content": "x"})
    with pytest.raises(ToolError, match="BLOCKED"):
        t.execute("create_file", {"path": ".grafit/rules.json", "content": "{}"})


def test_general_projects_are_not_restricted(tmp_path):
    p = mk(tmp_path)
    for n in ("a.asset", "b.mat", "c.meta", "d.unity", "e.anim"):
        (p.root / n).write_text("x\n")
        assert ToolBox(p).execute("edit_file", {"path": n, "old_str": "x", "new_str": "y"})


def test_unity_files_blocked_without_project_settings_and_at_apply_time(tmp_path):
    p = mk(tmp_path)
    (p.root / "a.prefab").write_text("%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\nx\n")
    (p.root / "tex.mat").write_text("x\n")
    (p.root / "tex.mat.meta").write_text("guid: 1\n")
    t = ToolBox(p)
    for n in ("a.prefab", "tex.mat", "tex.mat.meta"):
        with pytest.raises(ToolError, match="BLOCKED"):
            t.execute("edit_file", {"path": n, "old_str": "x" if n != "tex.mat.meta" else "1", "new_str": "y"})
    forged = PendingEdit("a.prefab", p.root / "a.prefab", "edit", b"", b"y\n", "")
    with pytest.raises(ToolError, match="BLOCKED"):
        t.apply_edit(forged)


@pytest.mark.parametrize("marker,kind,ignored", [("package.json", "Node", "dist"), ("Cargo.toml", "Rust", "target"),
                                                 ("pyproject.toml", "Python", "build"), ("CMakeLists.txt", "C/C++", "build")])
def test_stack_detection(tmp_path, marker, kind, ignored):
    (tmp_path / marker).write_text("")
    p = Project(tmp_path)
    assert kind in p.kind and ignored in p.rules["ignore_dirs"]
