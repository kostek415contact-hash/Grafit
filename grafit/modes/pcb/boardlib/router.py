"""Drawing the tracks on two layers: a grid, what blocks it, and the search for a way through."""
import heapq
import math
import time

from . import rules


# ---------- routing
class Grid:
    def __init__(self, width: float, height: float):
        self.nx, self.ny = int(width / rules.PITCH) + 1, int(height / rules.PITCH) + 1
        self.w, self.h = width, height

    def cells(self, box: tuple, radius: float):
        """Cells closer than radius to the rectangle (x1, y1, x2, y2)."""
        x1, y1, x2, y2 = box
        for i in range(max(0, int((x1 - radius) / rules.PITCH)), min(self.nx, int((x2 + radius) / rules.PITCH) + 2)):
            x = i * rules.PITCH
            dx = max(x1 - x, 0, x - x2)
            for j in range(max(0, int((y1 - radius) / rules.PITCH)), min(self.ny, int((y2 + radius) / rules.PITCH) + 2)):
                y = j * rules.PITCH
                if math.hypot(dx, max(y1 - y, 0, y - y2)) < radius:
                    yield i, j

    def near_line(self, a: tuple, b: tuple, radius: float):
        ax, ay, bx, by = a[0] * rules.PITCH, a[1] * rules.PITCH, b[0] * rules.PITCH, b[1] * rules.PITCH
        vx, vy = bx - ax, by - ay
        length = vx * vx + vy * vy
        for i, j in self.cells((min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)), radius):
            px, py = i * rules.PITCH - ax, j * rules.PITCH - ay
            t = 0 if not length else max(0, min(1, (px * vx + py * vy) / length))
            if math.hypot(px - t * vx, py - t * vy) < radius:
                yield i, j


class Blocked:
    """What is in the way. Every pad and every routed net is drawn onto the grid once."""

    def __init__(self, grid: Grid, pads: list, keepouts: list = ()):
        self.grid = grid
        self.edge_track, self.edge_via = set(), set()
        edge = rules.EDGE + rules.TRACK / 2
        for i in range(grid.nx):
            for j in range(grid.ny):
                x, y = i * rules.PITCH, j * rules.PITCH
                if x < edge or y < edge or x > grid.w - edge or y > grid.h - edge:
                    self.edge_track.update(((i, j, 0), (i, j, 1)))
                    self.edge_via.add((i, j))
        for box in keepouts:                                 # an antenna keeps copper away on both sides
            for i, j in grid.cells(box, rules.TRACK / 2 + rules.SLACK):
                self.edge_track.update(((i, j, 0), (i, j, 1)))
            self.edge_via.update(grid.cells(box, rules.VIA / 2 + rules.SLACK))
        self.pads = []                                       # (net, track cells, via cells around it)
        for p in pads:
            near = {(i, j, layer) for i, j in grid.cells(p["box"], rules.TRACK / 2 + rules.CLEARANCE + rules.SLACK)
                    for layer in p["layers"]}
            self.pads.append((p["net"], near, set(grid.cells(p["box"], rules.VIA / 2 + rules.CLEARANCE + rules.SLACK)),
                              set(grid.cells(p["box"], rules.VIA / 2 + 0.05 + rules.SLACK))))
        self.nets = {}                                       # net -> (track cells, via cells)

    def add(self, net: str, segments: list, vias: list):
        grid, track, via = self.grid, set(), set()
        for a, b, layer in segments:
            track.update((i, j, layer) for i, j in grid.near_line(a, b, rules.TRACK + rules.CLEARANCE + rules.SLACK))
            via.update(grid.near_line(a, b, rules.VIA / 2 + rules.TRACK / 2 + rules.CLEARANCE + rules.SLACK))
        for c in vias:
            for i, j in grid.near_line(c, c, rules.VIA / 2 + rules.TRACK / 2 + rules.CLEARANCE + rules.SLACK):
                track.update(((i, j, 0), (i, j, 1)))
            via.update(grid.near_line(c, c, rules.VIA + rules.CLEARANCE + rules.SLACK))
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
    found.add((round(cx / rules.PITCH), round(cy / rules.PITCH)))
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
        for di, dj in rules.STEPS:
            a, b = i + di, j + dj
            if 0 <= a < grid.nx and 0 <= b < grid.ny:
                step = (1.414 if di and dj else 1.0) + (rules.TURN_COST if heading not in (None, (di, dj)) else 0)
                moves.append(((a, b, layer), step, (di, dj)))
        if (i, j) not in via:
            moves.append(((i, j, 1 - layer), rules.VIA_COST + 4 * dear.get((i, j, 1 - layer), 0), None))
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
    if grid.nx * grid.ny > rules.MAX_CELLS:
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
