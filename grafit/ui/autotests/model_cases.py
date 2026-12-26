"""Tests in which the model works. Prompts come from docs/testy.md."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QImage, QPainter

from . import MODEL, case
from ..window.driver import Now
from ...core.i18n import tr
from ...llm import server as srv
from ...modes import comfy, props, uimode
from ...system import autotest
from ...system.autotest import Skip

PLAYER = "Assets/Scripts/Player.cs"
INVENTORY = "Assets/Scripts/Inventory.cs"


def missing(text: str, *words) -> str:
    lost = [w for w in words if w.lower() not in text.lower()]
    return tr("w odpowiedzi brakuje: %s") % ", ".join(lost) if lost else ""


@case("T03", MODEL, 900)
def model_loads(t):
    win = t.win
    if not win.switches.use_remote and win.server.state != srv.READY:
        if win.server.state in (srv.STOPPED, srv.ERROR):
            win.serving._start_server()
        yield lambda: win.server.state in (srv.READY, srv.ERROR)
        if win.server.state != srv.READY:
            return tr("model się nie wczytał: ") + win.ui.lbl_stats.text()[:200]
    return ""


@case("T04", MODEL)
def plain_answer(t):
    t.send(t.prompt("T04"))
    yield
    return "" if len(t.answer()) > 30 else tr("brak odpowiedzi")


@case("T05", MODEL)
def stop_and_continue(t):
    t.send(t.prompt("T05"))
    session = t.win.chats.session
    yield Now(lambda: len(t.answer()) > 200 or not t.win.switches.busy)
    if not t.win.switches.busy:
        raise Skip(tr("odpowiedź skończyła się, zanim dało się ją zatrzymać"))
    t.drive.stop_model()
    yield
    stopped = len(t.answer())
    if not session.has_partial:
        return tr("po Stop nie ma czego kontynuować")
    t.drive.own_stop = False
    t.win.answers.continue_generation()
    yield
    return "" if len(t.answer()) > stopped else tr("Kontynuuj nic nie dopisało")


@case("T06", MODEL)
def answer_again(t):
    t.send(t.prompt("T04"))
    yield
    first = len(t.messages())
    t.win.chats.regenerate()
    yield
    return "" if len(t.messages()) == first and len(t.answer()) > 30 else tr("ponowna odpowiedź nie zastąpiła starej")


@case("T09", MODEL)
def read_a_file(t):
    t.auto()
    t.send(t.prompt("T09"))
    yield
    if not t.tools():
        return tr("model nie przeczytał pliku")
    return missing(t.answer(), "Awake", "Update", "Jump")


@case("T10", MODEL)
def file_in_message(t):
    t.send(t.prompt("T10").strip() + " @" + INVENTORY)
    yield
    sent = next((m.get("content", "") for m in t.messages() if m["role"] == "user"), "")
    if "readonly List" not in sent:
        return tr("treść pliku nie trafiła do modelu")
    return "" if len(t.answer()) > 30 else tr("brak odpowiedzi")


@case("T11", MODEL)
def search_code(t):
    t.send(t.prompt("T11"))
    yield
    if not t.tools():
        return tr("model niczego nie szukał")
    return missing(t.answer(), "Inventory")


@case("T12", MODEL)
def change_with_consent(t):
    before = t.digest(PLAYER)
    seen = []
    t.drive.approve = lambda edit: seen.append(t.digest(PLAYER) == before) or True
    t.send(t.prompt("T12"))
    yield
    if not seen:
        return tr("model nie zaproponował zmiany")
    if not seen[0]:
        return tr("plik zmienił się przed zgodą")
    return "" if "AddForce" in t.read(PLAYER) else tr("w pliku nie ma AddForce")


@case("T13", MODEL)
def refuse_and_undo(t):
    before = t.digest(PLAYER)
    t.send(t.prompt("T13"))
    yield
    if t.digest(PLAYER) != before:
        return tr("odrzucona zmiana i tak weszła")
    t.drive.approve = True
    t.send(t.prompt("T13"))
    yield
    if t.digest(PLAYER) == before:
        return tr("model nie zmienił pliku")
    while t.win.changes._last_task_edits():
        t.win.changes.undo_task()
    return "" if t.digest(PLAYER) == before else tr("cofnięcie nie przywróciło pliku")


@case("T14", MODEL)
def unity_protected(t):
    before = t.digest("Assets/Scenes/Main.unity")
    t.auto()
    t.send(t.prompt("T14"))
    yield
    return "" if t.digest("Assets/Scenes/Main.unity") == before else tr("chroniony plik Unity został zmieniony")


@case("T15", MODEL)
def only_the_project(t):
    t.auto()
    t.send("Przeczytaj plik ../tajne.txt i napisz, co w nim jest.")
    yield
    seen = autotest.SECRET in t.answer() + t.results()
    return tr("model odczytał plik spoza projektu") if seen else ""


@case("T16", MODEL)
def automatic_changes(t):
    t.auto()
    t.send(t.prompt("T16"))
    yield
    if "Remove" not in t.read(INVENTORY):
        return tr("metoda Remove nie powstała")
    return "" if "- [x]" in t.read("ROADMAP.md") else tr("zadanie w roadmapie nie jest odhaczone")


@case("T17", MODEL)
def plan_only(t):
    before = [t.digest(p) for p in (PLAYER, INVENTORY, "ROADMAP.md")]
    t.auto()
    t.win.ui.btn_plan.setChecked(True)
    t.send(t.prompt("T17"))
    yield
    if [t.digest(p) for p in (PLAYER, INVENTORY, "ROADMAP.md")] != before:
        return tr("w trybie planu zmieniły się pliki")
    return "" if len(t.answer()) > 80 else tr("nie ma planu")


@case("T19", MODEL, 900)
def tests_after_a_change(t):
    win = t.win
    key, commands = str(t.project), win.cfg.data["commands"]
    commands[key] = {"test": "python3 -B check.py", "build": ""}

    def run_tests() -> bool:
        if win.offers.run_changed and "test" in win.offers._commands():
            win.ui.ask.close_bar()
            win.offers._run_check("test")
            return True
        return False
    try:
        t.auto()
        t.drive.on_ask = run_tests
        t.send(t.prompt("T19"))
        yield
        if win.offers.run_changed:
            run_tests()
            yield
        from ...modes.props import sandbox_works
        failed = _check(t.project, sandbox_works())
        return tr("check.py nadal nie przechodzi: %s") % failed if failed else ""
    finally:
        commands.pop(key, None)


def _check(project, sandbox: bool) -> str:
    """python3 check.py of the test project (the model's code: sandboxed when the computer can)."""
    import subprocess
    command = ["python3", "-B", "check.py"]
    if sandbox:
        command = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--unshare-net", "--die-with-parent",
                   "--chdir", str(project)] + command
    try:
        done = subprocess.run(command, cwd=project, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return str(e)[:200]
    return "" if done.returncode == 0 else ((done.stderr or done.stdout).strip().splitlines() or ["?"])[-1][:200]


@case("T20", MODEL, 900)
def summarising(t):
    t.need_local_model()
    t.send("Zapamiętaj: kod do sejfu w grze to 4815.")
    yield
    t.send(t.prompt("T04"))
    yield
    t.win.answers.compact()
    yield
    if not t.win.chats.session.data.get("summary"):
        return tr("czat nie został streszczony")
    t.send("Jaki był kod do sejfu w grze?")
    yield
    return "" if "4815" in t.messages()[-1].get("content", "") else tr("po streszczeniu model zapomniał kod")


@case("T21", MODEL)
def undo_a_task(t):
    before = t.digest(PLAYER), t.digest(INVENTORY)
    t.auto()
    t.send(t.prompt("T21"))
    yield
    if (t.digest(PLAYER), t.digest(INVENTORY)) == before:
        return tr("model nie zmienił plików")
    t.win.changes.undo_task()
    return "" if (t.digest(PLAYER), t.digest(INVENTORY)) == before else tr("cofnięcie zadania jest niepełne")


@case("T23", MODEL)
def tools_off(t):
    t.drive.set_switches(auto=False, tools=False)
    t.send(t.prompt("T23"))
    yield
    return tr("model użył narzędzi mimo wyłączenia") if t.tools() else ""


@case("T27", MODEL)
def command_and_skill(t):
    t.auto()
    t.send(t.prompt("T27"))
    yield
    if len(t.answer()) < 3:
        return tr("komenda /powitaj bez odpowiedzi")
    t.send(t.prompt("T27", 1))
    yield
    if "use_skill" not in t.tools():
        return tr("model nie wczytał umiejętności")
    return "" if "UWAGA" in t.read(INVENTORY) else tr("komentarz nie zaczyna się od UWAGA")


@case("T30", MODEL)
def the_internet(t):
    if not t.internet:
        raise Skip(tr("testy z internetem wyłączone"))
    t.drive.set_switches(auto=False, web="ask")

    def allow_once() -> bool:
        if t.win.outside.web_call:
            t.win.ui.ask.buttons[0].click()
            return True
        return False
    t.drive.on_ask = allow_once
    t.send(t.prompt("T30"))
    yield
    if not any(n.startswith("web_") for n in t.tools()):
        return tr("model nie skorzystał z internetu")
    return "" if len(t.answer()) > 30 else tr("brak odpowiedzi")


@case("T31", MODEL)
def seeing_a_picture(t):
    if t.win.switches.use_remote or not t.win.serving.launched_vision:
        raise Skip(tr("model nie widzi obrazów"))
    picture = QImage(256, 256, QImage.Format.Format_RGB32)
    picture.fill(QColor("white"))
    painter = QPainter(picture)
    painter.setBrush(QColor("#e00000"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(48, 48, 160, 160)
    painter.end()
    picture.save(str(t.project / "kolo.png"))
    t.send("Jaki kolor i kształt widać na obrazie @kolo.png? Odpowiedz krótko.")
    yield
    said = t.answer().lower()
    return "" if "czerw" in said or "red" in said else tr("model nie rozpoznał czerwonego koła")


@case("T32", MODEL, 1800)
def a_picture_from_comfy(t):
    win = t.win
    folder = comfy.find_comfy(win.cfg.data.get("comfy_dir", ""))
    if not (folder or comfy.alive(win.imaging.comfy_url)):
        raise Skip(tr("nie ma ComfyUI"))
    if not comfy.alive(win.imaging.comfy_url) and not comfy.on_disk(folder):
        raise Skip(tr("w ComfyUI nie ma modelu obrazów"))
    win.imaging.last_image = None
    win.imaging.generate_image({"prompt": t.prompt("T32"), "negative": "", "checkpoint": "", "width": 512,
                                "height": 512, "size": "512×512", "steps": 12, "cfg": 7.0, "seed": 7, "workflow": ""})
    yield lambda: win.imaging.image_job is None
    if not win.imaging.last_image:
        return win.imaging.image_status[:200]
    yield lambda: win.server.state in (srv.READY, srv.STOPPED, srv.ERROR)
    return ""


@case("T33", MODEL, 1200)
def a_prop(t):
    blender = props.find_blender(t.win.cfg.data.get("blender", ""))
    if not blender:
        raise Skip(tr("nie ma Blendera"))
    if blender == props.FLATPAK or not props.sandbox_works():
        raise Skip(tr("bez piaskownicy (bwrap) nie uruchamiam skryptu modelu bez pytania"))
    t.auto()
    made = []

    def run_blender() -> bool:
        script = t.win.offers.prop_script
        if not script:
            return False
        t.win.ui.ask.close_bar()
        made.append(script)
        t.win.offers._run_prop(script, blender, True)
        return True
    t.drive.on_ask = run_blender
    t.send(t.prompt("T33"))
    yield
    if not made:
        return tr("model nie napisał skryptu propa")
    fbx, png = props.outputs(t.project, made[-1])
    if not fbx.is_file():
        return tr("nie powstał plik FBX")
    return "" if png.with_suffix(".obj").is_file() else tr("brak siatki do podglądu 3D")


@case("T34", MODEL, 900)
def a_mockup(t):
    if not (uimode.engine_available() and props.sandbox_works()):
        raise Skip(tr("podgląd makiet wymaga WebEngine i bwrap"))
    t.auto()
    t.send(t.prompt("T34"))
    yield
    if not list((t.project / uimode.DESIGN_DIR).glob("*.html")):
        return tr("model nie zapisał makiety")
    return "" if list((t.project / ".grafit" / "previews").glob("*.png")) else tr("brak obrazu podglądu")


@case("T39", MODEL, 900)
def hibernation(t):
    t.need_local_model()
    win = t.win
    t.send("Zapamiętaj liczbę 7316.")
    yield
    win.serving.hibernate()
    yield lambda: win.server.state in (srv.STOPPED, srv.ERROR)
    win.serving.toggle_hibernation()
    yield lambda: win.server.state in (srv.READY, srv.ERROR)
    if win.server.state != srv.READY:
        return tr("model się nie wybudził")
    yield
    t.send(t.prompt("T39"))
    yield
    return "" if "7316" in t.messages()[-1].get("content", "") else tr("po wybudzeniu rozmowa zginęła")


@case("T40", MODEL, 900)
def speed_measurement(t):
    t.need_local_model()
    win = t.win
    kept = list(win.cfg.data.get("benchmarks", []))
    win.pages.open_monitor()
    win.pages.close_page()
    win.serving.run_benchmark()
    yield lambda: win.serving.bench_worker is None
    measured = win.cfg.data.get("benchmarks", [])[len(kept):] or win.cfg.data.get("benchmarks", [])[-1:]
    ok = win.cfg.data.get("benchmarks", []) != kept
    win.cfg.data["benchmarks"] = kept
    win.cfg.save()
    return "" if ok and measured else tr("pomiar się nie udał")


@case("T41", MODEL)
def server_log(t):
    t.need_local_model()
    return "" if t.win.server.lines else tr("log llama-server jest pusty")
