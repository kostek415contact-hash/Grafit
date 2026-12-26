"""Tests of the application itself: no model needed. They work on temporary copies where your data is involved."""
import tempfile
from pathlib import Path

from PyQt6.QtGui import QShortcut

from . import APP, case
from .. import news, theme
from ..meshview import MeshView
from ..textfmt import md_to_html
from ... import __version__
from ...chat.sessions import Session, SessionStore, markdown
from ...core.config import Config
from ...core.i18n import tr
from ...extensions import mcp, model_search, plugins
from ...system import backup, diagnostics, health, report, testproject
from ...system.autotest import Skip
from ...workspace import gitrepo, playlog, restore, tasks, unitycheck

SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><rect width="40" height="20" fill="#c33"/></svg>'
CUBE = "v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nf 1 2 3 4\n"
MCP_SERVER = '''import json, sys
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m:
        continue
    r = ({"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "t", "version": "1"}}
         if m["method"] == "initialize" else {"tools": [{"name": "probe", "description": "x",
         "inputSchema": {"type": "object"}}]} if m["method"] == "tools/list" else
         {"content": [{"type": "text", "text": "pong"}]})
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}), flush=True)
'''


def wrong(*checks) -> str:
    """checks: (ok, what is wrong) pairs."""
    return "; ".join(message for ok, message in checks if not ok)


@case("T01", APP)
def health_check(t):
    rows = health.check(dict(t.win.cfg.data))
    return "" if rows else tr("lista programów jest pusta")


@case("T02", APP)
def test_project(t):
    with tempfile.TemporaryDirectory() as tmp:
        made = testproject.create(Path(tmp) / "p")
        return wrong(*((bool((made / rel).is_file()), rel) for rel in testproject.FILES))


@case("T07", APP)
def chats_kept(t):
    with tempfile.TemporaryDirectory() as tmp:
        store = SessionStore(Path(tmp))
        chat = Session.new("")
        chat.add_user("zdanie o jeżozwierzu")
        chat.rename("Nazwa testowa")
        store.save(chat)
        again = store.load(chat.id)
        return wrong((again.title == "Nazwa testowa", tr("nazwa czatu nie została")),
                     (chat.id in store.search("jeżozwierz"), tr("szukanie nie znalazło czatu")),
                     ("jeżozwierz" in markdown(again), tr("zapis czatu jest niepełny")))


@case("T08", APP)
def code_colours(t):
    html = md_to_html("```csharp\npublic class A { int x = 1; }\n```")
    return wrong(("color" in html, tr("kod bez kolorów")), ("class" in html, tr("kod zniknął")))


@case("T18", APP)
def restore_points(t):
    project = t.win.projects.project
    target = t.project / "Assets/Scripts/Player.cs"
    before = target.read_bytes()
    point = restore.new_id()
    target.write_bytes(b"changed")
    restore.record(project, point, "test", "Assets/Scripts/Player.cs", before, b"changed")
    done, problems = restore.restore(project, point)
    return wrong((done == 1 and not problems, "; ".join(problems) or tr("nic nie przywrócono")),
                 (target.read_bytes() == before, tr("plik różni się od oryginału")))


@case("T22", APP)
def attaching_files(t):
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "notatka.txt"
        source.write_text("x", encoding="utf-8")
        t.win.ui.input.clear()
        t.win.composer.attach_files([str(source)])
        text = t.win.ui.input.toPlainText()
        t.win.ui.input.clear()
    return "" if "notatka.txt" in text and "@" in text else tr("plik nie trafił do pola czatu")


@case("T24", APP)
def roadmap_and_summary(t):
    box = t.win.projects.toolbox
    text = t.read("ROADMAP.md")
    first = tasks.parse(text)[0]
    box.apply_edit(box.roadmap_edit(lambda s: tasks.set_done(s, first[0], True)))
    box.summary.write_file()
    return wrong(("- [x]" in t.read("ROADMAP.md"), tr("zadanie nie zostało zaznaczone")),
                 ("Inventory" in t.read("API_SUMMARY.md"), tr("API_SUMMARY.md bez klas")))


