"""Ready-made circuit blocks (blocks.json): wired once and tested, so the model does not wire them again.

A design lists them as {"type": "usb_c", "nets": {"DP": "USB_DP"}}: ports are joined to the named nets
(their own names by default), parts get the next free references."""
import json
import re
from functools import lru_cache
from pathlib import Path

FILE = Path(__file__).with_name("blocks.json")
MAX_BLOCKS = 32


@lru_cache(maxsize=1)
def library() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8"))


def catalogue() -> str:
    """One line for each block, for the model."""
    return "\n".join("- %s (ports %s): %s" % (name, ", ".join(b["ports"]), b["about"])
                     for name, b in library().items())


def _twice(own: list, every: list) -> list:
    """Chips and USB sockets written by hand although a block of the design already brings them."""
    plain = lambda text: re.sub(r"[^a-z0-9]", "", str(text).lower())
    brought = {}
    for c in every:
        if isinstance(c, dict) and c.get("group") and (str(c.get("ref", "")).startswith("U")
                                                       or "USB_C_Receptacle" in str(c.get("footprint", ""))):
            key = "usbc" if "USB_C_Receptacle" in str(c.get("footprint", "")) else plain(c.get("value"))
            brought[key] = (c["ref"], str(c.get("group", "")).rstrip("0123456789"))
    errors = []
    for c in own:
        if not isinstance(c, dict) or c.get("group"):
            continue
        key = "usbc" if "USB_C_Receptacle" in str(c.get("footprint", "")) else plain(c.get("value"))
        if key in brought:
            errors.append("%s is the part that block %s already contains (as %s): remove %s from 'components' and "
                          "its pins from 'nets'." % (c.get("ref"), brought[key][1], brought[key][0], c.get("ref")))
    return errors


def fixable(errors: list, design) -> list:
    """The ERC errors the model can do something about: not the ones that only name parts of ready-made blocks."""
    if not isinstance(design, dict):
        return errors
    full, _ = expand(dict({"components": [], "nets": {}}, **design))
    ready = {c.get("ref") for c in full.get("components") or [] if isinstance(c, dict) and c.get("group")}

    def own(message):
        refs = re.findall(r"Symbol (#?[A-Z]+\d+)", message)
        return not refs or not set(refs) <= ready
    return [m for m in errors if own(m)]


def expand(design: dict) -> tuple:
    """(design with the blocks turned into components and nets, errors)."""
    wanted = design.get("blocks") if isinstance(design, dict) else None
    if not wanted:
        return design, []
    if not isinstance(wanted, list) or len(wanted) > MAX_BLOCKS:
        return design, ["'blocks' must be a list of at most %d blocks." % MAX_BLOCKS]
    if not isinstance(design.get("components", []), list) or not isinstance(design.get("nets", {}), dict):
        return design, []                              # check() reports these
    comps = list(design.get("components", []))
    nets = {k: list(v) if isinstance(v, list) else v for k, v in design.get("nets", {}).items()}
    no_connect = list(design.get("no_connect") or [])
    taken = {str(c.get("ref", "")) for c in comps if isinstance(c, dict)}
    errors, count = [], {}

    def next_ref(local):
        prefix, n = re.match(r"[A-Za-z]+", local).group(0), 1
        while prefix + str(n) in taken:
            n += 1
        taken.add(prefix + str(n))
        return prefix + str(n)

    for item in wanted:
        kind = str(item.get("type", "")) if isinstance(item, dict) else ""
        block = library().get(kind)
        if not block:
            errors.append("Unknown block %r. Blocks: %s." % (kind or item, ", ".join(library())))
            continue
        joined = item.get("nets") or {}
        if not isinstance(joined, dict) or set(joined) - set(block["ports"]):
            errors.append("Block %s: 'nets' maps its ports (%s) to net names." % (kind, ", ".join(block["ports"])))
            continue
        count[kind] = count.get(kind, 0) + 1
        refs = {c["ref"]: next_ref(c["ref"]) for c in block["components"]}

        def moved(node):
            ref, pin = node.split(".")
            return refs[ref] + "." + pin
        for c in block["components"]:
            comps.append(dict(c, ref=refs[c["ref"]], description="%s (block %s)" % (c["description"], kind),
                              group="%s%d" % (kind, count[kind])))
        for port, nodes in block["nets"].items():
            name = "%s%d_%s" % (kind, count[kind], port[1:]) if port.startswith("~") else str(joined.get(port, port))
            if not isinstance(nets.setdefault(name, []), list):
                continue
            nets[name] += [moved(n) for n in nodes]
        no_connect += [moved(n) for n in block.get("no_connect", [])]
    errors += _twice(design.get("components") or [], comps)
    return dict(design, components=comps, nets=nets, no_connect=no_connect), errors
