"""Draft board for a checked design: parts placed in rows and tracks routed on two layers.

This file is run by the Python that ships with KiCad's "pcbnew" module (usually /usr/bin/python3),
so it imports nothing from Grafit. Input: JSON on stdin. Output: the .kicad_pcb and one JSON line.
Placement and routing are plain Python; only load()/save() touch pcbnew.
"""
import heapq
import json
import math
import re
import sys
import time

PITCH = 0.2                      # routing grid, mm
TRACK, CLEARANCE = 0.25, 0.2
VIA, DRILL = 0.6, 0.3
EDGE = 0.6                       # copper to board edge
VIA_COST, TURN_COST = 12.0, 0.2
SLACK = 0.05                     # a diagonal cuts a little closer than its cells
BUDGET = 150                     # seconds of routing; what is left then is for KiCad
MAX_CELLS = 400_000
POWER_WIDTH, LOAD_WIDTH = 1.0, 2.0          # supply nets; nets that reach a screw terminal
POWER = re.compile(r"(?i)^([+-]?\d+(v\d*|\.\d+v)|[ad]?gnd|v(cc|dd|in|bus|bat|out|ss|pp)\w*)$")
STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))


def fine_pitch(footprints: list) -> bool:
    """A chip with pads 0.5 mm apart? footprints: a list of [(number, x, y)] per part."""
    return any(na != nb and math.hypot(ax - bx, ay - by) < 0.6
               for pads in footprints for k, (na, ax, ay) in enumerate(pads) for nb, bx, by in pads[k + 1:])


def use_fine_rules():
    """Thinner tracks on a grid that 0.5 mm pads sit on; the clearance stays KiCad's 0.2 mm."""
    global PITCH, TRACK, SLACK
    PITCH, TRACK, SLACK = 0.25, 0.2, 0.02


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


def screw_bands(terminals: list, sizes: dict, nets: dict, sequence: list) -> list:
    """Screw terminals go to the top and bottom edge, where a wire can be put in; what switches them
    (relays) sits right behind its terminal and the rest in between. Returns (top, behind_top, middle,
    behind_bottom, bottom)."""
    number = lambda ref: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", ref)]
    terminals = sorted(terminals, key=number)
    half = (len(terminals) + 1) // 2
    top, bottom = terminals[:half], terminals[half:]
    taken = set(terminals)

    def behind(row):
        found = []
        for t in row:
            for nodes in nets.values():
                members = {r for r, _ in nodes}
                if t in members:
                    for r in sorted(members - taken, key=number):
                        if r.startswith(("K", "RL")):
                            found.append(r)
                            taken.add(r)
        return found
    near_top, near_bottom = behind(top), behind(bottom)
    return [top, near_top, [r for r in sequence if r not in taken], near_bottom, bottom]


def place_bands(sizes: dict, bands: list, gap: float) -> tuple:
    """Like place(), but every band starts its own row and keeps its order."""
    widest = max(sum(sizes[r][0] + gap for r in band) - gap for k, band in enumerate(bands) if band and k != 2)
    limit = max(widest, max(w for w, _ in sizes.values()) + gap)
    rows = []
    for band in bands:
        row, used = [], 0.0
        for ref in band:
            w = sizes[ref][0]
            if row and used + gap + w > limit + 0.01:
                rows.append(row)
                row, used = [], 0.0
            used += (gap if row else 0) + w
            row.append(ref)
        if row:
            rows.append(row)
    margin = 2.0
    widths = [sum(sizes[r][0] for r in row) + gap * (len(row) - 1) for row in rows]
    board_w = max(widths) + 2 * margin
    centres, y = {}, margin
    for i, row in enumerate(rows):
        height = max(sizes[r][1] for r in row)
        spare = board_w - 2 * margin - widths[i]
        step = gap + spare / len(row)                     # spread evenly: terminals line up with their relays
        x = margin + spare / len(row) / 2
        for ref in row:
            top = ref in bands[0]
            centres[ref] = (x + sizes[ref][0] / 2, y + (sizes[ref][1] / 2 if top else height - sizes[ref][1] / 2
                                                        if ref in bands[4] else height / 2))
            x += sizes[ref][0] + step
        y += height + gap
    return centres, board_w, y - gap + margin


# ---------- wider tracks, where there is room
def _point_segment(p, a, b) -> float:
    vx, vy = b[0] - a[0], b[1] - a[1]
    length = vx * vx + vy * vy
    t = 0 if not length else max(0, min(1, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / length))
    return math.hypot(p[0] - a[0] - t * vx, p[1] - a[1] - t * vy)


def segment_distance(a, b, c, d) -> float:
    side = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
        return 0.0
    return min(_point_segment(a, c, d), _point_segment(b, c, d), _point_segment(c, a, b), _point_segment(d, a, b))


