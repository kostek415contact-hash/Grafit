"""Draft board for a checked design: parts placed in rows and tracks routed on two layers.

This file is run by the Python that ships with KiCad's "pcbnew" module (usually /usr/bin/python3),
so it imports nothing from Grafit. Input: JSON on stdin. Output: the .kicad_pcb and one JSON line.
Placement and routing are plain Python; only load()/save() touch pcbnew.
"""
import heapq
import json
import math
import sys

PITCH = 0.2                      # routing grid, mm
TRACK, CLEARANCE = 0.25, 0.2
VIA, DRILL = 0.6, 0.3
EDGE = 0.6                       # copper to board edge
VIA_COST, TURN_COST = 12.0, 0.2
MAX_CELLS = 400_000
STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))


# ---------- placement
def order(refs: list, nets: dict) -> list:
    """Connectors first, then whatever is most connected to what is already placed."""
    links = {r: {} for r in refs}
    for nodes in nets.values():
        members = {r for r, _ in nodes}
        weight = 1.0 / max(1, len(members) - 1)          # a ground net says little about who sits next to whom
        for a in members:
            for b in members - {a}:
                links[a][b] = links[a].get(b, 0) + weight
    left, done = list(refs), []
    while left:
        best = max(left, key=lambda r: (sum(links[r].get(d, 0) for d in done),
                                        r[0] in "JP" and not done, sum(links[r].values())))
        left.remove(best)
        done.append(best)
    return done


def place(sizes: dict, sequence: list, gap: float) -> tuple:
    """Rows of parts, roughly 3:2. sizes: ref -> (width, height). Returns (centres, board width, height)."""
    area = sum((w + gap) * (h + gap) for w, h in sizes.values())
    limit = max(math.sqrt(area * 1.6), max(w for w, _ in sizes.values()) + gap)
    rows, row, used = [], [], 0.0
    for ref in sequence:
        w = sizes[ref][0]
        if row and used + gap + w > limit:
            rows.append(row)
            row, used = [], 0.0
        used += (gap if row else 0) + w
        row.append(ref)
    rows.append(row)
    margin = 2.0
    widths = [sum(sizes[r][0] for r in row) + gap * (len(row) - 1) for row in rows]
    board_w = max(widths) + 2 * margin
    centres, y = {}, margin
    for i, row in enumerate(rows):
        height = max(sizes[r][1] for r in row)
        x = (board_w - widths[i]) / 2
        for ref in row if i % 2 == 0 else reversed(row):          # snake: neighbours stay neighbours
            centres[ref] = (x + sizes[ref][0] / 2, y + height / 2)
            x += sizes[ref][0] + gap
        y += height + gap
    return centres, board_w, y - gap + margin


# ---------- routing
class Grid:
    def __init__(self, width: float, height: float):
        self.nx, self.ny = int(width / PITCH) + 1, int(height / PITCH) + 1
        self.w, self.h = width, height

    def cells(self, box: tuple, radius: float):
        """Cells closer than radius to the rectangle (x1, y1, x2, y2)."""
        x1, y1, x2, y2 = box
        for i in range(max(0, int((x1 - radius) / PITCH)), min(self.nx, int((x2 + radius) / PITCH) + 2)):
            x = i * PITCH
            dx = max(x1 - x, 0, x - x2)
            for j in range(max(0, int((y1 - radius) / PITCH)), min(self.ny, int((y2 + radius) / PITCH) + 2)):
                y = j * PITCH
                if math.hypot(dx, max(y1 - y, 0, y - y2)) < radius:
                    yield i, j

    def near_line(self, a: tuple, b: tuple, radius: float):
        ax, ay, bx, by = a[0] * PITCH, a[1] * PITCH, b[0] * PITCH, b[1] * PITCH
        vx, vy = bx - ax, by - ay
        length = vx * vx + vy * vy
        for i, j in self.cells((min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)), radius):
            px, py = i * PITCH - ax, j * PITCH - ay
            t = 0 if not length else max(0, min(1, (px * vx + py * vy) / length))
            if math.hypot(px - t * vx, py - t * vy) < radius:
                yield i, j


