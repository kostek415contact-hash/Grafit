"""PCB mode: the model describes a circuit as JSON; the app checks it and writes a KiCad netlist.

Only data is processed, nothing from the model is executed. Footprints and their pad numbers are
checked against the installed KiCad libraries when they are present.
"""
import csv
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DESIGN_DIR = "Tools/PCB"
MAINS = re.compile(r"(?i)^(l|n|pe|l[123]|ac_?[ln]|.*230v.*|.*mains.*|.*sie[cć].*)$")
_PAD = re.compile(r'\(pad\s+(?:"([^"]*)"|([^\s()"]+))\s')

PCB_PROMPT = (
    "Mode: PCB. Describe the circuit as ONE JSON file saved with create_file (or changed with edit_file) at "
    + DESIGN_DIR + "/<snake_case_name>.json, format:\n"
    '{"title": "...", "components": [{"ref": "R1", "value": "10k", "footprint": "Resistor_SMD:R_0805_2012Metric", '
    '"description": "..."}], "nets": {"VCC": ["U1.8", "R1.1"], "GND": ["U1.4"]}, "no_connect": ["U1.5"]}\n'
    "Use KiCad footprint names (Library:Name). Pins are footprint pad numbers: take them from the datasheet "
    "pinout and say which pins you are unsure about. Include decoupling capacitors and connectors. "
    "The app checks the file and reports problems; fix them.\n"
    "Facts, do not work them out again: ATmega328P DIP-28: 1 RESET, 7 VCC, 8 GND, 9-10 crystal, 17 MOSI, 18 MISO, "
    "19 SCK, 20 AVCC, 21 AREF, 22 GND. AVR ISP 2x3 header: 1 MISO, 2 VCC, 3 SCK, 4 MOSI, 5 RESET, 6 GND. "
    "Relay Relay_THT:Relay_SPDT_SANYOU_SRD_Series_Form_C: pads 2 and 5 are the coil, 1 COM, 3 NO, 4 NC. "
    "CH340C (no crystal needed): 1 GND, 2 TXD, 3 RXD, 4 V3, 5 D+, 6 D-, 13 DTR, 14 RTS, 16 VCC. ESP32-WROOM-32: "
    "1,15,38,39 GND, 2 3V3, 3 EN, 25 IO0, 34 RXD0, 35 TXD0. USB-C: A4,A9,B4,B9 VBUS; A1,A12,B1,B12 GND; A5 and "
    "B5 are CC (5.1k to GND each); A6,B6 D+; A7,B7 D-. ESP auto reset: NPN 1 (base from DTR over 10k, emitter RTS, "
    "collector EN), NPN 2 (base from RTS over 10k, emitter DTR, collector IO0); SOT-23 NPN: 1 B, 2 E, 3 C.\n"
    "Think briefly. When unsure about a pin, choose the usual one, say so in the description and go on; never "
    "weigh the same question twice.")


def footprint_dirs() -> list:
    cands = [os.environ.get("KICAD_FOOTPRINT_DIR", ""), "/usr/share/kicad/footprints", "/usr/local/share/kicad/footprints"]
    cands += glob.glob("/var/lib/flatpak/runtime/org.kicad.KiCad.Library.Footprints/*/stable/active/files/footprints")
    cands += glob.glob(os.path.expanduser("~/.local/share/flatpak/runtime/org.kicad.KiCad.Library.Footprints/*/stable/active/files/footprints"))
    return [Path(c) for c in cands if c and os.path.isdir(c)]


def pads(footprint: str, dirs: list):
    """Set of pad numbers of 'Lib:Name', or None if the footprint is not found."""
    lib, _, name = footprint.partition(":")
    if not name or any(x in lib + name for x in ("/", "\\", "..")):
        return None
    for d in dirs:
        f = d / (lib + ".pretty") / (name + ".kicad_mod")
        if f.is_file():
            text = f.read_text(encoding="utf-8", errors="replace")
            return {a or b for a, b in _PAD.findall(text) if a or b}
    return None


# chips small models often get wrong: value -> (pin count, pins that must be wired, what they are)
CHIPS = (
    (r"(NE|NA|SA|LM)555", 8, {"1": "GND", "4": "RESET", "8": "VCC"}),
    (r"(CD|HEF|HCF|MC1)4017", 16, {"8": "VSS/GND", "13": "clock enable", "15": "reset", "16": "VDD"}),
    (r"(CD|HEF|HCF|MC1)4060", 16, {"8": "VSS/GND", "12": "reset", "16": "VDD"}),
    (r"74(HC|HCT|LS)595", 16, {"8": "GND", "10": "SRCLR", "13": "OE", "16": "VCC"}),
    (r"74(HC|HCT|LS)(00|04|08|14|32)", 14, {"7": "GND", "14": "VCC"}),
    (r"(LM)(358|393)", 8, {"4": "GND/V-", "8": "VCC"}),
    (r"LM324", 14, {"4": "VCC", "11": "GND/V-"}),
    (r"ULN2003", 16, {"8": "GND"}),
    (r"ULN280[34]", 18, {"9": "GND"}),
    (r"ATMEGA(328|168|88|8)(P|PA)?PU", 28, {"7": "VCC", "8": "GND", "22": "GND"}),
)