def rect_distance(a, b, box) -> float:
    x1, y1, x2, y2 = box
    if any(x1 <= p[0] <= x2 and y1 <= p[1] <= y2 for p in (a, b)):
        return 0.0
    corners = ((x1, y1), (x2, y1), (x2, y2), (x1, y2))
    return min(segment_distance(a, b, c, d) for c, d in zip(corners, corners[1:] + corners[:1]))


def widen(tracks: list, vias: list, pads: list, keepouts: list, width: float, height: float, wanted: dict) -> list:
    """tracks: [(net, a, b, layer)] in mm; wanted: net -> width. Returns [(net, a, b, layer, width)]:
    wide nets are cut into short pieces and each piece is as wide as the room around it allows."""
    pieces = []
    for net, a, b, layer in tracks:
        n = max(1, math.ceil(math.dist(a, b) / 1.5)) if net in wanted else 1
        at = lambda k: (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
        pieces += [[net, at(k), at(k + 1), layer, TRACK] for k in range(n)]
    reach = max(wanted.values(), default=TRACK) + CLEARANCE

    def near(p, box):
        return (min(p[1][0], p[2][0]) - reach < box[2] and max(p[1][0], p[2][0]) + reach > box[0]
                and min(p[1][1], p[2][1]) - reach < box[3] and max(p[1][1], p[2][1]) + reach > box[1])
    bounds = lambda p: (min(p[1][0], p[2][0]), min(p[1][1], p[2][1]), max(p[1][0], p[2][0]), max(p[1][1], p[2][1]))
    for p in sorted((p for p in pieces if p[0] in wanted), key=lambda p: -wanted[p[0]]):
        net, a, b, layer, _ = p
        half = wanted[net] / 2
        half = min([half] + [min(x, y, width - x, height - y) - EDGE for x, y in (a, b)])
        for other in pieces:
            if other[0] != net and other[3] == layer and near(p, bounds(other)):
                half = min(half, segment_distance(a, b, other[1], other[2]) - other[4] / 2 - CLEARANCE)
        for owner, x, y in vias:
            if owner != net and near(p, (x, y, x, y)):
                half = min(half, _point_segment((x, y), a, b) - VIA / 2 - CLEARANCE)
        for pad in pads:
            if pad["net"] != net and layer in pad["layers"] and near(p, pad["box"]):
                half = min(half, rect_distance(a, b, pad["box"]) - CLEARANCE)
        for box in keepouts:
            if near(p, box):
                half = min(half, rect_distance(a, b, box))
        full = half >= wanted[net] / 2 - 1e-9
        p[4] = wanted[net] if full else max(TRACK, math.floor((2 * half - 0.02) * 20) / 20)
    return [tuple(p) for p in pieces]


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


class Blocked:
    """What is in the way. Every pad and every routed net is drawn onto the grid once."""

    def __init__(self, grid: Grid, pads: list, keepouts: list = ()):
        self.grid = grid
        self.edge_track, self.edge_via = set(), set()
        edge = EDGE + TRACK / 2
        for i in range(grid.nx):
            for j in range(grid.ny):
                x, y = i * PITCH, j * PITCH
                if x < edge or y < edge or x > grid.w - edge or y > grid.h - edge:
                    self.edge_track.update(((i, j, 0), (i, j, 1)))
                    self.edge_via.add((i, j))
        for box in keepouts:                                 # an antenna keeps copper away on both sides
            for i, j in grid.cells(box, TRACK / 2 + SLACK):
                self.edge_track.update(((i, j, 0), (i, j, 1)))
            self.edge_via.update(grid.cells(box, VIA / 2 + SLACK))
        self.pads = []                                       # (net, track cells, via cells around it)
        for p in pads:
            near = {(i, j, layer) for i, j in grid.cells(p["box"], TRACK / 2 + CLEARANCE + SLACK)
                    for layer in p["layers"]}
            self.pads.append((p["net"], near, set(grid.cells(p["box"], VIA / 2 + CLEARANCE + SLACK)),
                              set(grid.cells(p["box"], VIA / 2 + 0.05 + SLACK))))
        self.nets = {}                                       # net -> (track cells, via cells)

    def add(self, net: str, segments: list, vias: list):
        grid, track, via = self.grid, set(), set()
        for a, b, layer in segments:
            track.update((i, j, layer) for i, j in grid.near_line(a, b, TRACK + CLEARANCE + SLACK))
            via.update(grid.near_line(a, b, VIA / 2 + TRACK / 2 + CLEARANCE + SLACK))
        for c in vias:
            for i, j in grid.near_line(c, c, VIA / 2 + TRACK / 2 + CLEARANCE + SLACK):
                track.update(((i, j, 0), (i, j, 1)))
            via.update(grid.near_line(c, c, VIA + CLEARANCE + SLACK))
        self.nets[net] = (track, via)

    def fixed(self, net: str) -> tuple:
        """Only what cannot be moved: the edge, keepouts and pads of other nets."""
        track, via = set(self.edge_track), set(self.edge_via)
        for other, near, far, own in self.pads:
            if other != net or not net:
                track |= near
                via |= far
            else:
                via |= own
        return track, via

    def crossed(self, net: str, segments: list, vias: list) -> tuple:
        """(other nets this path runs into, the cells where it does)."""
        cells = set()
        for a, b, layer in segments:
            steps = max(abs(b[0] - a[0]), abs(b[1] - a[1]))
            cells.update((a[0] + round((b[0] - a[0]) * k / steps), a[1] + round((b[1] - a[1]) * k / steps), layer)
                         for k in range(steps + 1))
        spots = set(vias)
        nets, where = [], set()
        for other, (track, via) in self.nets.items():
            if other == net:
                continue
            hit = (cells & track) | {(i, j, layer) for i, j in spots & via for layer in (0, 1)}
            if hit:
                nets.append(other)
                where |= hit
        return nets, where

    def for_net(self, net: str) -> tuple:
        """(cells a track of this net may not use, cells where it may not put a via)."""
        track, via = self.fixed(net)
        for other, (t, v) in self.nets.items():
            if other != net:
                track |= t
                via |= v
        return track, via


def _spots(grid: Grid, pad: dict) -> set:
    x1, y1, x2, y2 = pad["box"]
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    hx, hy = max(0, (x2 - x1) / 4), max(0, (y2 - y1) / 4)
    found = {(i, j) for i, j in grid.cells((cx - hx, cy - hy, cx + hx, cy + hy), 0.001)}
    found.add((round(cx / PITCH), round(cy / PITCH)))
    return {(i, j, layer) for i, j in found for layer in pad["layers"]}


def _search(grid: Grid, starts: set, goals: set, track: set, via: set, dear: dict = {}):
    """Cheapest path from any start to any goal: list of (i, j, layer), or None."""
    left, right = min(g[0] for g in goals), max(g[0] for g in goals)
    top, bottom = min(g[1] for g in goals), max(g[1] for g in goals)

    def ahead(i, j):                                         # never more than what is really left
        dx = left - i if i < left else i - right if i > right else 0
        dy = top - j if j < top else j - bottom if j > bottom else 0
        return max(dx, dy) + 0.414 * min(dx, dy)
    best = {s: 0.0 for s in starts}
    came, heap = {}, [(ahead(s[0], s[1]), 0.0, s, None) for s in sorted(starts)]
    heapq.heapify(heap)
    while heap:
        _, cost, cell, heading = heapq.heappop(heap)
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
            moves.append(((i, j, 1 - layer), VIA_COST + 4 * dear.get((i, j, 1 - layer), 0), None))
        for nxt, step, direction in moves:
            total = cost + step + dear.get(nxt, 0)
            if nxt not in track and total < best.get(nxt, 1e18):
                best[nxt] = total
                came[nxt] = cell
                heapq.heappush(heap, (total + ahead(nxt[0], nxt[1]), total, nxt, direction))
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


def route_net(grid: Grid, pads: list, blocked: Blocked, net: str, dear: dict = None, missed: list = None):
    """(segments, vias, stubs) joining every pad of the net, or None.

    With "dear" other routes may be crossed, at that price per cell (they are then routed again).
    With "missed" a pad that cannot be reached is put there and the others are still joined."""
    mine = [p for p in pads if p["net"] == net]
    if len(mine) < 2:
        return [], [], []
    track, via = blocked.for_net(net) if dear is None else blocked.fixed(net)
    tree = _spots(grid, mine[0])
    centre = lambda p: ((p["box"][0] + p["box"][2]) / 2, (p["box"][1] + p["box"][3]) / 2)
    waiting = sorted(mine[1:], key=lambda p: math.dist(centre(p), centre(mine[0])))
    segments, vias, stubs = [], [], []
    for pad in waiting:
        path = _search(grid, tree, _spots(grid, pad), track, via, dear or {})
        if path is None:
            if missed is None:
                return None
            missed.append(pad)
            continue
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


def route(width: float, height: float, pads: list, nets: list, keepouts: list = (), until: float = 0) -> tuple:
    """(routed: [(net, segments, vias, stubs)], names of nets left unrouted)."""
    grid = Grid(width, height)
    if grid.nx * grid.ny > MAX_CELLS:
        return [], list(nets)

    def span(net):
        xs = [p["box"][0] for p in pads if p["net"] == net]
        ys = [p["box"][1] for p in pads if p["net"] == net]
        return (max(xs) - min(xs)) + (max(ys) - min(ys)) if xs else 0
    queue = sorted(nets, key=lambda n: (n.upper().endswith("GND"), span(n)))
    blocked = Blocked(grid, pads, keepouts)
    routed, waiting = {}, list(queue)
    history = {}                                       # how often a cell was fought over
    best = None
    rounds = 30 * len(queue) + 50
    while waiting and rounds and not (until and time.monotonic() > until):
        rounds -= 1
        net = waiting.pop(0)
        found = route_net(grid, pads, blocked, net)
        if found is None:                              # push others out of the way and redo them later
            dear = {}
            for other, (track, _via) in blocked.nets.items():
                for cell in track:
                    dear[cell] = 6.0 * (1 + history.get(cell, 0))
            found = route_net(grid, pads, blocked, net, dear)
            if found is None:                          # some of its pads cannot be reached at all
                continue
            others, where = blocked.crossed(net, found[0], found[1])
            for cell in where:
                history[cell] = history.get(cell, 0) + 1
            for other in others:
                del blocked.nets[other], routed[other]
                waiting.append(other)
        blocked.add(net, found[0], found[1])
        routed[net] = (net,) + found
        if best is None or len(routed) > len(best):
            best = dict(routed)
    best = best or {}
    missing = [n for n in queue if n not in best]
    blocked.nets = {}
    for n, found in best.items():
        blocked.add(n, found[1], found[2])
    for net in missing:                                # join what can be joined, leave the rest to KiCad
        if until and time.monotonic() > until + 10:
            break
        found = route_net(grid, pads, blocked, net, missed=[])
        if found and found[0]:
            blocked.add(net, found[0], found[1])
            best[net] = (net,) + found
    return [best[n] for n in queue if n in best], missing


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
    fine = fine_pitch([[(p.GetNumber(), pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y))
                        for p in fp.Pads() if p.GetNumber()] for fp in parts.values()])
    if fine:
        use_fine_rules()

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
    sequence = order(list(parts), nets)
    bands = screw_bands(terminals, {}, nets, sequence) if len(terminals) >= 2 else None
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
        centres, width, height = place_bands(sizes, bands, gap) if bands else place(sizes, sequence, gap)
        for ref, fp in parts.items():
            s, (cx, cy) = shapes[ref], centres[ref]        # measured at (0, 0): the origin is rarely the middle
            x, y = cx - (s[0] + s[2]) / 2, cy - (s[1] + s[3]) / 2
            if fine:                                       # so that the pads fall on the grid
                x, y = round(x / PITCH) * PITCH, round(y / PITCH) * PITCH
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
    until = time.monotonic() + BUDGET
    for gap in ((5.0, 7.0) if fine else (2.0, 3.5, 6.0)):   # roomier rows when something does not fit
        width, height = arrange(gap)
        pads, keepouts = pads_of(), areas_of()
        routed, failed = route(width, height, pads, wired, keepouts, until) if job.get("route", True) \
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
    wanted = {n: POWER_WIDTH for n in nets if POWER.match(n)}
    wanted.update({n: LOAD_WIDTH for n, nodes in nets.items() if any(r in terminals for r, _ in nodes)})
    flat, holes = [], []
    for name, segments, vias, stubs in routed:
        pieces = [((a[0] * PITCH, a[1] * PITCH), (b[0] * PITCH, b[1] * PITCH), layer) for a, b, layer in segments]
        pieces += [((a[0] * PITCH, a[1] * PITCH), c, layer) for a, c, layer in stubs]
        flat += [(name, a, b, layer) for a, b, layer in pieces if math.dist(a, b) >= 0.001]
        holes += [(name, v[0] * PITCH, v[1] * PITCH) for v in vias]
        for v in vias:
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(at(v[0] * PITCH, v[1] * PITCH))
            via.SetDrill(int(mm(DRILL)))
            via.SetWidth(int(mm(VIA)))
            via.SetNet(infos[name])
            board.Add(via)
    drawn = widen(flat, holes, pads_of(), areas_of(), width, height, wanted)
    for name, a, b, layer, w in drawn:
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(at(*a))
        t.SetEnd(at(*b))
        t.SetWidth(int(mm(w)))
        t.SetLayer(pcbnew.B_Cu if layer else pcbnew.F_Cu)
        t.SetNet(infos[name])
        board.Add(t)
    tracks = len(flat)
    thin = sorted({p[0] for p in drawn if wanted.get(p[0]) == LOAD_WIDTH and p[4] < 1.0})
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
