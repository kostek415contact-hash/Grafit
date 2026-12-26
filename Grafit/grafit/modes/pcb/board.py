"""Draft board for a checked design: parts placed in rows and tracks routed on two layers.

This file is run by the Python that ships with KiCad's "pcbnew" module (usually /usr/bin/python3),
so it imports nothing from Grafit. Input: JSON on stdin. Output: the .kicad_pcb and one JSON line.
Placement and routing are plain Python (boardlib/); only build() here touches pcbnew.
"""
import json
import math
import sys
import time
from pathlib import Path

if __package__:
    from .boardlib import geometry, placing, router, rules
else:                            # run as a script by KiCad's Python (-I leaves this folder off the path)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from boardlib import geometry, placing, router, rules


# ---------- KiCad
def build(job: dict, target: str) -> dict:
    import pcbnew
    mm = pcbnew.FromMM
    point = lambda x, y: pcbnew.VECTOR2I(int(mm(x)), int(mm(y)))
    nets = {name: [tuple(n) for n in nodes] for name, nodes in job["nets"].items()}
    parts = {}
    for ref, c in job["components"].items():
        lib, _, name = c["footprint"].partition(":")
        folder = next((Path(d) / (lib + ".pretty") for d in job["dirs"]
                       if (Path(d) / (lib + ".pretty") / (name + ".kicad_mod")).is_file()), None)
        fp = pcbnew.FootprintLoad(str(folder), name) if folder else None
        if fp is None:
            raise ValueError("footprint not found: " + c["footprint"])
        fp.SetFPID(pcbnew.LIB_ID(lib, name))            # KiCad and the 3D view know which part it is
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.Value().SetVisible(False)                      # values would cover each other; they are in bom.csv
        parts[ref] = fp

    def box(item):
        b = item.GetBoundingBox()
        return tuple(pcbnew.ToMM(v) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()))

    def outline(fp):
        try:
            b = fp.GetBoundingBox(False, False)
        except TypeError:
            b = fp.GetBoundingBox(False)
        return tuple(pcbnew.ToMM(v) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()))
    fine = rules.fine_pitch([[(p.GetNumber(), pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y))
                        for p in fp.Pads() if p.GetNumber()] for fp in parts.values()])
    if fine:
        rules.use_fine_rules()

    def rule_areas(fp):
        """Places a footprint keeps free of tracks (the antenna of a radio module)."""
        try:
            return [box(z) for z in fp.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowTracks()]
        except AttributeError:
            return []

    def whole(fp):
        boxes = [outline(fp)] + rule_areas(fp)
        return (min(b[0] for b in boxes), min(b[1] for b in boxes),
                max(b[2] for b in boxes), max(b[3] for b in boxes))
    terminals = [ref for ref, c in job["components"].items() if "TerminalBlock" in c["footprint"]]
    sequence = placing.order(list(parts), nets)
    bands = placing.screw_bands(terminals, {}, nets, sequence) if len(terminals) >= 2 else None
    if bands:                          # wire entries face outwards, relay contacts face their terminals
        for ref in bands[0]:
            parts[ref].SetOrientationDegrees(180)
        outer = {n for n, nodes in nets.items() if any(r in terminals for r, _ in nodes)}
        for band, up in ((bands[1], -1), (bands[3], 1)):    # KiCad's y grows downwards
            for ref in band:
                switched = {p for n in outer for r, p in nets[n] if r == ref}

                def towards(angle, fp=parts[ref]):
                    fp.SetOrientationDegrees(angle)
                    pads = [(p.GetNumber(), p.GetPosition().y) for p in fp.Pads()]
                    near = [y for n, y in pads if n in switched]
                    return up * (sum(near) / len(near) - sum(y for _, y in pads) / len(pads)) if near else 0
                parts[ref].SetOrientationDegrees(max((0, 90, 180, 270), key=towards))
    shapes = {ref: whole(fp) for ref, fp in parts.items()}
    sizes = {ref: (s[2] - s[0], s[3] - s[1]) for ref, s in shapes.items()}
    wired = [n for n, nodes in nets.items() if len(nodes) > 1]
    origin = (100.0, 80.0)                                # somewhere in the middle of KiCad's sheet

    def arrange(gap):
        centres, width, height = placing.place_bands(sizes, bands, gap) if bands else placing.place(sizes, sequence, gap)
        for ref, fp in parts.items():
            s, (cx, cy) = shapes[ref], centres[ref]        # measured at (0, 0): the origin is rarely the middle
            x, y = cx - (s[0] + s[2]) / 2, cy - (s[1] + s[3]) / 2
            if fine:                                       # so that the pads fall on the grid
                x, y = round(x / rules.PITCH) * rules.PITCH, round(y / rules.PITCH) * rules.PITCH
            fp.SetPosition(point(origin[0] + x, origin[1] + y))
        return width, height
    by_node = {node: name for name, nodes in nets.items() for node in nodes}
    local = lambda b: (b[0] - origin[0], b[1] - origin[1], b[2] - origin[0], b[3] - origin[1])

    # Some footprints draw one piece of copper as two pads (USB-C: A1 and B12 are the same spot). When only
    # one of them is in a net, the other one is too; on its own it would fence its twin in.
    for ref, fp in parts.items():
        spots = {}
        for pad in fp.Pads():
            at_ = pad.GetPosition()
            spots.setdefault((at_.x, at_.y), []).append(pad.GetNumber())
        for numbers in spots.values():
            net = next((by_node[ref, n] for n in numbers if (ref, n) in by_node), None)
            if net:
                for n in numbers:
                    by_node.setdefault((ref, n), net)

    def areas_of():
        return [local(b) for fp in parts.values() for b in rule_areas(fp)]

    def pads_of():
        pads = []
        for ref, fp in parts.items():
            for pad in fp.Pads():
                b = box(pad)
                layers = [n for n, layer in ((0, pcbnew.F_Cu), (1, pcbnew.B_Cu)) if pad.IsOnLayer(layer)]
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    layers = [0, 1]
                    b = (b[0] - 0.1, b[1] - 0.1, b[2] + 0.1, b[3] + 0.1)     # holes want 0.25 mm, not 0.2
                if layers:
                    pads.append({"net": by_node.get((ref, pad.GetNumber()), ""), "layers": layers, "box": local(b)})
        return pads
    result = None
    until = time.monotonic() + rules.BUDGET
    for gap in ((5.0, 7.0) if fine else (2.0, 3.5, 6.0)):   # roomier rows when something does not fit
        width, height = arrange(gap)
        pads, keepouts = pads_of(), areas_of()
        routed, failed = router.route(width, height, pads, wired, keepouts, until) if job.get("route", True) \
            else ([], wired)
        if result is None or len(failed) < len(result[1]):
            result = (routed, failed, gap)
        if not failed or not job.get("route", True) or time.monotonic() > until:
            break
    routed, failed, gap = result
    width, height = arrange(gap)

    board = pcbnew.BOARD()
    board.GetDesignSettings().m_MinThroughDrill = mm(0.2)      # thermal vias under modules are this small
    infos = {}
    for name in nets:
        infos[name] = pcbnew.NETINFO_ITEM(board, name)
        board.Add(infos[name])
    for ref, fp in parts.items():
        board.Add(fp)
        for pad in fp.Pads():
            name = by_node.get((ref, pad.GetNumber()))
            if name:
                pad.SetNet(infos[name])
    at = lambda x, y: point(origin[0] + x, origin[1] + y)
    wanted = {n: rules.POWER_WIDTH for n in nets if rules.POWER.match(n)}
    wanted.update({n: rules.LOAD_WIDTH for n, nodes in nets.items() if any(r in terminals for r, _ in nodes)})
    flat, holes = [], []
    for name, segments, vias, stubs in routed:
        pieces = [((a[0] * rules.PITCH, a[1] * rules.PITCH), (b[0] * rules.PITCH, b[1] * rules.PITCH), layer) for a, b, layer in segments]
        pieces += [((a[0] * rules.PITCH, a[1] * rules.PITCH), c, layer) for a, c, layer in stubs]
        flat += [(name, a, b, layer) for a, b, layer in pieces if math.dist(a, b) >= 0.001]
        holes += [(name, v[0] * rules.PITCH, v[1] * rules.PITCH) for v in vias]
        for v in vias:
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(at(v[0] * rules.PITCH, v[1] * rules.PITCH))
            via.SetDrill(int(mm(rules.DRILL)))
            via.SetWidth(int(mm(rules.VIA)))
            via.SetNet(infos[name])
            board.Add(via)
    drawn = geometry.widen(flat, holes, pads_of(), areas_of(), width, height, wanted)
    for name, a, b, layer, w in drawn:
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(at(*a))
        t.SetEnd(at(*b))
        t.SetWidth(int(mm(w)))
        t.SetLayer(pcbnew.B_Cu if layer else pcbnew.F_Cu)
        t.SetNet(infos[name])
        board.Add(t)
    tracks = len(flat)
    thin = sorted({p[0] for p in drawn if wanted.get(p[0]) == rules.LOAD_WIDTH and p[4] < 1.0})
    corners = ((0, 0), (width, 0), (width, height), (0, height))
    for a, b in zip(corners, corners[1:] + corners[:1]):          # four lines: the same in every KiCad version
        edge = pcbnew.PCB_SHAPE(board)
        edge.SetShape(pcbnew.SHAPE_T_SEGMENT)
        edge.SetStart(at(*a))
        edge.SetEnd(at(*b))
        edge.SetLayer(pcbnew.Edge_Cuts)
        edge.SetWidth(int(mm(0.1)))
        board.Add(edge)
    pcbnew.SaveBoard(target, board)
    return {"unrouted": failed, "tracks": tracks, "size": [round(width, 1), round(height, 1)], "thin": thin}
if __name__ == "__main__":
    print(json.dumps(build(json.load(sys.stdin), sys.argv[1])))
