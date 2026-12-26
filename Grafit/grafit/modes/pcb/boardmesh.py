"""A simple 3D model of a board: the laminate, copper on top and bottom, holes, and a block for every part.

Run by KiCad's Python (no imports from Grafit):  python3 -I boardmesh.py BOARD.kicad_pcb OUT.obj
The file is in metres with Y up, like Blender's OBJ. Heights of the parts are guesses from their footprints."""
import json
import math
import sys
from pathlib import Path

THICK = 1.6
COLOURS = {"laminate": (0.05, 0.36, 0.17), "copper": (0.83, 0.62, 0.22), "bottom": (0.62, 0.45, 0.16),
           "hole": (0.05, 0.05, 0.06), "chip": (0.12, 0.12, 0.14), "part": (0.72, 0.62, 0.45),
           "connector": (0.14, 0.14, 0.16), "green": (0.12, 0.55, 0.28), "relay": (0.12, 0.3, 0.7),
           "led": (0.85, 0.12, 0.1), "metal": (0.65, 0.66, 0.7)}
# footprint library prefix -> (height in mm, colour); the first that fits
PARTS = (("TerminalBlock", 10.0, "green"), ("Relay", 15.5, "relay"), ("LED", 3.5, "led"),
         ("Connector_PinHeader", 8.5, "connector"), ("Connector_PinSocket", 8.5, "connector"),
         ("Connector_USB", 3.2, "metal"), ("Connector", 8.0, "connector"), ("RF_Module", 3.0, "metal"),
         ("Crystal", 3.5, "metal"), ("Capacitor_THT", 11.0, "connector"), ("Resistor_THT", 2.5, "part"),
         ("Resistor", 0.5, "chip"), ("Capacitor", 0.9, "part"), ("Package_DIP", 3.5, "chip"),
         ("Package", 1.5, "chip"), ("Button", 4.5, "metal"))


class Obj:
    def __init__(self):
        self.lines, self.count = [], 0

    def face(self, colour: str, points: list):
        """points: [(x, y, height)] in board millimetres."""
        self.lines.append("usemtl " + colour)
        for x, y, h in points:
            self.lines.append("v %.6f %.6f %.6f" % (x / 1000, h / 1000, y / 1000))
        self.lines.append("f " + " ".join(str(self.count + i + 1) for i in range(len(points))))
        self.count += len(points)

    def box(self, colour: str, x0, y0, x1, y1, low, high):
        for h in (low, high):
            self.face(colour, [(x0, y0, h), (x1, y0, h), (x1, y1, h), (x0, y1, h)])
        for (ax, ay), (bx, by) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            self.face(colour, [(ax, ay, low), (bx, by, low), (bx, by, high), (ax, ay, high)])

    def plate(self, colour: str, x0, y0, x1, y1, h, cell: float = 2.0):
        """A flat area cut into small squares, so that sorting by depth has something to sort."""
        nx, ny = max(int((x1 - x0) / cell), 1), max(int((y1 - y0) / cell), 1)
        dx, dy = (x1 - x0) / nx, (y1 - y0) / ny
        for i in range(nx):
            for j in range(ny):
                self.face(colour, [(x0 + i * dx, y0 + j * dy, h), (x0 + (i + 1) * dx, y0 + j * dy, h),
                                   (x0 + (i + 1) * dx, y0 + (j + 1) * dy, h), (x0 + i * dx, y0 + (j + 1) * dy, h)])

    def track(self, colour: str, a, b, width, h):
        length = math.dist(a, b)
        if length < 0.01:
            return
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        nx, ny = -uy * width / 2, ux * width / 2
        steps = max(int(length / 2), 1)
        for i in range(steps):
            p = [(a[0] + ux * length * k / steps, a[1] + uy * length * k / steps) for k in (i, i + 1)]
            self.face(colour, [(p[0][0] + nx, p[0][1] + ny, h), (p[1][0] + nx, p[1][1] + ny, h),
                               (p[1][0] - nx, p[1][1] - ny, h), (p[0][0] - nx, p[0][1] - ny, h)])

    def disc(self, colour: str, x, y, r, h, n: int = 10):
        self.face(colour, [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n), h)
                           for i in range(n)])


