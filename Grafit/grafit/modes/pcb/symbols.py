"""Pinouts from the KiCad symbol libraries on this computer.

A model does not have to remember (or search the web for) which pin is which: it asks for the part by
name. The same data checks a finished design, so this works for any part KiCad knows.
"""
import glob
import os
import re
from pathlib import Path

_START = re.compile(r'^(?:  |\t)\(symbol "((?:[^"\\]|\\.)+)"', re.M)
_PIN = re.compile(r'\(pin\s+(\w+)\s+\w+(?:(?!\(pin\s).)*?\(name\s+"((?:[^"\\]|\\.)*)"(?:(?!\(pin\s).)*?'
                  r'\(number\s+"([^"]*)"', re.S)
_cache = {}


def symbol_dirs() -> list:
    cands = [os.environ.get("KICAD_SYMBOL_DIR", ""), "/usr/share/kicad/symbols", "/usr/local/share/kicad/symbols"]
    cands += glob.glob("/var/lib/flatpak/runtime/org.kicad.KiCad.Library.Symbols/*/stable/active/files/symbols")
    cands += glob.glob(os.path.expanduser(
        "~/.local/share/flatpak/runtime/org.kicad.KiCad.Library.Symbols/*/stable/active/files/symbols"))
    return [Path(c) for c in cands if c and os.path.isdir(c)]


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def _property(block: str, name: str) -> str:
    m = re.search(r'\(property "%s" "((?:[^"\\]|\\.)*)"' % name, block)
    return m.group(1) if m else ""


class Library:
    """Names and places of all symbols; a symbol is read from its file only when asked for."""

    def __init__(self, dirs: list):
        self.entries = []                                    # (name, file, start, end, footprint name)
        for d in dirs:
            for f in sorted(Path(d).rglob("*.kicad_sym")):
                try:
                    text = f.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                starts = list(_START.finditer(text))
                for k, m in enumerate(starts):
                    end = starts[k + 1].start() if k + 1 < len(starts) else len(text)
                    fp = re.search(r'\(property "Footprint" "[^":]*:([^"]+)"', text[m.start():end])
                    self.entries.append((m.group(1), f, m.start(), end, fp.group(1) if fp else ""))

    def block(self, entry) -> str:
        _name, f, start, end, _fp = entry
        return f.read_text(encoding="utf-8", errors="replace")[start:end]

    def info(self, entry) -> dict:
        """{"name", "library", "footprint", "description", "pins": {number: (name, type)}}."""
        block = own = self.block(entry)
        parent = re.search(r'\(extends "((?:[^"\\]|\\.)+)"', block)
        if parent:
            found = [e for e in self.entries if e[0] == parent.group(1) and e[1].parent == entry[1].parent]
            found.sort(key=lambda e: e[1] != entry[1])
            block = self.block(found[0]) if found else ""
        pins = {}
        for kind, name, number in _PIN.findall(block):
            pins.setdefault(number, ("" if name == "~" else name, kind))
        return {"name": entry[0], "library": entry[1].stem, "pins": pins,
                "footprint": _property(own, "Footprint") or _property(block, "Footprint"),
                "description": (_property(own, "Description") or _property(own, "ki_description")
                                or _property(block, "Description") or _property(block, "ki_description"))}

    def find(self, query: str, limit: int = 12) -> list:
        """Entries matching a part or footprint name, the best first."""
        query = str(query).split(":")[-1].strip()
        q = norm(query)
        if len(q) < 3:
            return []
        words = [w for w in re.split(r"[^a-z0-9]+", query.lower()) if w]
        scored = []
        for e in self.entries:
            n, fp = norm(e[0]), norm(e[4])
            if n == q:
                score = 0
            elif fp == q:
                score = 1
            elif len(n) >= 5 and q.startswith(n):            # "ATmega328P-PU" is the symbol "ATmega328P-P"
                score = 2
            elif n.startswith(q):                            # "NE555" -> "NE555P"
                score = 3
            elif q in n:
                score = 4
            elif len(words) > 1 and all(w in n for w in words):
                score = 5
            else:
                continue
            scored.append((score, -len(n) if score == 2 else len(n), e[0], e))
        if not scored:                                       # "x" in a name stands for any letter or digit
            scored = [(6, 0, e[0], e) for e in self.entries
                      if "x" in e[0] and len(norm(e[0])) >= 6 and re.match(norm(e[0]).replace("x", "."), q)]
        if not scored:                                       # "CD4017BE" is the symbol "4017"
            core = re.match(r"(?:cd|hef|hcf|mc1)(4\d{3})", q)
            if core:
                scored = [(7, 0, e[0], e) for e in self.entries if norm(e[0]) == core.group(1)]
        if not scored and (name := _connector(query)):       # "PinHeader_1x20" is the symbol "Conn_01x20"
            scored = [(8, 0, e[0], e) for e in self.entries if norm(e[0]).startswith(norm(name))]
        return [e for *_, e in sorted(scored, key=lambda s: (s[0], len(s[2]), s[2]))[:limit]] if scored and \
            scored[0][0] == 8 else [e for *_, e in sorted(scored, key=lambda s: s[:3])[:limit]]


