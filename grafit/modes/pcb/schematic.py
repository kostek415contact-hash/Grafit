"""A KiCad schematic (.kicad_sch) of a checked design, to look at and to run ERC on.

Parts are laid out in rows and joined by global labels with the net names, so nothing has to be routed.
The symbol comes from the KiCad libraries when one fits the part and has every wired pin; otherwise a plain
box with the footprint's pad numbers is drawn. KiCad's netlist of the file equals the design's netlist."""
import re
import uuid

from . import symbols as kicad_symbols

GRID = 1.27
PAGE_WIDTH = 380.0
GENERATOR = "grafit"
PASSIVES = {"Resistor_": "R", "Capacitor_": "C", "LED_": "LED", "Diode_": "D", "Inductor_": "L"}


def _q(text) -> str:
    return '"%s"' % str(text).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def _id(*parts) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "grafit:" + "/".join(map(str, parts))))


def _snap(x: float) -> float:
    return round(round(x / GRID) * GRID, 2)


def _block(text: str, start: int = 0) -> str:
    """The s-expression that opens at `start`, up to its closing bracket."""
    depth, quoted, i = 0, False, start
    while i < len(text):
        ch = text[i]
        if quoted:
            if ch == "\\":
                i += 1
            elif ch == '"':
                quoted = False
        elif ch == '"':
            quoted = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if not depth:
                return text[start:i + 1]
        i += 1
    return ""


class Symbol:
    """The embedded text of one symbol and where its pins are."""

    def __init__(self, lib_id: str, text: str):
        self.lib_id, self.text = lib_id, text
        self.units = {}                               # unit -> {pad: (x, y, angle)}; 0 is in every unit
        for m in re.finditer(r'\(symbol "(?:[^"\\]|\\.)*_(\d+)_(\d+)"', text):
            unit, style = int(m.group(1)), int(m.group(2))
            if style > 1:
                continue                              # the alternative (De Morgan) drawing
            body = _block(text, m.start())
            for p in re.finditer(r"\(pin\s", body):
                pin = _block(body, p.start())
                at = re.search(r"\(at\s+(\S+)\s+(\S+)\s+(\d+)\)", pin)
                number = re.search(r'\(number\s+"([^"]*)"', pin)
                if at and number:
                    self.units.setdefault(unit, {})[number.group(1)] = (
                        float(at.group(1)), float(at.group(2)), int(at.group(3)))

    def pads(self) -> set:
        return {p for pins in self.units.values() for p in pins}

    def placed_units(self) -> list:
        """[(unit number, {pad: position})] of the instances to draw."""
        common = self.units.get(0, {})
        numbered = sorted(u for u in self.units if u)
        return [(u, dict(common, **self.units[u])) for u in numbered] or [(1, common)]


def _from_library(lib, entry) -> Symbol | None:
    name, path = entry[0], entry[1]
    text = _block(lib.block(entry))
    parent = re.search(r'\(extends "((?:[^"\\]|\\.)+)"\)', text)
    if parent:
        found = next((e for e in lib.entries if e[0] == parent.group(1) and e[1] == path), None)
        if not found:
            return None
        text = _block(lib.block(found))
        text = text.replace('(symbol "%s_' % found[0], '(symbol "%s_' % name)
        name_of_block = found[0]
    else:
        name_of_block = name
    lib_id = "%s:%s" % (path.stem, name)
    text = text.replace('(symbol "%s"' % name_of_block, "(symbol %s" % _q(lib_id), 1)
    # a hidden power pin would join a net by its name; show it so only the wiring of the design counts
    text = re.sub(r"(\(length [^()]*\))(\s+)(?:hide\b|\(hide yes\))", r"\1\2", text)
    return Symbol(lib_id, text)


