import zipfile

from .test_agent import app, env, wait  # noqa: F401

from grafit.modes import catalog, results


def made(project, board):
    for rel in ("Tools/PCB/%s.json" % board, "pcb/%s/%s.kicad_pcb" % (board, board),
                ".grafit/previews/%s-plytka.svg" % board):
        f = project / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x")


def test_each_tests_files_survive_the_next_one(tmp_path):
    folder = tmp_path / "Grafit-test-auto"
    project, run = folder / "projekt", results.new_run(folder)
    project.mkdir(parents=True)
    assert not results.keep(project, run, "T04") and results.latest(folder) is None
    for ident, board in (("T35", "lights"), ("T54", "micro")):
        made(project, board)
        assert results.keep(project, run, ident)
        for f in sorted(project.rglob("*"), reverse=True):
            f.unlink() if f.is_file() else f.rmdir()
    assert results.latest(folder) == run
    found = catalog.items(run)
    assert [(i.group, i.name) for i in found] == [("T35", "lights"), ("T54", "micro")]
    assert all(i.board and i.source for i in found)
    names = zipfile.ZipFile(results.pack(run)).namelist()
    assert "T54/Tools/PCB/micro.json" in names and "T35/pcb/lights/lights.kicad_pcb" in names


def test_preview_shows_the_results_without_opening_them_as_a_project(env, tmp_path, monkeypatch):
    from grafit.system import autotest
    from grafit.ui.pages.preview_page import PreviewPage
    win, proj, H = env
    folder = tmp_path / "Grafit-test-auto"
    monkeypatch.setattr(autotest, "folder", lambda: folder)
    project = folder / "projekt"
    made(project, "micro")
    assert results.keep(project, results.new_run(folder), "T54")
    win.pages.open_preview()
    page = win.pages.page_widget
    assert isinstance(page, PreviewPage) and not page.btn_tests.isHidden()
    before = win.projects.project
    page.btn_tests.click()                                  # as a person does it
    assert page.list.count() >= 1 and "T54 · micro" in page.list.item(0).text()
    assert page.wish.isHidden() and win.projects.project is before
    page.btn_wire.click()
    assert page.mesh.wire is True
    page.btn_tests.click()
    assert page.project is before and not page.wish.isHidden()


def test_a_new_run_starts_without_the_last_ones_chats_and_files(env, tmp_path):
    from grafit.chat.sessions import Session
    win, proj, H = env
    folder = tmp_path / "Grafit-test-auto"
    project = folder / "projekt"
    made(project, "micro")
    run = results.new_run(folder)
    results.keep(project, run, "T54")
    results.pack(run)
    (results.home(folder) / "moje").mkdir()                  # not made by a run: stays
    ids = {}
    for name, where in (("old test", str(project.resolve())), ("mine", str(tmp_path / "gra"))):
        chat = Session.new(where)
        chat.data["title"] = name
        chat.data["messages"] = [{"role": "user", "content": name}]
        win.store.save(chat)
        ids[name] = chat.id
    win.autotest.root = folder
    win.autotest._forget_last_run(project)
    left = {m["id"] for m in win.store.list_meta()}
    assert ids["old test"] not in left and ids["mine"] in left
    assert not run.exists() and not run.with_suffix(".zip").exists()
    assert (results.home(folder) / "moje").is_dir()
