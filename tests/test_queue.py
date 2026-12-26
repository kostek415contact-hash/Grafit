"""The task queue: kept on disk, run one new chat per task, changes applied, everything else refused."""
from grafit.llm import server as srv
from grafit.system import taskqueue

from .test_agent import app, env, wait  # noqa: F401


def test_the_list_survives_and_can_be_reordered():
    taskqueue.add("pierwsze", "")
    rows = taskqueue.add("drugie", "/x")
    taskqueue.move(rows[1]["id"], -1)
    assert [r["text"] for r in taskqueue.load()] == ["drugie", "pierwsze"]
    taskqueue.remove(rows[1]["id"])
    assert [r["text"] for r in taskqueue.load()] == ["pierwsze"]
    taskqueue.path().write_text("nie json")
    assert taskqueue.load() == []


def test_tasks_run_one_after_another_without_anyone(env):
    win, proj, H = env
    H.script = [{"tool_calls": [{"name": "create_file", "arguments": {"path": "noc.txt", "content": "zrobione"}}]},
                {"text": ["Gotowe, plik powstał."]},
                {"tool_calls": [{"name": "edit_file", "arguments": {"path": "Assets/Scenes/Main.unity",
                                                                     "old_text": "a", "new_text": "b"}}]},
                {"text": ["Nie mogę zmienić tej sceny."]}]
    taskqueue.add("zrób plik noc.txt", str(proj.root))
    taskqueue.add("zmień scenę", str(proj.root))
    taskqueue.add("zadanie bez folderu", "/nie/ma/takiego")
    mode = win.ui.mode_box.currentIndex()
    assert win.taskrunner.blocker() == ""
    win.taskrunner.start()
    assert wait(lambda: not win.taskrunner.running, 30), win.taskrunner.current
    rows = taskqueue.load()
    assert [r["state"] for r in rows] == ["done", "done", "failed"], rows
    assert (proj.root / "noc.txt").read_text() == "zrobione"
    assert win.ui.mode_box.currentIndex() == mode                     # your switches are back
    note = win.chats.session.messages[-1]["content"]
    assert "noc.txt" in note and "nie ma folderu projektu" in note
    assert len(win.store.list_meta()) >= 3                            # one chat per task and the report


def test_stop_leaves_the_rest_waiting(env):
    win, proj, H = env
    H.script = [{"text": ["długo"] * 5}]
    taskqueue.add("jeden", str(proj.root))
    taskqueue.add("dwa", str(proj.root))
    win.taskrunner.start()
    win.answers.stop_generation()
    assert wait(lambda: not win.taskrunner.running, 20)
    assert [r["state"] for r in taskqueue.load()] == ["failed", "waiting"]
    win.server.state = srv.READY