def _connector(query: str) -> str:
    """The library's name for a plain header or socket described in words, else ""."""
    low = query.lower().replace("_", " ")
    if not re.search(r"header|socket|listwa|goldpin|connector|z[łl][ąa]cze|^conn\b", low):
        return ""
    if "isp" in low.split():
        return "AVR-ISP-6"
    if found := re.search(r"\b0?([12])\s*x\s*0?(\d{1,2})\b", low):
        rows, pins = found.group(1), int(found.group(2))
    elif found := re.search(r"\b(\d{1,2})\s*[- ]?pin|pin\D{0,12}?\b(\d{1,2})\b", low):
        rows, pins = "1", int(found.group(1) or found.group(2))
    else:
        return ""
    return "Conn_0%sx%02d" % (rows, pins) if pins else ""


def library(dirs: list | None = None) -> Library:
    dirs = symbol_dirs() if dirs is None else dirs
    key = tuple(map(str, dirs))
    if key not in _cache:
        _cache[key] = Library(dirs)
    return _cache[key]


def describe(part: str, dirs: list | None = None) -> str:
    """The answer for the model."""
    lib = library(dirs)
    found = lib.find(part)
    if not found:
        return ('No part "%s" in the KiCad libraries. Try a shorter or more general name (without package '
                "letters). If it is really not there, use the usual pinout, say in the description that it is "
                "unverified, and go on." % part)
    info = lib.info(found[0])
    order = sorted(info["pins"], key=lambda p: (not p.isdigit(), int(p) if p.isdigit() else 0, p))
    lines = ["%s (library %s)" % (info["name"], info["library"])]
    if info["description"]:
        lines.append(info["description"])
    if info["footprint"]:
        lines.append("Footprint: %s" % info["footprint"])
    if "SANYOU_SRD" in info["name"]:                 # the library leaves these pins unnamed
        lines.append("Coil: pins 2 and 5. Contacts: 1 common, 3 normally open, 4 normally closed (Form C only).")
    lines.append("Pins (number name type):")
    lines += ["%s %s %s" % (p, info["pins"][p][0] or "-", info["pins"][p][1]) for p in order[:200]]
    others = [e[0] for e in found[1:8]]
    if others:
        lines.append("Other matches: " + ", ".join(others))
    return "\n".join(lines)


def known(comp: dict, lib: Library) -> dict | None:
    """The symbol of a part, only when its value names one closely enough to be sure."""
    value = norm(comp["value"])
    if len(value) < 5 or not re.search(r"\d", value) or not re.search(r"[a-z]", value):
        return None
    for e in lib.find(comp["value"], 3):
        n = norm(e[0])
        if n == value or (len(n) >= 5 and value.startswith(n)) or (n.startswith(value) and len(n) - len(value) <= 3) \
                or ("x" in e[0] and re.match(n.replace("x", "."), value)) \
                or (n.isdigit() and re.match(r"(?:cd|hef|hcf|mc1)%s" % n, value)):
            return lib.info(e)
    return None


def _signals(name: str) -> set:
    """The names one pin answers to: "RXD0/GPIO3" is RXD0 and IO3."""
    name = re.sub(r"[~{}#]", "", name.upper())
    return {re.sub(r"^GPIO(?=\d)", "IO", part) for part in name.split("/") if part}


def _polarity(name: str) -> str:
    """"+" or "-" for one wire of a data pair (USB_D+, UD-, DP, DM), else ""."""
    found = re.search(r"D_?([+\-PMN])$", name.upper())
    return "" if not found else "+" if found.group(1) in "+P" else "-"


