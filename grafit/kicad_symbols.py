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
        return [e for *_, e in sorted(scored, key=lambda s: s[:3])[:limit]]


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
    lines.append("Pins (number name type):")
    lines += ["%s %s %s" % (p, info["pins"][p][0] or "-", info["pins"][p][1]) for p in order[:200]]
    others = [e[0] for e in found[1:8]]
    if others:
        lines.append("Other matches: " + ", ".join(others))
    return "\n".join(lines)


def check_pins(comp: dict, used: dict, lib: Library) -> list:
    """Power pins of a known part that are not wired, or a footprint of the wrong size. Only speaks when
    the value names a symbol closely enough to be sure."""
    value = norm(comp["value"])
    if len(value) < 5 or not re.search(r"\d", value) or not re.search(r"[a-z]", value):
        return []
    found = [e for e in lib.find(comp["value"], 3)
             if norm(e[0]) == value or (len(norm(e[0])) >= 5 and value.startswith(norm(e[0])))
             or (norm(e[0]).startswith(value) and len(norm(e[0])) - len(value) <= 3)
             or ("x" in e[0] and re.match(norm(e[0]).replace("x", "."), value))
             or re.match(r"(?:cd|hef|hcf|mc1)%s" % norm(e[0]), value) and norm(e[0]).isdigit()]
    if not found:
        return []
    info = lib.info(found[0])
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