@case("T25", APP)
def git(t):
    root = t.project
    if not gitrepo.is_repo(root):
        raise Skip(tr("nie ma programu git"))
    name = ["-c", "user.name=Grafit", "-c", "user.email=grafit@localhost"]
    for key, value in (("user.name", "Grafit"), ("user.email", "grafit@localhost"), ("commit.gpgsign", "false")):
        gitrepo.run(root, *name, "config", key, value)
    start = gitrepo.branch(root)
    (root / "nowy.txt").write_text("a\n")
    listed = "nowy.txt" in str(gitrepo.changes(root))
    gitrepo.commit(root, ["nowy.txt"], "test")
    (root / "nowy.txt").write_text("b\n")
    gitrepo.discard(root, "nowy.txt")
    undone = (root / "nowy.txt").read_text() == "a\n"
    gitrepo.switch(root, "proba", create=True)
    (root / "galaz.txt").write_text("g\n")
    gitrepo.commit(root, ["galaz.txt"], "na galezi")
    gitrepo.switch(root, start)
    gitrepo.merge(root, "proba")
    gitrepo.delete_branch(root, "proba")
    return wrong((listed, tr("zmiana nie jest na liście")), (undone, tr("cofnięcie nie zadziałało")),
                 ((root / "galaz.txt").is_file(), tr("scalenie nie zadziałało")),
                 ("proba" not in gitrepo.branches(root), tr("gałąź nie została usunięta")))


@case("T26", APP)
def terminal(t):
    shell = t.win.pages.shell
    if shell.running:
        raise Skip(tr("w terminalu coś już działa"))
    kept = shell.log, shell.last, list(shell.history)
    shell.run("echo grafit-$((6*7))", str(t.project))
    yield lambda: not shell.running
    said = "grafit-42" in shell.last
    shell.run("sleep 60", str(t.project))
    shell.stop()
    yield lambda: not shell.running
    shell.log, shell.last, shell.history = kept
    return "" if said else tr("brak wyniku polecenia")


@case("T28", APP)
def commands_and_skills(t):
    key = str(t.project)
    return wrong(("powitaj" in plugins.commands(key), tr("brak komendy z projektu")),
                 ("komentarze" in plugins.skills(key), tr("brak umiejętności z projektu")))


@case("T29", APP)
def mcp_server(t):
    script = t.project / "mcp_test.py"
    script.write_text(MCP_SERVER, encoding="utf-8")
    server = mcp.Server("grafit-autotest", "t", {"command": "python3", "args": [str(script)]}, {}, str(t.project))
    try:
        server.start(timeout=20)
        names = [x.get("name") for x in server.tools]
        said = server.call("probe", {}, timeout=20)
    except mcp.ExtError as e:
        if "bwrap" in str(e):
            raise Skip(str(e))
        raise
    finally:
        server.close()
        script.unlink(missing_ok=True)
    return wrong(("probe" in names, tr("serwer nie podał narzędzi")), ("pong" in said, tr("narzędzie nie odpowiedziało")))


@case("T37", APP)
def profiles(t):
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Config(Path(tmp) / "c.json")
        cfg.select_model("/tmp/a.gguf")
        first = cfg.active_profile()
        second = cfg.new_profile("/tmp/a.gguf")
        second["ctx"] = 1234
        cfg.store_model_profiles("/tmp/a.gguf", [first, second], 1)
        cfg.save()
        again = Config(Path(tmp) / "c.json")
        kept = [again.profiles[i].get("ctx") for i in again.profiles_of("/tmp/a.gguf")]
    return "" if 1234 in kept and len(kept) == 2 else tr("profile modelu nie zostały zapisane")


@case("T38", APP)
def model_hub(t):
    if not t.internet:
        raise Skip(tr("testy z internetem wyłączone"))
    return "" if model_search.search_models("qwen", limit=5) else tr("centrum modeli nic nie znalazło")


@case("T42", APP)
def favourites(t):
    before = list(t.win.cfg.data.get("favorites", []))
    panel = t.win.ui.model_panel
    panel.toggle_favorite("grafit-autotest")
    added = "grafit-autotest" in t.win.cfg.data.get("favorites", [])
    panel.toggle_favorite("grafit-autotest")
    return wrong((added, tr("nie dodano do ulubionych")),
                 (t.win.cfg.data.get("favorites", []) == before, tr("lista ulubionych się zmieniła")))


@case("T43", APP)
def other_programs(t):
    found = diagnostics.watched_running([{"name": "blender"}], ["blender", "unity"])
    return wrong((bool(found), tr("nie rozpoznaje programu używającego karty")))


