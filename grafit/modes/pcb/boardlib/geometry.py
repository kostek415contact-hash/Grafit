"""Distances between tracks and pads, and widening power tracks where there is room."""
import math

from . import rules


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
        pieces += [[net, at(k), at(k + 1), layer, rules.TRACK] for k in range(n)]
    reach = max(wanted.values(), default=rules.TRACK) + rules.CLEARANCE

    def near(p, box):
        return (min(p[1][0], p[2][0]) - reach < box[2] and max(p[1][0], p[2][0]) + reach > box[0]
                and min(p[1][1], p[2][1]) - reach < box[3] and max(p[1][1], p[2][1]) + reach > box[1])
    bounds = lambda p: (min(p[1][0], p[2][0]), min(p[1][1], p[2][1]), max(p[1][0], p[2][0]), max(p[1][1], p[2][1]))
    for p in sorted((p for p in pieces if p[0] in wanted), key=lambda p: -wanted[p[0]]):
        net, a, b, layer, _ = p
        half = wanted[net] / 2
        half = min([half] + [min(x, y, width - x, height - y) - rules.EDGE for x, y in (a, b)])
        for other in pieces:
            if other[0] != net and other[3] == layer and near(p, bounds(other)):
                half = min(half, segment_distance(a, b, other[1], other[2]) - other[4] / 2 - rules.CLEARANCE)
        for owner, x, y in vias:
            if owner != net and near(p, (x, y, x, y)):
                half = min(half, _point_segment((x, y), a, b) - rules.VIA / 2 - rules.CLEARANCE)
        for pad in pads:
            if pad["net"] != net and layer in pad["layers"] and near(p, pad["box"]):
                half = min(half, rect_distance(a, b, pad["box"]) - rules.CLEARANCE)
        for box in keepouts:
            if near(p, box):
                half = min(half, rect_distance(a, b, box))
        full = half >= wanted[net] / 2 - 1e-9
        p[4] = wanted[net] if full else max(rules.TRACK, math.floor((2 * half - 0.02) * 20) / 20)
    return [tuple(p) for p in pieces]