def chip_errors(comp: dict, used: dict) -> list:
    """Wrong package size or missing power on a well-known chip."""
    value = re.sub(r"[\s_-]", "", comp["value"]).upper()
    for pattern, count, needed in CHIPS:
        if not re.match(pattern, value):
            continue
        ref, out = comp["ref"], []
        package = re.search(r"(?:DIP|SOIC|TSSOP|SOP)-(\d+)", comp["footprint"])
        if package and int(package.group(1)) != count:
            out.append("%s: %s has %d pins, but the footprint %s has %s. Use the %d-pin package."
                       % (ref, comp["value"], count, comp["footprint"], package.group(1), count))
        missing = ["pin %s (%s)" % (p, what) for p, what in needed.items() if "%s.%s" % (ref, p) not in used]
        if missing:
            out.append("%s (%s) is not wired on %s: every one of these must be in a net."
                       % (ref, comp["value"], ", ".join(missing)))
        return out
    return []


def check(design: dict, dirs: list | None = None) -> tuple:
    """(errors, warnings, normalised design)."""
    dirs = footprint_dirs() if dirs is None else dirs
    errors, warnings, comps, nets = [], [], {}, {}
    if not isinstance(design, dict) or not isinstance(design.get("components"), list) or \
            not isinstance(design.get("nets"), dict):
        return ["The file must have a 'components' list and a 'nets' object."], [], None
    for c in design["components"]:
        ref = str(c.get("ref", "")).strip() if isinstance(c, dict) else ""
        if not re.fullmatch(r"[A-Za-z]+\d+", ref):
            errors.append("Bad or missing component ref: %r" % (ref or c))
            continue
        if ref in comps:
            errors.append("Duplicate ref %s." % ref)
        fp = str(c.get("footprint", "")).strip()
        found = None
        if ":" not in fp:
            errors.append("%s: footprint must look like Library:Name." % ref)
        elif dirs:
            found = pads(fp, dirs)
            if found is None:
                errors.append("%s: footprint %s does not exist in the KiCad libraries." % (ref, fp))
        comps[ref] = {"ref": ref, "value": str(c.get("value", "")), "footprint": fp,
                      "description": str(c.get("description", "")), "pads": found}
    used = {}
    no_connect = {str(x) for x in design.get("no_connect", []) or []}
    for name, nodes in design["nets"].items():
        if not isinstance(nodes, list):
            errors.append("Net %s must be a list of 'REF.pin' strings." % name)
            continue
        clean = []
        for node in nodes:
            ref, _, pin = str(node).partition(".")
            if ref not in comps or not pin:
                errors.append("Net %s: unknown node %r." % (name, node))
                continue
            key = "%s.%s" % (ref, pin)
            if key in used and used[key] != name:
                errors.append("Pin %s is in two nets (%s and %s): that shorts them." % (key, used[key], name))
                continue
            if comps[ref]["pads"] is not None and pin not in comps[ref]["pads"]:
                errors.append("%s has no pad %s (pads: %s)." % (ref, pin, ", ".join(sorted(comps[ref]["pads"], key=_natural)[:40])))
                continue
            used[key] = name
            clean.append((ref, pin))
        if len(set(clean)) < 2:
            warnings.append("Net %s connects fewer than two pins." % name)
        nets[str(name)] = sorted(set(clean), key=lambda n: (_natural(n[0]), _natural(n[1])))
    for c in comps.values():
        errors += chip_errors(c, used)
    for ref, c in comps.items():
        free = [p for p in (c["pads"] or ()) if "%s.%s" % (ref, p) not in used and "%s.%s" % (ref, p) not in no_connect]
        if free:
            warnings.append("%s: unconnected pads %s." % (ref, ", ".join(sorted(free, key=_natural)[:20])))
        elif c["pads"] is None and not any(k.startswith(ref + ".") for k in used):
            warnings.append("%s is not connected to anything." % ref)
    if any(MAINS.match(n) for n in nets):
        warnings.append("MAINS VOLTAGE nets present: check creepage/clearance, fusing and insulation yourself; "
                        "nothing here verifies electrical safety.")
    if not dirs:
        warnings.append("KiCad footprint libraries not found: footprints and pad numbers were NOT checked.")
    return errors, warnings, {"title": str(design.get("title", "")), "components": comps, "nets": nets}


def _natural(s: str):
    return [(0, int(t)) if t.isdigit() else (1, t) for t in re.split(r"(\d+)", s) if t]


