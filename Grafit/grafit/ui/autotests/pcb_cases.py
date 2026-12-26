"""Circuit boards: from a sentence to a routed board. KiCad's libraries are needed."""
import json

from . import PCB, case
from ...core.i18n import tr
from ...modes.pcb import check as kicad
from ...modes.pcb import design as pcb
from ...modes.pcb import production
from ...system.autotest import Skip


def _why_no_board(t, notes: str) -> str:
    """What stopped it: no design file, the errors the check still finds, or what the board maker said."""
    designs = sorted((t.project / pcb.DESIGN_DIR).glob("*.json"))
    if not designs:
        return tr("model nie zapisał pliku projektu")
    try:
        errors, _, _ = pcb.check(json.loads(designs[-1].read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, AttributeError) as e:
        errors = [str(e)]
    if errors:
        return "%d × %s" % (len(errors), "; ".join(errors[:4])[:600])
    return " ".join(notes.split())[-400:] or tr("brak szczegółów")


def _board(t, ident: str, must_connect=()):
    """Send the prompt, then judge the design file, the board and what could not be routed."""
    if not (pcb.footprint_dirs() and pcb.pcbnew_python()):
        raise Skip(tr("brak KiCada z bibliotekami (sudo dnf install kicad)"))
    t.auto()
    t.send(t.prompt(ident))
    yield
    boards = sorted((t.project / "pcb").glob("*/*.kicad_pcb"))
    notes = "\n".join(m.get("content", "") for m in t.messages() if m["role"] == "note")
    if not boards:
        return tr("płytka nie powstała: %s") % _why_no_board(t, notes)
    unrouted = tr("\nTych połączeń nie udało się poprowadzić, dokończ w KiCad (klawisz X): %s")
    if unrouted.split("%s")[0].strip() in notes:
        return tr("nie wszystkie połączenia są poprowadzone")
    if must_connect:
        design = json.loads((t.project / pcb.DESIGN_DIR / (boards[0].stem + ".json")).read_text(encoding="utf-8"))
        wired = {node for nodes in design.get("nets", {}).values() for node in nodes}
        chip = next((c["ref"] for c in design.get("components", [])
                     if "328" in str(c.get("value", "")) + str(c.get("footprint", ""))), "U1")
        lost = [pin for pin in must_connect if "%s.%s" % (chip, pin) not in wired]
        if lost:
            return tr("niepodłączone nóżki zasilania: %s") % ", ".join(lost)
    return ""


@case("T35", PCB, 1800)
def running_light(t):
    return (yield from _board(t, "T35"))


@case("T36", PCB, 600)
def kicad_check(t):
    cli = kicad.find_cli()
    if not (cli and pcb.footprint_dirs() and pcb.pcbnew_python()):
        raise Skip(tr("brak KiCada"))
    source = t.project / "r.json"
    source.write_text(json.dumps({"components": [
        {"ref": "R1", "value": "1k", "footprint": "Resistor_SMD:R_0603_1608Metric"},
        {"ref": "R2", "value": "1k", "footprint": "Resistor_SMD:R_0603_1608Metric"}],
        "nets": {"A": ["R1.1", "R2.1"], "B": ["R1.2", "R2.2"]}}), encoding="utf-8")
    errors, _warnings, _files = pcb.build(source, t.project / "pcb" / "r")
    board = t.project / "pcb" / "r" / "r.kicad_pcb"
    if errors or pcb.board(source, board).get("error"):
        return tr("nie udało się zbudować płytki wzorcowej")
    made = production.export(board, cli)
    if not any(f.endswith("-gerber.zip") for f in made["files"]):
        return tr("nie powstały gerbery")
    if made["errors"] is None:
        raise Skip(tr("gerbery są, ale ERC/DRC wymaga KiCada 8+"))
    return tr("DRC zgłasza błędy na płytce wzorcowej: %d") % made["errors"] if made["errors"] else ""
    yield


@case("T54", PCB, 1800)
def microcontroller(t):
    return (yield from _board(t, "T54", ("7", "8", "20", "22")))


@case("T55", PCB, 1800)
def relays(t):
    return (yield from _board(t, "T55"))


@case("T56", PCB, 2400)
def esp32(t):
    return (yield from _board(t, "T56"))
