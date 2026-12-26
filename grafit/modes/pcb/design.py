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

from . import blocks, schematic
from .boardlib import rules
from . import symbols as kicad_symbols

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
    "These blocks are already wired and tested. Do not design them yourself: add "
    '"blocks": [{"type": "usb_c", "nets": {"DP": "USB_DP"}}] next to components and nets ("nets" joins a '
    "block's port to your net; without it the port's own name is used):\n" + blocks.catalogue() + "\n"
    "Before wiring any IC, module, connector, transistor or relay, call kicad_pins with its name and use the pin "
    "numbers it returns; do not recall pinouts from memory or search the web for them. If the library has no such "
    "part, use the usual pinout, say in the description that it is unverified, and go on. Think briefly and never "
    "weigh the same question twice. "
    "For screw terminals use TerminalBlock footprints, not pin headers.")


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


def similar(footprint: str, dirs: list, limit: int = 3) -> list:
    """Footprints that exist and share the words of a name that does not."""
    words = {w for w in re.split(r"[^a-z0-9]+", footprint.lower()) if len(w) >= 3}
    own = {w for w in re.split(r"[^a-z0-9]+", footprint.lower().split(":")[-1]) if len(w) >= 3}
    found = []
    for d in dirs:
        for f in d.glob("*.pretty/*.kicad_mod"):
            name = "%s:%s" % (f.parent.stem, f.stem)
            flat = re.sub(r"[^a-z0-9]", "", name.lower())
            part = re.sub(r"[^a-z0-9]", "", f.stem.lower())
            if sum(len(w) for w in own if w in part) >= 4:          # the library's name alone says too little
                found.append((-sum(len(w) for w in words if w in flat), len(name), name))
    return [name for *_, name in sorted(found)[:limit]]


def check(design: dict, dirs: list | None = None, symbols: list | None = None) -> tuple:
    """(errors, warnings, normalised design)."""
    dirs = footprint_dirs() if dirs is None else dirs
    errors, warnings, comps, nets = [], [], {}, {}
    if isinstance(design, dict) and design.get("blocks"):
        design, errors = blocks.expand(dict({"components": [], "nets": {}}, **design))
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
                close = similar(fp, dirs)
                errors.append("%s: footprint %s does not exist in the KiCad libraries." % (ref, fp)
                              + (" Ones that do: %s." % ", ".join(close) if close else ""))
        comps[ref] = {"ref": ref, "value": str(c.get("value", "")), "footprint": fp,
                      "description": str(c.get("description", "")), "pads": found,
                      "group": str(c.get("group", ""))}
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
            pads_of = comps[ref]["pads"]
            shield = {"S1": "SH", "SH": "S1"}.get(pin)          # one shield pad, two names between library versions
            if pads_of is not None and pin not in pads_of and shield in pads_of:
                pin = shield
            key = "%s.%s" % (ref, pin)
            if key in used and used[key] != name:
                errors.append("Pin %s is in two nets (%s and %s): that shorts them." % (key, used[key], name)
                              + _wrong_net(comps[ref], pin, used[key], name, design["nets"]))
                continue
            if comps[ref]["pads"] is not None and pin not in comps[ref]["pads"]:
                errors.append("%s has no pad %s (pads: %s)." % (ref, pin, ", ".join(sorted(comps[ref]["pads"], key=_natural)[:40])))
                continue
            used[key] = name
            clean.append((ref, pin))
        if len(set(clean)) < 2:
            warnings.append("Net %s connects fewer than two pins." % name)
        nets[str(name)] = sorted(set(clean), key=lambda n: (_natural(n[0]), _natural(n[1])))
    symbols = kicad_symbols.symbol_dirs() if symbols is None else symbols
    if symbols:
        lib = kicad_symbols.library(symbols)
        for c in comps.values():
            errors += kicad_symbols.check_pins(c, used, lib)
        errors += kicad_symbols.check_names(comps, nets, lib)
    errors += check_unwired(comps, used)
    errors += check_two_pin(comps, used, no_connect)
    errors += check_relay_coils(comps, nets, used)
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
    return errors, warnings, {"title": str(design.get("title", "")), "components": comps, "nets": nets,
                              "no_connect": sorted(no_connect)}


def check_unwired(comps: dict, used: dict) -> list:
    """A part with no pin in any net does nothing: usually a second copy of what a block already has."""
    alone = ("MountingHole", "Fiducial", "TestPoint")
    return ["%s: none of its pads is in any net. Remove it, or wire it. A ready-made block brings its own parts, "
            "do not list them again." % ref for ref, c in comps.items()
            if c["pads"] and not c["footprint"].startswith(alone)
            and not any(key.startswith(ref + ".") for key in used)]


GROUND = re.compile(r"^(?:[ADP]?GND|VSS)(?:_|$)", re.I)


def check_two_pin(comps: dict, used: dict, no_connect: set) -> list:
    """Mistakes in parts with two ends that need no datasheet."""
    errors = []
    for ref, c in comps.items():
        if not re.match(r"(?:Resistor|Capacitor|Inductor|LED|Diode)_", c["footprint"]) or \
                c["pads"] is None or set(c["pads"]) != {"1", "2"}:
            continue
        a, b = used.get(ref + ".1"), used.get(ref + ".2")
        if a and a == b:
            errors.append("%s has both ends in net %s, so it is shorted out: a two-pin part goes between two "
                          "different nets." % (ref, a))
        free = [p for p, net in (("1", a), ("2", b)) if net is None and ref + "." + p not in no_connect]
        if len(free) == 1:
            errors.append("%s: only one end is wired, pad %s is in no net "
                          "(if that is meant, list %s.%s in no_connect)." % (ref, free[0], ref, free[0]))
        if c["footprint"].startswith("LED_") and b and GROUND.match(b) and a and not GROUND.match(a):
            errors.append("%s is backwards: in KiCad pad 1 of an LED is the cathode and pad 2 the anode. "
                          "Swap %s.1 and %s.2." % (ref, ref, ref))
    return errors


