"""ERC of schematics and DRC of boards with KiCad's own command line tool (KiCad 8 or newer)."""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from ...core.i18n import tr

SKIP = {".git", ".grafit", "node_modules", "Library", "Temp", "obj"}
MAX_FILES = 6
MAX_LINES = 40


def find_cli() -> list:
    """Command that starts kicad-cli ([] when KiCad is not installed)."""
    path = shutil.which("kicad-cli")
    if path:
        return [path]
    for base in ("/var/lib/flatpak/app", os.path.expanduser("~/.local/share/flatpak/app")):
        if os.path.isdir(os.path.join(base, "org.kicad.KiCad")):
            return ["flatpak", "run", "--unshare=network", "--filesystem=/tmp", "--command=kicad-cli",
                    "org.kicad.KiCad"]
    return []


def files(root) -> list:
    """Boards and top schematic sheets of the project."""
    found = []
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if d not in SKIP and not d.endswith("-backups"))
        found += [Path(dp) / f for f in sorted(fn)
                  if f.endswith((".kicad_sch", ".kicad_pcb")) and not f.startswith(("_autosave", "~"))
                  and not (Path(dp) / f).is_symlink()]
        if len(found) > 100:
            break
    sheets = set()                       # a sub-sheet is checked together with the sheet that uses it
    for f in found:
        if f.suffix == ".kicad_sch":
            try:
                text = f.read_text(encoding="utf-8", errors="replace")[:5_000_000]
            except OSError:
                continue
            for name in re.findall(r'\(property\s+"Sheet ?file"\s+"([^"]+)"', text):
                sheets.add(os.path.normpath(f.parent / name))
    return [f for f in found if os.path.normpath(f) not in sheets][:MAX_FILES]


def parse(report: dict) -> list:
    """[(severity, message)] from an ERC or DRC JSON report."""
    groups = [report.get("violations"), report.get("unconnected_items"), report.get("schematic_parity")]
    groups += [s.get("violations") for s in report.get("sheets") or [] if isinstance(s, dict)]
    out = []
    for group in groups:
        for v in group or []:
            if not isinstance(v, dict) or v.get("excluded"):
                continue
            where = []
            for item in (v.get("items") or [])[:3]:
                pos = item.get("pos") or {}
                at = " @(%s, %s)" % (pos.get("x"), pos.get("y")) if "x" in pos else ""
                where.append(str(item.get("description", "")) + at)
            out.append((str(v.get("severity", "error")),
                        str(v.get("description", v.get("type", "?"))) + (": " + "; ".join(where) if where else "")))
    return out


def check_file(cli: list, path: Path) -> list:
    kind = ["sch", "erc"] if path.suffix == ".kicad_sch" else ["pcb", "drc"]
    with tempfile.TemporaryDirectory(prefix="grafit-kicad-") as tmp:
        report = os.path.join(tmp, "report.json")
        done = subprocess.run(cli + kind + ["--format", "json", "--severity-error", "--severity-warning",
                                            "-o", report, str(path)],
                              capture_output=True, text=True, timeout=180, cwd=tmp)
        try:
            with open(report, encoding="utf-8") as f:
                return parse(json.load(f))
        except (OSError, ValueError, AttributeError):
            tail = (done.stderr or done.stdout or "").strip()[-200:]
            if "erc" in tail.lower() or "drc" in tail.lower() or "Unknown" in tail or "Usage" in tail:
                raise RuntimeError(tr("ta wersja KiCada nie umie sprawdzać z linii poleceń (potrzebny KiCad 8+)"))
            raise RuntimeError(tail or tr("kicad-cli nie zapisał raportu"))


def check(root) -> dict:
    """{"errors": n, "warnings": n, "text": report, "files": names} of the whole project."""
    cli = find_cli()
    if not cli:
        raise RuntimeError(tr("nie znaleziono KiCada (kicad-cli). Zainstaluj: sudo dnf install kicad"))
    found = files(root)
    if not found:
        raise RuntimeError(tr("w projekcie nie ma pliku .kicad_sch ani .kicad_pcb"))
    errors = warnings = 0
    lines, names = [], []
    for path in found:
        rel = path.relative_to(root).as_posix()
        kind = "ERC" if path.suffix == ".kicad_sch" else "DRC"
        names.append(rel)
        try:
            rows = check_file(cli, path)
        except subprocess.TimeoutExpired:
            raise RuntimeError(tr("KiCad nie skończył w 3 minuty: %s") % rel) from None
        bad = sum(s == "error" for s, _ in rows)
        errors, warnings = errors + bad, warnings + len(rows) - bad
        lines.append("%s %s: %d errors, %d warnings" % (kind, rel, bad, len(rows) - bad))
        rows.sort(key=lambda r: r[0] != "error")
        lines += ["- [%s] %s" % r for r in rows[:MAX_LINES]]
        if len(rows) > MAX_LINES:
            lines.append("- … %d more" % (len(rows) - MAX_LINES))
    return {"errors": errors, "warnings": warnings, "files": names, "text": "\n".join(lines)[:9000]}


SCHEMA = {"type": "function", "function": {
    "name": "kicad_check",
    "description": "Run KiCad's ERC on the project's schematics and DRC on its boards and return the violations.",
    "parameters": {"type": "object", "properties": {}}}}
