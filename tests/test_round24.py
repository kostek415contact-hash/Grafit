"""Screenshot, review before commit, project memory, the queue at an hour, comparing two models,
drawn wires, Freerouting's files and the board in 3D."""
import json
import re
import shutil
import subprocess
import sys

import pytest

from grafit.llm import server as srv
from grafit.modes import catalog
from grafit.modes.pcb import boardmesh, check, design, freeroute, wires
from grafit.system import compare, screenshot, taskqueue
from grafit.ui.pages.compare_page import ComparePage
from grafit.ui.pages.git_page import GitPage

from .test_agent import app, ask, env, roles, wait  # noqa: F401


# ---------- screenshot
def test_screenshot_uses_the_desktop_tool(monkeypatch):
    monkeypatch.setattr(screenshot.shutil, "which", lambda name: name == "spectacle" and "/usr/bin/spectacle")
    assert screenshot.command(screenshot.REGION, "a.png") == ["spectacle", "-b", "-n", "-r", "-o", "a.png"]
    assert screenshot.command(screenshot.SCREEN, "a.png")[3] == "-f"
    monkeypatch.setattr(screenshot.shutil, "which", lambda name: None)
    assert screenshot.command(screenshot.SCREEN, "a.png") == []


def test_screenshot_goes_into_the_message(env, monkeypatch):
    win, proj, H = env
    code = "import sys; open(sys.argv[1], 'wb').write(b'\\x89PNG\\r\\n')"
    monkeypatch.setattr(screenshot, "command", lambda mode, target: [sys.executable, "-c", code, target])
    added = []
    monkeypatch.setattr(win.composer, "_add_picture", added.append)
    win.composer.screenshot(screenshot.REGION)
    assert wait(lambda: added), win.ui.lbl_stats.text()
    assert added[0].endswith(".png") and win.composer.shooting is None


# ---------- review before commit
@pytest.mark.skipif(not shutil.which("git"), reason="no git")
def test_review_sends_the_diff_and_may_not_change_anything(env):
    win, proj, H = env
    git = lambda *a: subprocess.run(["git", "-C", str(proj.root), "-c", "user.email=a@b", "-c", "user.name=a", *a],
                                    check=True, capture_output=True)
    git("init")
    git("add", "-A")
    git("commit", "-m", "start")
    f = proj.root / "Assets/Scripts/Player.cs"
    f.write_text(f.read_text().replace("void Move() { }", "void Move() { x /= 0; }"))
    H.script = [{"tool_calls": [{"name": "edit_file", "arguments": {"path": "Assets/Scripts/Player.cs",
                                                                     "old_str": "x /= 0;", "new_str": ""}}]},
                {"text": ["Player.cs: dzielenie przez zero."]}]
    page = GitPage(win)
    assert page.checked()
    page.review()
    assert wait(lambda: not win.switches.busy and roles(win)[-1] == "assistant"
                and win.chats.session.messages[-1].get("content"))
    assert "+  void Move() { x /= 0; }" in win.chats.session.messages[0]["content"]
    assert "x /= 0;" in f.read_text() and win.agent.awaiting is None


# ---------- project memory
def test_a_finding_is_written_only_after_you_agree_also_in_auto_mode(env):
    win, proj, H = env
    H.script = [{"tool_calls": [{"name": "remember", "arguments": {"fact": "Testy uruchamia make test"}}]},
                {"text": ["Zapisane."]}]
    win.ui.mode_box.setCurrentIndex(1)                  # automatic: file changes go in by themselves
    ask(win, "zapamiętaj jak się testuje")
    assert wait(lambda: win.agent.awaiting is not None)
    memory = proj.root / "CLAUDE.md"
    assert memory.is_file() and "make test" not in memory.read_text()          # the project already has the file
    win.changes.approve_edit()
    assert wait(lambda: not win.switches.busy)
    assert "## Ustalenia\n- Testy uruchamia make test" in memory.read_text()


# ---------- the queue at an hour
def test_queue_waits_for_the_hour_and_can_be_called_off(env):
    win, proj, H = env
    H.script = [{"text": ["Gotowe."]}]
    taskqueue.add("jeden", str(proj.root))
    win.taskrunner.schedule(3, 15)
    assert win.taskrunner.planned == "03:15" and win.taskrunner.alarm.isActive()
    assert 0 < win.taskrunner.alarm.remainingTime() <= 24 * 3600 * 1000
    win.taskrunner.cancel()
    assert not win.taskrunner.planned and not win.taskrunner.alarm.isActive()
    win.taskrunner.schedule(3, 15)
    win.taskrunner.alarm.stop()
    win.taskrunner._rang()
    assert wait(lambda: not win.taskrunner.running, 30)
    assert taskqueue.load()[0]["state"] == "done"


# ---------- two models, one task
def test_copies_leave_the_heavy_folders_out(env):
    win, proj, H = env
    first, second = compare.copies(proj.root)
    assert first != second and (first / "Assets/Scripts/Player.cs").is_file()
    assert not (first / "Library").exists()