def _blocked(grid: Grid, pads: list, done: list, net: str) -> tuple:
    """(cells a track of this net may not use, cells where it may not put a via)."""
    track, via = set(), set()
    edge = EDGE + TRACK / 2
    for i in range(grid.nx):
        for j in range(grid.ny):
            x, y = i * PITCH, j * PITCH
            if x < edge or y < edge or x > grid.w - edge or y > grid.h - edge:
                track.add((i, j, 0))
                track.add((i, j, 1))
                via.add((i, j))
    slack = 0.05                                            # a diagonal cuts a little closer than its cells
    for p in pads:
        foreign = p["net"] != net or not net
        if foreign:
            for i, j in grid.cells(p["box"], TRACK / 2 + CLEARANCE + slack):
                for layer in p["layers"]:
                    track.add((i, j, layer))
        via.update(grid.cells(p["box"], VIA / 2 + (CLEARANCE if foreign else 0.05) + slack))
    for other, segments, vias in done:
        if other == net:
            continue
        for a, b, layer in segments:
            track.update((i, j, layer) for i, j in grid.near_line(a, b, TRACK + CLEARANCE + slack))
            via.update(grid.near_line(a, b, VIA / 2 + TRACK / 2 + CLEARANCE + slack))
        for c in vias:
            for i, j in grid.near_line(c, c, VIA / 2 + TRACK / 2 + CLEARANCE + slack):
                track.add((i, j, 0))
                track.add((i, j, 1))
            via.update(grid.near_line(c, c, VIA + CLEARANCE + slack))
    return track, via


def _spots(grid: Grid, pad: dict) -> set:
    x1, y1, x2, y2 = pad["box"]
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    hx, hy = max(0, (x2 - x1) / 4), max(0, (y2 - y1) / 4)
    found = {(i, j) for i, j in grid.cells((cx - hx, cy - hy, cx + hx, cy + hy), 0.001)}
    found.add((round(cx / PITCH), round(cy / PITCH)))
    return {(i, j, layer) for i, j in found for layer in pad["layers"]}


def _search(grid: Grid, starts: set, goals: set, track: set, via: set):
    """Cheapest path from any start to any goal: list of (i, j, layer), or None."""
    best = {s: 0.0 for s in starts}
    came, heap = {}, [(0.0, s, None) for s in sorted(starts)]
    while heap:
        cost, cell, heading = heapq.heappop(heap)
        if cost > best[cell]:
            continue
        if cell in goals:
            path = [cell]
            while path[-1] in came:
                path.append(came[path[-1]])
            return path[::-1]
        i, j, layer = cell
        moves = []
        for di, dj in STEPS:
            a, b = i + di, j + dj
            if 0 <= a < grid.nx and 0 <= b < grid.ny:
                step = (1.414 if di and dj else 1.0) + (TURN_COST if heading not in (None, (di, dj)) else 0)
                moves.append(((a, b, layer), step, (di, dj)))
        if (i, j) not in via:
            moves.append(((i, j, 1 - layer), VIA_COST, None))
        for nxt, step, direction in moves:
            total = cost + step
            if nxt not in track and total < best.get(nxt, 1e18):
                best[nxt] = total
                came[nxt] = cell
                heapq.heappush(heap, (total, nxt, direction))
    return None


def _segments(path: list) -> tuple:
    """Straight pieces and vias of one path."""
    segments, vias, start = [], [], 0
    for k in range(1, len(path)):
        a, b = path[k - 1], path[k]
        turn = k + 1 == len(path) or path[k + 1][2] != b[2] or \
            (path[k + 1][0] - b[0], path[k + 1][1] - b[1]) != (b[0] - a[0], b[1] - a[1])
        if a[2] != b[2]:
            vias.append(a[:2])
            start = k
        elif turn:
            segments.append((path[start][:2], b[:2], b[2]))
            start = k
    return segments, vias


def route_net(grid: Grid, pads: list, done: list, net: str):
    """(segments, vias, stubs) joining every pad of the net, or None."""
    mine = [p for p in pads if p["net"] == net]
    if len(mine) < 2:
        return [], [], []
    track, via = _blocked(grid, pads, done, net)
    tree = _spots(grid, mine[0])
    centre = lambda p: ((p["box"][0] + p["box"][2]) / 2, (p["box"][1] + p["box"][3]) / 2)
    waiting = sorted(mine[1:], key=lambda p: math.dist(centre(p), centre(mine[0])))
    segments, vias, stubs = [], [], []
    for pad in waiting:
        path = _search(grid, tree, _spots(grid, pad), track, via)
        if path is None:
            return None
        s, v = _segments(path)
        segments += s
        vias += v
        tree.update(path)
        tree.update(_spots(grid, pad))
        for end in (path[0], path[-1]):                    # from the last grid point to the middle of a pad
            for p in mine:
                if end in _spots(grid, p):
                    stubs.append((end[:2], centre(p), end[2]))
    return segments, vias, stubs


