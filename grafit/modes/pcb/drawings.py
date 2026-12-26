"""After a board is made: SVG pictures of it and of its schematic, and KiCad's ERC and DRC."""
import subprocess
import tempfile
from pathlib import Path

from . import check
from ...core.i18n import tr

LAYERS = "B.Cu,F.Cu,F.Silkscreen,Edge.Cuts"


def _run(command, cwd) -> bool:
    try:
        return subprocess.run(command, capture_output=True, timeout=120, cwd=cwd).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def export(cli: list, source: Path, target: Path) -> bool:
    """One SVG of a .kicad_pcb or .kicad_sch file."""
    with tempfile.TemporaryDirectory(prefix="grafit-kicad-") as tmp:
        out = Path(tmp) / "drawing.svg"
        if source.suffix == ".kicad_pcb":
            base = cli + ["pcb", "export", "svg", "--layers", LAYERS, "--page-size-mode", "2",
                          "--exclude-drawing-sheet", "-o", str(out)]
            # KiCad 9 and newer want to be told to make one file; older ones do not know the option
            done = _run(base + ["--mode-single", str(source)], tmp) and out.is_file()
            done = done or (_run(base + [str(source)], tmp) and out.is_file())
        else:
            done = _run(cli + ["sch", "export", "svg", "--exclude-drawing-sheet", "-o", tmp, str(source)], tmp)
            made = sorted(Path(tmp).glob("*.svg"))
            if done and made:
                out = made[0]
        if not (done and out.is_file()):
            return False
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(out.read_bytes())
        return True


def after_board(folder: Path, previews: Path, stem: str, cli: list | None = None) -> dict:
    """{"pictures": [paths], "erc": [(severity, message)] | None, "drc": [...] | None, "why": str}.
    None means the check did not run; "why" says what is missing."""
    cli = check.find_cli() if cli is None else cli
    found = {"pictures": [], "erc": None, "drc": None, "why": ""}
    if not cli:
        found["why"] = tr("nie znaleziono KiCada (kicad-cli). Zainstaluj: sudo dnf install kicad")
        return found
    for suffix, name, kind in ((".kicad_pcb", "-plytka.svg", "drc"), (".kicad_sch", "-schemat.svg", "erc")):
        source = Path(folder) / (stem + suffix)
        if not source.is_file() or source.is_symlink():
            continue
        target = Path(previews) / (stem + name)
        if not target.is_symlink() and export(cli, source, target):
            found["pictures"].append(str(target))
        try:
            found[kind] = check.check_file(cli, source)
        except (RuntimeError, OSError, subprocess.SubprocessError) as e:
            found["why"] = str(e)[:300]
    return found