@case("T44", APP)
def themes(t):
    saved = t.win.cfg.data.get("theme") or dict(theme.DEFAULTS)
    broken = []
    try:
        for name in theme.PRESETS:
            t.win.view.apply_theme(dict(theme.DEFAULTS, name=name))
            if not theme.stylesheet() or not theme.chat_css():
                broken.append(name)
    finally:
        t.win.view.apply_theme(saved)
    return ", ".join(broken)


@case("T46", APP)
def backup_copy(t):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        cfg, store = Config(root / "c.json"), SessionStore(root / "s")
        chat = Session.new("")
        chat.add_user("x")
        store.save(chat)
        cfg.data["theme"] = dict(theme.DEFAULTS, font=17)
        cfg.save()
        copy = backup.make(cfg, store, root / "kopie")
        cfg.data["theme"]["font"] = 12
        store.delete(chat.id)
        added = backup.restore(cfg, store, copy)
        return wrong((added == 1, tr("czat nie wrócił")),
                     (cfg.data["theme"]["font"] == 17, tr("ustawienia nie wróciły")))


@case("T47", APP)
def shortcuts_and_recovery(t):
    keys = {s.key().toString() for s in t.win.findChildren(QShortcut)}
    with tempfile.TemporaryDirectory() as tmp:
        store = SessionStore(Path(tmp))
        chat = Session.new("")
        chat.add_user("x")
        chat.start_assistant()
        chat.append_assistant("content", "urwane")
        store.save(chat)
        kept = store.load(chat.id).has_partial
    return wrong((kept, tr("urwany czat nie da się kontynuować")),
                 ({"Ctrl+N", "Ctrl+F", "Ctrl+."} <= keys, tr("brakuje skrótów klawiszowych")))


@case("T49", APP)
def news_list(t):
    found = news.parse(news.local())
    return "" if found and found[0][0] == __version__ else tr("Co nowego nie zaczyna się od wersji %s") % __version__


@case("T50", APP)
def unity_errors(t):
    log = t.project / "Editor.log"
    log.write_text("Assets/Scripts/Player.cs(3,5): error CS1002: ; expected\n*** Tundra build failed\n")
    state, errors = unitycheck.since(log, 0, t.project)
    log.unlink()
    return "" if state == "failed" and len(errors) == 1 else tr("błąd kompilacji nie został odczytany")


@case("T51", APP)
def play_errors(t):
    log = t.project / "Editor.log"
    log.write_text("NullReferenceException: x\n  at Player.Update () (at Assets/Scripts/Player.cs:12)\n\n")
    found, _size = playlog.errors(log)
    log.unlink()
    return "" if len(found) == 1 else tr("błąd z gry nie został odczytany")


@case("T53", APP)
def bug_report(t):
    settings = dict(t.win.cfg.data, remote={"key": "sk-TAJNYKLUCZ1234567890", "url": ""})
    text = report.build(settings, ["linia logu"], "1 / 1", [])
    return wrong(("linia logu" in text, tr("raport bez logów")),
                 ("TAJNYKLUCZ" not in text, tr("raport zawiera klucz!")))


@case("T58", APP)
def previews(t):
    folder = t.project / ".grafit" / "previews"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "test-plytka.svg").write_text(SVG, encoding="utf-8")
    (folder / "kostka.obj").write_text(CUBE, encoding="utf-8")
    (t.project / "props").mkdir(exist_ok=True)
    (t.project / "props" / "kostka.fbx").write_bytes(b"x")
    t.win.pages.open_preview()
    page = t.win.pages.page_widget
    seen = {}
    for row in range(page.list.count()):
        page.list.setCurrentRow(row)
        item = page.current()
        seen[item.kind] = not (page.mesh if item.mesh else page.flat).is_empty()
    t.win.pages.close_page()
    return wrong((seen.get("board"), tr("płytka się nie pokazuje")), (seen.get("model"), tr("model 3D się nie pokazuje")))


@case("T59", APP)
def rotating(t):
    view = MeshView()
    view.resize(400, 300)
    (t.project / "bryla.obj").write_text(CUBE, encoding="utf-8")
    view.show_file(t.project / "bryla.obj")
    before = [p.boundingRect() for _d, p, _c in view.projected()]
    view.yaw += 40
    view.zoom_by(2)
    after = [p.boundingRect() for _d, p, _c in view.projected()]
    return "" if before and after != before else tr("model 3D się nie obraca")