def route(width: float, height: float, pads: list, nets: list) -> tuple:
    """(routed: [(net, segments, vias, stubs)], names of nets left unrouted)."""
    grid = Grid(width, height)
    if grid.nx * grid.ny > MAX_CELLS:
        return [], list(nets)

    def span(net):
        xs = [p["box"][0] for p in pads if p["net"] == net]
        ys = [p["box"][1] for p in pads if p["net"] == net]
        return (max(xs) - min(xs)) + (max(ys) - min(ys)) if xs else 0
    queue = sorted(nets, key=lambda n: (n.upper().endswith("GND"), span(n)))
    best = None
    for _attempt in range(6):
        done, out, failed = [], [], []
        for net in queue:
            found = route_net(grid, pads, done, net)
            if found is None:
                failed.append(net)
                continue
            done.append((net, found[0], found[1]))
            out.append((net,) + found)
        if best is None or len(failed) < len(best[1]):
            best = (out, failed)
        if not failed:
            break
        queue = failed + [n for n in queue if n not in failed]      # the ones that did not fit go first
    return best


# ---------- KiCad
def build(job: dict, target: str) -> dict:
    import pcbnew
    from pathlib import Path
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
    shapes = {ref: outline(fp) for ref, fp in parts.items()}
    sizes = {ref: (s[2] - s[0], s[3] - s[1]) for ref, s in shapes.items()}
    sequence = order(list(parts), nets)
    wired = [n for n, nodes in nets.items() if len(nodes) > 1]
    origin = (100.0, 80.0)                                # somewhere in the middle of KiCad's sheet

    def arrange(gap):
        centres, width, height = place(sizes, sequence, gap)
        for ref, fp in parts.items():
            s, (cx, cy) = shapes[ref], centres[ref]        # measured at (0, 0): the origin is rarely the middle
            fp.SetPosition(point(origin[0] + cx - (s[0] + s[2]) / 2, origin[1] + cy - (s[1] + s[3]) / 2))
        return width, height
    by_node = {node: name for name, nodes in nets.items() for node in nodes}
    result = None
    for gap in (2.0, 3.5, 6.0):                            # roomier rows when something does not fit
        width, height = arrange(gap)
        pads = []
        for ref, fp in parts.items():
            for pad in fp.Pads():
                b = box(pad)
                layers = [n for n, layer in ((0, pcbnew.F_Cu), (1, pcbnew.B_Cu)) if pad.IsOnLayer(layer)]
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    layers = [0, 1]
                if layers:
                    pads.append({"net": by_node.get((ref, pad.GetNumber()), ""), "layers": layers,
                                 "box": (b[0] - origin[0], b[1] - origin[1], b[2] - origin[0], b[3] - origin[1])})
        routed, failed = route(width, height, pads, wired) if job.get("route", True) else ([], wired)
        if result is None or len(failed) < len(result[1]):
            result = (routed, failed, gap)
        if not failed or not job.get("route", True):
            break
    routed, failed, gap = result
    width, height = arrange(gap)

    board = pcbnew.BOARD()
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
    tracks = 0
    for name, segments, vias, stubs in routed:
        pieces = [((a[0] * PITCH, a[1] * PITCH), (b[0] * PITCH, b[1] * PITCH), layer) for a, b, layer in segments]
        pieces += [((a[0] * PITCH, a[1] * PITCH), c, layer) for a, c, layer in stubs]
        for a, b, layer in pieces:
            if math.dist(a, b) < 0.001:
                continue
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(at(*a))
            t.SetEnd(at(*b))
            t.SetWidth(int(mm(TRACK)))
            t.SetLayer(pcbnew.B_Cu if layer else pcbnew.F_Cu)
            t.SetNet(infos[name])
            board.Add(t)
            tracks += 1
        for v in vias:
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(at(v[0] * PITCH, v[1] * PITCH))
            via.SetDrill(int(mm(DRILL)))
            via.SetWidth(int(mm(VIA)))
            via.SetNet(infos[name])
            board.Add(via)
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
    return {"unrouted": failed, "tracks": tracks, "size": [round(width, 1), round(height, 1)]}


if __name__ == "__main__":
    print(json.dumps(build(json.load(sys.stdin), sys.argv[1])))
