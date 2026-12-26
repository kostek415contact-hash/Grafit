"""Wires on the schematic: joins the pins of small signal nets, on the grid, around the parts.

Whatever cannot be drawn cleanly keeps its net label instead, and labels of one name are one net to KiCad,
so the drawing never changes what is connected. The rules that keep two nets apart: a wire never touches a
pin of another net, and may cross another wire only straight over it (which in KiCad is no connection)."""
import heapq

MAX_PINS = 6
MAX_LENGTH = 110                    # grid steps of one connection; a longer wire is harder to follow than a label
MAX_STATES = 60000
BEND = 3                           # a corner costs as much as three steps
STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1))
# pin angle in the symbol -> the way out of the pin on the sheet (y grows downwards)
OUT = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}


class Sheet:
    def __init__(self):
        self.body = set()          # cells inside parts and under label texts
        self.pins = {}             # cell -> net ("" for a pin without one)
        self.wires = {}            # cell -> {net: set of directions the wire leaves it in}

    def box(self, x0: int, y0: int, x1: int, y1: int):
        self.body.update((x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1))

    def _free(self, cell, net: str, step) -> int:
        """0: the wire may not go there; 1: free; 2: only straight over another wire."""
        if cell in self.body or self.pins.get(cell, net) != net:
            return 0
        others = [dirs for n, dirs in self.wires.get(cell, {}).items() if n != net]
        if not others:
            return 1
        across = (step[1], step[0])
        return 2 if all(dirs == {across, (-across[0], -across[1])} for dirs in others) else 0

    def route(self, start, out, net: str, goals: set):
        """Cells from a pin to the nearest goal, or None."""
        first = (start[0] + out[0], start[1] + out[1])
        if not self._free(first, net, out):
            return None
        near = list(goals)[:60]

        def left(c):                                   # steps still needed at least: aims the search
            return min(abs(c[0] - g[0]) + abs(c[1] - g[1]) for g in near)
        queue = [(1 + left(first), 0, 1, first, out, [start, first])]
        seen, n = {}, 0
        while queue and n < MAX_STATES:
            _, _, cost, cell, step, path = heapq.heappop(queue)
            n += 1
            crossing = any(other != net for other in self.wires.get(cell, {}))
            if cell in goals and not crossing:
                return path
            if len(path) > MAX_LENGTH:
                continue
            for nxt in STEPS:
                if nxt == (-step[0], -step[1]) or (crossing and nxt != step):
                    continue
                to = (cell[0] + nxt[0], cell[1] + nxt[1])
                if not self._free(to, net, nxt):
                    continue
                price = cost + 1 + (BEND if nxt != step else 0)
                if price < seen.get((to, nxt), 10 ** 9):
                    seen[(to, nxt)] = price
                    heapq.heappush(queue, (price + left(to), n * 4 + STEPS.index(nxt), price, to, nxt, path + [to]))
        return None

    def lay(self, path: list, net: str):
        for a, b in zip(path, path[1:]):
            step = (b[0] - a[0], b[1] - a[1])
            self.wires.setdefault(a, {}).setdefault(net, set()).add(step)
            self.wires.setdefault(b, {}).setdefault(net, set()).add((-step[0], -step[1]))

    def connect(self, net: str, pins: list):
        """pins: [(cell, way out)]. Returns (cells of the pins that are wired together, paths)."""
        pins = sorted(pins)
        joined, paths, tree = [], [], set()
        for cell, out in pins[1:]:
            goals = tree or {pins[0][0]}
            path = self.route(cell, out, net, goals)
            if path is None:
                continue
            if not tree:                                   # the other end must be entered from its front
                way = pins[0][1]
                if (path[-2][0] - path[-1][0], path[-2][1] - path[-1][1]) != way:
                    side = self.route(cell, out, net, {(pins[0][0][0] + way[0], pins[0][0][1] + way[1])})
                    if side is None:
                        continue
                    path = side + [pins[0][0]]
                joined.append(pins[0][0])
            self.lay(path, net)
            paths.append(path)
            tree.update(path)
            joined.append(cell)
        return joined, paths

    def label_spot(self, net: str, paths: list):
        """(cell, the wire is horizontal there) for the net's name: on this wire and on nothing else."""
        for path in sorted(paths, key=len, reverse=True):
            middle = len(path) // 2
            for i in sorted(range(1, len(path) - 1), key=lambda k: abs(k - middle)):
                cell = path[i]
                if list(self.wires.get(cell, {})) == [net] and cell not in self.pins:
                    dirs = self.wires[cell][net]
                    if dirs in ({(1, 0), (-1, 0)}, {(0, 1), (0, -1)}):
                        return cell, (1, 0) in dirs
        return None

    def junctions(self, net: str) -> list:
        return sorted(cell for cell, nets in self.wires.items()
                      if net in nets and len(nets[net]) + (cell in self.pins) >= 3)


def segments(path: list, breaks=()) -> list:
    """The straight pieces of a path, cut at `breaks`: KiCad connects a branch only where a wire ends."""
    out, start = [], 0
    for i in range(1, len(path)):
        end = i == len(path) - 1
        turned = not end and (path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1]) != \
            (path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1])
        if end or turned or path[i] in breaks:
            out.append((path[start], path[i]))
            start = i
    return out