def _wrong_net(comp: dict, pin: str, first: str, second: str, nets: dict) -> str:
    """For a two-pin part: the net that also lists its other pad is the one this pad does not belong in."""
    if comp["pads"] != {"1", "2"} or pin not in comp["pads"]:
        return ""
    other = "%s.%s" % (comp["ref"], "2" if pin == "1" else "1")
    for wrong, right in ((second, first), (first, second)):
        listed = nets.get(wrong)
        if isinstance(listed, list) and other in map(str, listed):
            return (" %s also lists %s, and a two-pin part goes between two nets: remove %s.%s from %s and keep "
                    "it in %s." % (wrong, other, comp["ref"], pin, wrong, right))
    return ""


def check_relay_coils(comps: dict, nets: dict, used: dict) -> list:
    """SRD relays have no pin names in the library, so coil and contacts are easy to swap."""
    errors = []
    for ref, c in comps.items():
        if "SANYOU_SRD" not in c["footprint"] or c["pads"] is None:
            continue
        ends = [used.get(ref + ".2"), used.get(ref + ".5")]
        alone = []                  # coil ends whose wire leads only to a connector
        for pad, net in zip(("2", "5"), ends):
            others = [comps[r]["footprint"] for r, _ in nets.get(net, []) if r != ref]
            if net is None or (not rules.POWER.match(net) and not GROUND.match(net)
                               and all(f.startswith(("Connector", "TerminalBlock")) for f in others)):
                alone.append(pad)
        if len(alone) == 1 or None in ends:
            errors.append("%s: the coil is between pads 2 and 5; the contacts are 1 (common), 3 (normally open) and "
                          "4 (normally closed). Coil pad %s is not wired to what drives or feeds the coil."
                          % (ref, alone[0]))
    return errors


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


BOARD_SCRIPT = Path(__file__).with_name("board.py")
FREEROUTE_SCRIPT = Path(__file__).with_name("freeroute.py")
MESH_SCRIPT = Path(__file__).with_name("boardmesh.py")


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


def board(source: Path, target: Path, dirs: list | None = None, freerouting: str = "") -> dict:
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
        found = dict(_last_json(done.stdout), mains=not job["route"],
                     relays=any(c["footprint"].startswith("Relay") for c in d["components"].values()))
        if freerouting and job["route"]:
            _reroute(found, d, target, exe, freerouting)
        return found
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as e:
        return {"error": str(e)[:300]}


def _last_json(text: str) -> dict:
    """The script's own line: KiCad may print its complaints around it."""
    return json.loads([line for line in text.splitlines() if line.startswith("{")][-1])


def _reroute(found: dict, d: dict, target: Path, exe: str, jar: str) -> None:
    """Freerouting instead of our tracks, when it connects everything. Ours stay when it does not."""
    java = shutil.which("java")
    if not (java and Path(jar).is_file()):
        found["freerouting_error"] = "no java" if not java else "no file"
        return
    wanted = {n: rules.POWER_WIDTH for n in d["nets"] if rules.POWER.match(n)}
    terminals = {ref for ref, c in d["components"].items() if "TerminalBlock" in c["footprint"]}
    wanted.update({n: rules.LOAD_WIDTH for n, nodes in d["nets"].items() if any(r in terminals for r, _ in nodes)})
    try:
        done = subprocess.run([exe, "-I", str(FREEROUTE_SCRIPT), str(target), str(jar), java, json.dumps(wanted)],
                              capture_output=True, text=True, timeout=660)
        result = _last_json(done.stdout)
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as e:
        result = {"error": str(e)[:200]}
    if result.get("error"):
        found["freerouting_error"] = result["error"]
    else:
        found.update(router="freerouting", tracks=result["tracks"], unrouted=[], thin=[])


def model(board_file: Path, target: Path) -> str:
    """Write a 3D model (.obj) of a board; "" when done, otherwise what went wrong."""
    exe = pcbnew_python()
    if not exe:
        return "no pcbnew"
    try:
        done = subprocess.run([exe, "-I", str(MESH_SCRIPT), str(board_file), str(target)],
                              capture_output=True, text=True, timeout=120)
        _last_json(done.stdout)
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as e:
        return str(e)[:200]
    return "" if Path(target).is_file() else (done.stderr.strip().splitlines() or ["no file"])[-1][:200]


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
    drawing = out_dir / (Path(source).stem + ".kicad_sch")
    try:
        if drawing.is_symlink() or (drawing.is_file() and not schematic.ours(
                drawing.read_text(encoding="utf-8", errors="replace"))):
            warnings.append("%s was saved in KiCad, so it is kept; delete it to have a new one drawn." % drawing.name)
        else:
            drawing.write_text(schematic.schematic(d, Path(source).stem, no_connect=d["no_connect"]), encoding="utf-8")
            written.append(drawing)
    except (OSError, ValueError, KeyError) as e:
        warnings.append("The schematic was not drawn: %s" % e)
    return [], warnings, written