def height_of(footprint: str) -> tuple:
    return next(((h, c) for prefix, h, c in PARTS if footprint.startswith(prefix)), (2.0, "chip"))


def build(source: str, target: str) -> dict:
    import pcbnew
    board = pcbnew.LoadBoard(source)
    mm = pcbnew.ToMM

    def rect(item):
        b = item.GetBoundingBox()
        return mm(b.GetLeft()), mm(b.GetTop()), mm(b.GetRight()), mm(b.GetBottom())
    edges = [rect(d) for d in board.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
    if not edges:
        edges = [rect(fp) for fp in board.GetFootprints()]
    if not edges:
        raise ValueError("empty board")
    left, top = min(e[0] for e in edges), min(e[1] for e in edges)
    right, bottom = max(e[2] for e in edges), max(e[3] for e in edges)
    cx, cy = (left + right) / 2, (top + bottom) / 2
    out = Obj()
    out.plate("laminate", left - cx, top - cy, right - cx, bottom - cy, THICK)
    out.plate("laminate", left - cx, top - cy, right - cx, bottom - cy, 0.0, cell=4.0)
    corners = [(left - cx, top - cy), (right - cx, top - cy), (right - cx, bottom - cy), (left - cx, bottom - cy)]
    for a, b in zip(corners, corners[1:] + corners[:1]):
        out.face("laminate", [(*a, 0), (*b, 0), (*b, THICK), (*a, THICK)])
    for t in board.GetTracks():
        a, b = t.GetStart(), t.GetEnd()
        if isinstance(t, pcbnew.PCB_VIA):
            out.disc("copper", mm(a.x) - cx, mm(a.y) - cy, 0.35, THICK + 0.25)
            continue
        low = t.GetLayer() == pcbnew.B_Cu
        out.track("bottom" if low else "copper", (mm(a.x) - cx, mm(a.y) - cy), (mm(b.x) - cx, mm(b.y) - cy),
                  mm(t.GetWidth()), -0.2 if low else THICK + 0.2)
    parts = 0
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            x0, y0, x1, y1 = rect(pad)
            x, y, r = (x0 + x1) / 2 - cx, (y0 + y1) / 2 - cy, min(x1 - x0, y1 - y0) / 2
            for h in (THICK + 0.3, -0.3):
                out.disc("copper", x, y, r, h)
            if pad.GetDrillSizeX():
                out.disc("hole", x, y, mm(pad.GetDrillSizeX()) / 2, THICK + 0.4)
        try:
            body = fp.GetBoundingBox(False, False)
        except TypeError:
            body = fp.GetBoundingBox(False)
        x0, y0, x1, y1 = (mm(v) for v in (body.GetLeft(), body.GetTop(), body.GetRight(), body.GetBottom()))
        high, colour = height_of(str(fp.GetFPID().GetLibNickname()) or str(fp.GetFPID().GetLibItemName()))
        shrink = min(0.6, (x1 - x0) / 6, (y1 - y0) / 6)
        out.box(colour, x0 - cx + shrink, y0 - cy + shrink, x1 - cx - shrink, y1 - cy - shrink,
                THICK + 0.5, THICK + 0.5 + high)
        parts += 1
    target = Path(target)
    mtl = target.with_suffix(".mtl")
    mtl.write_text("".join("newmtl %s\nKd %.3f %.3f %.3f\n" % (n, *c) for n, c in COLOURS.items()), encoding="utf-8")
    target.write_text("mtllib %s\n%s\n" % (mtl.name, "\n".join(out.lines)), encoding="utf-8")
    return {"parts": parts}


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1], sys.argv[2])))