def test_two_models_work_on_their_own_copies(env, tmp_path, monkeypatch):
    win, proj, H = env

    def load(path, reload=False):                      # the fake server answers for both
        win.serving.launched = {"model_path": path}
        win.server.state = srv.READY
    monkeypatch.setattr(win.models, "load_model", load)
    monkeypatch.setattr(win.server, "stop", lambda: None)
    edit = lambda text: {"tool_calls": [{"name": "create_file", "arguments": {"path": "wynik.txt", "content": text}}]}
    H.script = [edit("pierwszy"), {"text": ["Zrobił pierwszy."]}, edit("drugi"), {"text": ["Zrobił drugi."]}]
    page = ComparePage(win)
    assert page.first.count() == 0
    assert win.comparer.start("/m/a.gguf", "/m/a.gguf", "x")          # the same model twice
    assert win.comparer.start("/m/a.gguf", "/m/b.gguf", "zrób plik wynik.txt") == ""
    assert wait(lambda: win.comparer.rows and len(win.comparer.rows) == 2 and not win.driver.running, 40)
    rows = win.comparer.rows
    assert [r["files"] for r in rows] == [["wynik.txt"], ["wynik.txt"]], rows
    assert [(win.comparer.folders[i] / "wynik.txt").read_text() for i in (0, 1)] == ["pierwszy", "drugi"]
    assert not (proj.root / "wynik.txt").exists() and win.projects.project.root == proj.root
    note = win.chats.session.messages[-1]["content"]
    assert "### a" in note and "### b" in note and "Zrobił drugi." in note


# ---------- wires
def test_wires_join_a_net_and_never_touch_another_pin():
    sheet = wires.Sheet()
    sheet.pins = {(0, 0): "A", (10, 0): "A", (5, 0): "B"}
    joined, paths = sheet.connect("A", [((0, 0), (1, 0)), ((10, 0), (-1, 0))])
    assert sorted(joined) == [(0, 0), (10, 0)]
    assert all((5, 0) not in p for p in paths)
    cells = paths[0]
    assert all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in zip(cells, cells[1:]))


def test_wires_are_cut_where_another_branches_off():
    path = [(0, 0), (1, 0), (2, 0), (3, 0)]
    assert wires.segments(path) == [((0, 0), (3, 0))]
    assert wires.segments(path, {(2, 0)}) == [((0, 0), (2, 0)), ((2, 0), (3, 0))]


R = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"


@pytest.mark.skipif(not (check.find_cli() and design.footprint_dirs()), reason="no KiCad")
def test_kicad_reads_the_drawn_wires_as_the_same_connections(tmp_path):
    parts = [{"ref": "R%d" % i, "value": "1k", "footprint": R} for i in range(1, 7)]
    nets = {"A": ["R1.2", "R2.1", "R3.1"], "B": ["R3.2", "R4.1"], "C": ["R4.2", "R5.1", "R6.1", "R1.1"],
            "D": ["R5.2", "R6.2", "R2.2"]}
    source = tmp_path / "t.json"
    source.write_text(json.dumps({"components": parts, "nets": nets}))
    errors, _, _ = design.build(source, tmp_path / "t")
    assert not errors
    sheet = tmp_path / "t" / "t.kicad_sch"
    out = tmp_path / "t.net"
    subprocess.run([*check.find_cli(), "sch", "export", "netlist", "-o", str(out), str(sheet)], check=True,
                   capture_output=True)
    got = {}
    for block in re.split(r"\(net \(code", out.read_text())[1:]:
        name = re.search(r'\(name "/?([^"]*)"', block).group(1)
        if not name.startswith("unconnected"):
            got[name] = sorted("%s.%s" % m for m in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"', block))
    assert got == {k: sorted(v) for k, v in nets.items()}
    assert "(wire" in sheet.read_text()


# ---------- Freerouting
def test_power_nets_get_their_own_width():
    dsn = ('(pcb x (network (net +5V (pins a)) (net SIG (pins b))\n'
           '    (class kicad_default "" +5V SIG (circuit (use_via Via_0)) (rule (width 200) (clearance 200)))))')
    out = freeroute.widen_classes(dsn, {"+5V": 0.5})
    assert '(class grafit500 "+5V"' in out and "(width 500)" in out
    default = out[out.index("(class kicad_default"):]
    assert "+5V" not in default and "SIG" in default


def test_session_file_is_read_in_millimetres():
    ses = ('(session b (routes (resolution um 10) (network_out (net SIG (wire (path F.Cu 2000 0 0 10000 -20000))'
           ' (via Via_0 10000 -20000)))))')
    tracks, vias = freeroute.read_session(ses)
    assert tracks == [("SIG", "F.Cu", 0.2, [(0.0, -0.0), (1.0, 2.0)])] and vias == [("SIG", 1.0, 2.0)]


# ---------- the board as a solid
def test_box_has_six_faces():
    obj = boardmesh.Obj()
    obj.box("chip", 0, 0, 10, 5, 0, 2)
    assert sum(line.startswith("f ") for line in obj.lines) == 6


@pytest.mark.skipif(not (design.pcbnew_python() and design.footprint_dirs()), reason="no KiCad")
def test_preview_shows_the_board_in_3d(env, tmp_path):
    win, proj, H = env
    folder = proj.root / "pcb"
    folder.mkdir()
    source = folder / "t.json"
    source.write_text(json.dumps({"components": [{"ref": "R1", "value": "1k", "footprint": R},
                                                 {"ref": "R2", "value": "1k", "footprint": R}],
                                  "nets": {"A": ["R1.2", "R2.1"], "B": ["R1.1", "R2.2"]}}))
    previews = proj.root / ".grafit" / "previews"
    previews.mkdir(parents=True)
    errors, _, _ = design.build(source, folder / "t")
    assert not errors
    found = design.board(source, folder / "t" / "t.kicad_pcb")
    assert "error" not in found, found
    assert design.model(folder / "t" / "t.kicad_pcb", previews / "t-3d.obj") == ""
    items = [i for i in catalog.items(proj.root) if i.kind == catalog.MODEL]
    assert [i.name for i in items] == ["t-3d"] and items[0].mesh