def check_names(comps: dict, nets: dict, lib: Library) -> list:
    """Wiring that contradicts the pin names of the parts: the net says one signal, the pin is another."""
    errors = []
    infos = {}
    for ref, comp in comps.items():
        info = known(comp, lib)
        pads = comp.get("pads")
        if info and info["pins"] and (pads is None or set(info["pins"]) <= set(pads)):
            infos[ref] = info
    for net, nodes in nets.items():
        wanted = _signals(net)
        here = {}
        for ref, pin in nodes:
            if ref in infos and pin in infos[ref]["pins"]:
                here.setdefault(ref, []).append((pin,) + tuple(infos[ref]["pins"][pin]))
        for ref, found in here.items():
            pins = infos[ref]["pins"]
            for pin, name, kind in found:
                if len(nodes) > 1 and (kind == "no_connect" or name.upper() == "NC"):
                    errors.append("Net %s uses %s pin %s, which is not connected inside the part (NC)."
                                  % (net, ref, pin))
                sign, other = _polarity(net), _polarity(name)
                if sign and other and sign != other:
                    errors.append("Net %s uses %s pin %s (%s): the + and - wires of the pair are swapped."
                                  % (net, ref, pin, name))
            if re.match(r"[ADP]?GND$|VSS$", net.upper()):
                # a ground pin of the part is left out while a signal pin sits on ground: numbers are off
                ground = [p for p, (name, _k) in pins.items() if _signals(name) & {"GND", "VSS", net.upper()}]
                used_here = {p for p, _n, _k in found}
                left = [p for p in ground if p not in used_here]
                odd = ["%s (%s)" % (p, name) for p, name, _k in found if p not in ground and name]
                if left and odd:
                    errors.append("Net %s uses %s pin %s, while its ground pin %s is left out. Call kicad_pins and "
                                  "fix the pin numbers." % (net, ref, ", ".join(odd[:4]), ", ".join(left[:4])))
                continue
            if re.match(r"V[A-Z]{0,4}\d*$|\+?\d+V\d*$", net.upper()):
                continue                                  # tying an input to a supply rail is normal
            if kind_is_power(found) or any(_signals(name) & wanted for _p, name, _k in found):
                continue
            right = [p for p, (name, _k) in pins.items() if _signals(name) & wanted]
            pin, name, _kind = found[0]
            # a UART wire is often named from the other end: "RXD" on a TXD pin is right
            crossed = {s.translate(str.maketrans("TR", "RT")) for s in wanted if re.match(r"[TR]XD?\d*$", s)}
            if right and name and not crossed & _signals(name):
                errors.append("Net %s uses %s pin %s, which is %s. The pin named %s is %s. Call kicad_pins and "
                              "fix every pin number of %s." % (net, ref, pin, name, net, " or ".join(sorted(right[:4], key=int) if all(x.isdigit() for x in right) else right[:4]), ref))
        for side in ("TX", "RX"):
            ends = [ref for ref, found in here.items()
                    if any(any(re.match(side + r"D?\d*$", s) for s in _signals(n)) for _p, n, _k in found)]
            if len(ends) > 1:
                errors.append("Net %s joins %s pins of %s: TX must go to RX." % (net, side, " and ".join(sorted(ends))))
    return errors


def kind_is_power(found: list) -> bool:
    return all(kind.startswith("power") for _p, _n, kind in found)


def check_pins(comp: dict, used: dict, lib: Library) -> list:
    """Power pins of a known part that are not wired, or a footprint of the wrong size. Only speaks when
    the value names a symbol closely enough to be sure."""
    info = known(comp, lib)
    if not info:
        return []
    pins, ref = info["pins"], comp["ref"]
    if not pins:
        return []
    pads = comp.get("pads")
    package = re.search(r"(?:DIP|SOIC|TSSOP|SSOP|SOP|LQFP|TQFP|QFN)-(\d+)", comp["footprint"])
    numbered = [p for p in pins if p.isdigit()]
    if package and numbered and len(numbered) == len(pins):
        have, want = int(package.group(1)), max(map(int, numbered))
        if have < want:
            return ["%s: %s (%s) has %d pins, but the footprint %s has %d. Use the right package."
                    % (ref, comp["value"], info["name"], want, comp["footprint"], have)]
    if pads is not None and not set(pins) <= set(pads):
        return []                                            # another package: pin numbers cannot be compared
    missing = ["pin %s (%s)" % (p, n or "power") for p, (n, kind) in pins.items()
               if kind == "power_in" and "%s.%s" % (ref, p) not in used]
    if missing:
        return ["%s (%s) power is not wired: %s. Every power pin must be in a net (call kicad_pins to check)."
                % (ref, comp["value"], ", ".join(missing[:12]))]
    return []


SCHEMA = {"type": "function", "function": {
    "name": "kicad_pins",
    "description": "Pin numbers and names of a part (IC, module, connector, transistor, relay...) from the KiCad "
                   "libraries on this computer. Use it instead of remembering or searching the web.",
    "parameters": {"type": "object", "properties": {"part": {"type": "string",
                   "description": "Part or footprint name, e.g. the value written in the design"}},
                   "required": ["part"]}}}