def _q(s: str) -> str:
    return '"%s"' % str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def netlist(d: dict) -> str:
    out = ['(export (version "E")', "  (design (source %s) (tool \"Grafit\"))" % _q(d["title"]), "  (components"]
    for c in sorted(d["components"].values(), key=lambda c: _natural(c["ref"])):
        out.append("    (comp (ref %s) (value %s) (footprint %s))" % (_q(c["ref"]), _q(c["value"] or "~"), _q(c["footprint"])))
    out += ["  )", "  (nets"]
    for code, (name, nodes) in enumerate(d["nets"].items(), 1):
        out.append("    (net (code %s) (name %s)" % (_q(code), _q(name)))
        out += ["      (node (ref %s) (pin %s))" % (_q(r), _q(p)) for r, p in nodes]
        out.append("    )")
    out += ["  )", ")"]
    return "\n".join(out) + "\n"


def bom_csv(d: dict) -> str:
    groups = {}
    for c in d["components"].values():
        groups.setdefault((c["value"], c["footprint"]), []).append(c["ref"])
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["refs", "qty", "value", "footprint"])
    for (value, fp), refs in sorted(groups.items(), key=lambda g: _natural(min(g[1], key=_natural))):
        cells = [" ".join(sorted(refs, key=_natural)), len(refs), value, fp]
        # a spreadsheet must not run model text as a formula
        w.writerow(["'" + x if isinstance(x, str) and x[:1] in "=+-@" else x for x in cells])
    return buf.getvalue()


def connections_md(d: dict, warnings: list) -> str:
    lines = ["# %s – connections" % (d["title"] or "PCB"), "",
             "Check every pin number against the datasheet before ordering.", ""]
    for name, nodes in d["nets"].items():
        lines.append("- **%s**: %s" % (name, ", ".join("%s.%s" % n for n in nodes)))
    if warnings:
        lines += ["", "## Warnings"] + ["- " + w for w in warnings]
    return "\n".join(lines) + "\n"


BOARD_SCRIPT = Path(__file__).with_name("pcb_board.py")


def pcbnew_python() -> str:
    """A Python that can import KiCad's pcbnew ("" when there is none)."""
    for exe in ("/usr/bin/python3", shutil.which("python3"), sys.executable):
        if exe and os.path.exists(exe):
            try:
                if subprocess.run([exe, "-I", "-c", "import pcbnew"], capture_output=True, timeout=30).returncode == 0:
                    return exe
            except (OSError, subprocess.SubprocessError):
                continue
    return ""


def board(source: Path, target: Path, dirs: list | None = None) -> dict:
    """Write a .kicad_pcb with placed parts and routed tracks. {"unrouted", "tracks", "size"} or {"error"}."""
    dirs = footprint_dirs() if dirs is None else dirs
    try:
        errors, _, d = check(json.loads(Path(source).read_text(encoding="utf-8")), dirs)
    except (OSError, ValueError, TypeError, AttributeError) as e:
        return {"error": str(e)}
    if errors or not dirs:
        return {"error": errors[0] if errors else "no KiCad footprint libraries"}
    exe = pcbnew_python()
    if not exe:
        return {"error": "no pcbnew"}
    job = {"components": d["components"], "nets": d["nets"], "dirs": [str(x) for x in dirs],
           "route": not any(MAINS.match(n) for n in d["nets"])}      # mains voltage is drawn by a person
    for c in job["components"].values():
        c.pop("pads", None)
    try:
        done = subprocess.run([exe, "-I", str(BOARD_SCRIPT), str(target)], input=json.dumps(job),
                              capture_output=True, text=True, timeout=240)
        if done.returncode:
            return {"error": (done.stderr.strip().splitlines() or ["exit %d" % done.returncode])[-1][:300]}
        return dict(json.loads(done.stdout.strip().splitlines()[-1]), mains=not job["route"],
                    relays=any(c["footprint"].startswith("Relay") for c in d["components"].values()))
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as e:
        return {"error": str(e)[:300]}


def build(source: Path, out_dir: Path, dirs: list | None = None) -> tuple:
    """(errors, warnings, written files)."""
    try:
        design = json.loads(Path(source).read_text(encoding="utf-8"))
        errors, warnings, d = check(design, dirs)
    except (OSError, ValueError, TypeError, AttributeError) as e:
        return ["The file is not a valid design: %s" % e], [], []
    if errors:
        return errors, warnings, []
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, text in ((Path(source).stem + ".net", netlist(d)), ("bom.csv", bom_csv(d)),
                       ("connections.md", connections_md(d, warnings))):
        f = out_dir / name
        if f.is_symlink():
            return ["Refusing to overwrite a link: %s" % f.name], warnings, written
        f.write_text(text, encoding="utf-8")
        written.append(f)
    return [], warnings, written
