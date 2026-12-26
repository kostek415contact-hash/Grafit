"""Files to order a board: Gerbers and drill files in one zip, part positions, and a shopping list."""
import csv
import io
import json
import subprocess
import tempfile
import zipfile
from pathlib import Path

from . import check
from ...core.i18n import tr

LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
# what a footprint library means, in words for the shopping list
KINDS = {"Resistor": "rezystor", "Capacitor": "kondensator", "LED": "dioda LED", "Diode": "dioda",
         "Package_DIP": "układ scalony (DIP)", "Package_SO": "układ scalony (SMD)", "Package_QFP": "układ (QFP)",
         "Package_TO": "tranzystor / stabilizator", "Connector": "złącze", "TerminalBlock": "złącze śrubowe",
         "Relay": "przekaźnik", "Button_Switch": "przycisk", "Crystal": "kwarc", "Module": "moduł",
         "RF_Module": "moduł radiowy", "Inductor": "dławik", "Fuse": "bezpiecznik", "Potentiometer": "potencjometr"}


class ProductionError(Exception):
    pass


def kind_of(footprint: str) -> str:
    lib = footprint.partition(":")[0]
    for prefix, name in KINDS.items():
        if lib.startswith(prefix):
            return tr(name)
    return lib


def _cell(value) -> str:
    text = str(value)
    return "'" + text if text[:1] in "=+-@" else text      # a spreadsheet must not run model text as a formula


def shopping_list(bom: Path) -> str:
    """The order list made from bom.csv: what it is, value, package, how many (with one spare for cheap parts)."""
    rows = list(csv.DictReader(io.StringIO(Path(bom).read_text(encoding="utf-8"))))
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n", delimiter=";")        # Polish spreadsheets expect semicolons
    w.writerow([tr("Co"), tr("Wartość"), tr("Obudowa"), tr("Sztuk"), tr("Z zapasem"), tr("Oznaczenia")])
    for row in rows:
        fp, qty = row.get("footprint", ""), int(row.get("qty") or 0)
        spare = qty + max(2, qty // 10) if fp.startswith(("Resistor", "Capacitor", "LED", "Diode")) else qty
        w.writerow([_cell(kind_of(fp)), _cell(row.get("value", "")), _cell(fp.partition(":")[2]), qty, spare,
                    _cell(row.get("refs", ""))])
    return "\ufeff" + out.getvalue()


def _run(command, cwd):
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=180, cwd=cwd)
    except (OSError, subprocess.SubprocessError) as e:
        raise ProductionError(str(e)[:200])
    if done.returncode:
        raise ProductionError(((done.stderr or done.stdout).strip().splitlines() or ["?"])[-1][:200])


def export(board: Path, cli: list | None = None) -> dict:
    """Into <folder of the board>/produkcja: <name>-gerber.zip, positions and the shopping list.
    {"folder", "files", "errors" (DRC errors, None when not checked), "warnings": [text]}"""
    board = Path(board)
    cli = check.find_cli() if cli is None else cli
    if not cli:
        raise ProductionError(tr("nie znaleziono KiCada (kicad-cli). Zainstaluj: sudo dnf install kicad"))
    if not board.is_file() or board.is_symlink():
        raise ProductionError(tr("nie ma płytki %s") % board.name)
    out = board.parent / "produkcja"
    if out.is_symlink():
        raise ProductionError(tr("folder produkcja jest dowiązaniem"))
    out.mkdir(exist_ok=True)
    zipped = out / (board.stem + "-gerber.zip")
    files, notes = [], []
    for target in (zipped, out / (board.stem + "-pozycje.csv"), out / (board.stem + "-zakupy.csv")):
        if target.is_symlink():
            raise ProductionError(tr("%s jest dowiązaniem, nie nadpisuję") % target.name)
    with tempfile.TemporaryDirectory(prefix="grafit-gerber-") as tmp:
        gerbers = Path(tmp) / "gerber"
        gerbers.mkdir()
        _run(cli + ["pcb", "export", "gerbers", "--layers", LAYERS, "-o", str(gerbers) + "/", str(board)], tmp)
        _run(cli + ["pcb", "export", "drill", "-o", str(gerbers) + "/", str(board)], tmp)
        made = sorted(gerbers.iterdir())
        if not made:
            raise ProductionError(tr("KiCad nie zapisał żadnego pliku"))
        with zipfile.ZipFile(zipped, "w", zipfile.ZIP_DEFLATED) as z:
            for f in made:
                z.write(f, f.name)
        files.append(zipped)
        positions = Path(tmp) / "pos.csv"
        try:
            _run(cli + ["pcb", "export", "pos", "--format", "csv", "--units", "mm", "-o", str(positions), str(board)], tmp)
            target = out / (board.stem + "-pozycje.csv")
            target.write_bytes(positions.read_bytes())
            files.append(target)
        except (ProductionError, OSError) as e:
            notes.append(tr("Nie zapisałem pozycji części: %s") % e)
    bom = board.parent / "bom.csv"
    if bom.is_file() and not bom.is_symlink():
        try:
            target = out / (board.stem + "-zakupy.csv")
            target.write_text(shopping_list(bom), encoding="utf-8")
            files.append(target)
        except (OSError, ValueError, csv.Error) as e:
            notes.append(tr("Nie zapisałem listy zakupów: %s") % e)
    else:
        notes.append(tr("Brak bom.csv, więc nie ma listy zakupów."))
    errors = None
    try:
        errors = sum(s == "error" for s, _ in check.check_file(cli, board))
    except (RuntimeError, OSError, subprocess.SubprocessError, json.JSONDecodeError):
        notes.append(tr("DRC nie uruchomił się (potrzebny KiCad 8 lub nowszy), sprawdź płytkę w KiCad."))
    return {"folder": out, "files": [str(f) for f in files], "errors": errors, "warnings": notes}