def _box(ref: str, pads: list) -> Symbol:
    """A plain rectangle with one pin for every pad."""
    half = (len(pads) + 1) // 2
    height = _snap((half + 1) * 2.54)
    pins = []
    for i, pad in enumerate(pads):
        left = i < half
        y = _snap((half - 1) * 2.54 / 2 - (i if left else i - half) * 2.54)
        pins.append('(pin passive line (at %s %s %d) (length 2.54) (name "~") (number %s))'
                    % (-7.62 if left else 7.62, y, 0 if left else 180, _q(pad)))
    lib_id = "grafit:" + ref
    text = ('(symbol %s (in_bom yes) (on_board yes)\n  (symbol "%s_0_1" (rectangle (start -5.08 %s) (end 5.08 %s) '
            '(stroke (width 0.254) (type default)) (fill (type background))))\n  (symbol "%s_1_1"\n    %s))'
            % (_q(lib_id), ref, height / 2, -height / 2, ref, "\n    ".join(pins)))
    return Symbol(lib_id, text)


def _choose(comp: dict, wired: set, lib) -> Symbol:
    def exact(library, name):
        entry = next((e for e in lib.entries if e[0] == name and e[1].stem == library), None)
        return _from_library(lib, entry) if entry else None

    candidates = []
    if lib:
        info = kicad_symbols.known(comp, lib)
        if info:
            candidates.append(lambda: exact(info["library"], info["name"]))
        footprint = comp["footprint"].partition(":")
        for prefix, name in PASSIVES.items():
            if footprint[0].startswith(prefix) and wired <= {"1", "2"}:
                candidates.append(lambda n=name: exact("Device", n))
        row = re.search(r"Pin(?:Header|Socket)_1x(\d+)", footprint[2])
        if row:
            candidates.append(lambda: exact("Connector_Generic", "Conn_01x%02d" % int(row.group(1))))
    for make in candidates:
        found = make()
        if found and found.pads() and wired <= found.pads():
            return found
    pads = sorted(comp.get("pads") or wired or {"1"}, key=lambda p: (not p.isdigit(), int(p) if p.isdigit() else 0, p))
    return _box(comp["ref"], pads)


def _label(net: str, x: float, y: float, angle: int, key: str) -> str:
    # a pin that points right (0) ends on the left of the body, so its label reads to the left, and so on
    turn, side = {0: (180, "right"), 180: (0, "left"), 90: (270, "right"), 270: (90, "left")}.get(angle, (0, "left"))
    return ('  (global_label %s (shape passive) (at %s %s %d) (fields_autoplaced)\n'
            '    (effects (font (size 1.27 1.27)) (justify %s)) (uuid %s))' % (_q(net), x, y, turn, side, _id(key)))


def _instance(project, lib_id, ref, value, footprint, x, y, top, unit) -> str:
    """`top` is how far above the part its labels reach; the reference and value go above that."""
    def prop(name, text, dy, hidden=False):
        return '    (property "%s" %s (at %s %s 0) (effects (font (size 1.27 1.27))%s))' % (
            name, _q(text), x, _snap(y + dy), " hide" if hidden else "")
    return "\n".join([
        '  (symbol (lib_id %s) (at %s %s 0) (unit %d) (in_bom yes) (on_board yes) (dnp no) (uuid %s)' %
        (_q(lib_id), x, y, unit, _id(project, ref, unit)),
        prop("Reference", ref, top - 3.81), prop("Value", value or "~", top - 1.27),
        prop("Footprint", footprint, 0, True),
        '    (instances (project %s (path "/%s" (reference %s) (unit %d)))))' %
        (_q(project), _id(project), _q(ref), unit)])


def schematic(design: dict, name: str, dirs: list | None = None, no_connect=()) -> str:
    """The text of the .kicad_sch file of a design that passed check()."""
    dirs = kicad_symbols.symbol_dirs() if dirs is None else dirs
    lib = kicad_symbols.library(dirs) if dirs else None
    nets = {(ref, pin): net for net, nodes in design["nets"].items() for ref, pin in nodes}
    free = {str(x) for x in no_connect}
    used_symbols, items = {}, []
    parts = []                      # (reference, value, footprint, lib_id, unit, {pad: position}, part)
    natural = lambda ref: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", ref)]
    groups = {ref: comp.get("group", "") for ref, comp in design["components"].items()}
    # parts of one ready-made block stay together, on a row of their own
    for ref in sorted(design["components"], key=lambda r: (groups[r], natural(r))):
        comp = design["components"][ref]
        symbol = _choose(comp, {p for r, p in nets if r == ref}, lib)
        used_symbols[symbol.lib_id] = symbol.text
        for unit, pins in symbol.placed_units():
            parts.append((ref, comp["value"], comp["footprint"], symbol.lib_id, unit, pins, comp))

    # nets that take power from a connector need to be told so, or ERC calls every supply pin undriven
    flag = None
    if lib:
        entry = next((e for e in lib.entries if e[0] == "PWR_FLAG" and e[1].stem == "power"), None)
        flag = _from_library(lib, entry) if entry else None
    if flag:
        kinds = {}
        for ref, comp in design["components"].items():
            info = kicad_symbols.known(comp, lib)
            for (r, pin), net in nets.items():
                if r == ref and info and pin in info["pins"]:
                    kinds.setdefault(net, set()).add(info["pins"][pin][1])
        supplied = sorted(net for net, found in kinds.items() if "power_in" in found and "power_out" not in found
                          and any(r.startswith(("J", "P", "BT")) for r, _p in design["nets"][net]))
        for i, net in enumerate(supplied, 1):
            used_symbols[flag.lib_id] = flag.text
            ref = "#FLG%02d" % i
            nets[ref, "1"] = net
            parts.append((ref, "PWR_FLAG", "", flag.lib_id, 1, flag.units.get(0) or flag.units.get(1), None))

    x = y = 25.4
    row_height = width = 0.0
    group = None
    for ref, value, footprint, lib_id, unit, pins, comp in parts:
        label = max([len(nets.get((ref, p), "")) for p in pins] + [0]) * GRID + 5.08
        xs, ys = [p[0] for p in pins.values()] or [0], [p[1] for p in pins.values()] or [0]
        left, right = min(xs + [-5.08]) - label, max(xs + [5.08]) + label
        top, bottom = -max(ys + [5.08]), -min(ys + [-5.08])           # on the sheet y grows downwards
        above = label if any(p[2] == 270 for p in pins.values()) else 0
        below = label if any(p[2] == 90 for p in pins.values()) else 0
        if x > 25.4 and (x + right - left > PAGE_WIDTH or (group is not None and groups.get(ref, "#") != group)):
            x, y, row_height = 25.4, y + row_height + 7.62, 0.0
        group = groups.get(ref, "#")
        cx, cy = _snap(x - left), _snap(y - top + above + 6.35)
        items.append(_instance(name, lib_id, ref, value, footprint, cx, cy, top - above, unit))
        done = set()
        for pad, (px, py, angle) in sorted(pins.items()):
            sx, sy = _snap(cx + px), _snap(cy - py)
            net = nets.get((ref, pad))
            if net is not None and (sx, sy, net) not in done:       # stacked pins share one label
                done.add((sx, sy, net))
                items.append(_label(net, sx, sy, angle, "%s/%s/%s/%d" % (name, ref, pad, unit)))
            elif net is None and "%s.%s" % (ref, pad) in free:
                items.append("  (no_connect (at %s %s) (uuid %s))" % (sx, sy, _id(name, ref, pad, unit, "nc")))
        x += right - left + 7.62
        width = max(width, x)
        row_height = max(row_height, bottom - top + above + below + 6.35)

    paper = (_snap(max(width + 25.4, 210)), _snap(max(y + row_height + 40, 148)))
    return "\n".join([
        "(kicad_sch (version 20230121) (generator %s)" % GENERATOR,
        "  (uuid %s)" % _id(name),
        '  (paper "User" %s %s)' % paper,
        "  (title_block (title %s))" % _q(design.get("title") or name),
        "  (lib_symbols\n%s\n  )" % "\n".join(used_symbols.values()),
        *items,
        '  (sheet_instances (path "/" (page "1")))',
        ")"]) + "\n"


def ours(text: str) -> bool:
    """True while nobody has saved the file in KiCad (which would then be their work, not to be replaced)."""
    return "(generator %s)" % GENERATOR in text[:200]
