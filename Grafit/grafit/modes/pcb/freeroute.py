"""Routing a finished draft board again with Freerouting (a separate Java program you install yourself).

Run by KiCad's Python, like board.py, so it imports nothing from Grafit:
    python3 -I freeroute.py BOARD.kicad_pcb FREEROUTING.jar JAVA '{"NET": width_mm, ...}'
The board is replaced only when Freerouting connected everything; otherwise it stays as it was.
Prints one JSON line."""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

TIMEOUT = 600


def widen_classes(dsn: str, wanted: dict) -> str:
    """Give power and load nets their own net class in the DSN file, so their tracks stay wide."""
    base = re.search(r"\(class\s+kicad_default\b.*?\(rule\s*\(width\s+([\d.]+)\)\s*\(clearance\s+([\d.]+)\)", dsn, re.S)
    via = re.search(r"\(use_via\s+(\"[^\"]*\"|[^\s)]+)\)", dsn)
    start = dsn.find("(class kicad_default")
    if not (base and via and start >= 0):
        return dsn
    width, clearance = float(base.group(1)), base.group(2)
    unit = width / 0.2 if width else 1000          # DSN units per millimetre (KiCad's default track is 0.2 mm)
    end = dsn.find("(circuit", start)
    head, classes = dsn[start:end], []
    for mm in sorted(set(wanted.values())):
        names = [n for n, w in wanted.items() if w == mm]
        quoted = ['"%s"' % n for n in names]
        for name, q in zip(names, quoted):          # leave the default class first
            head = re.sub(r'(?<=\s)(?:%s|%s)(?=[\s)]|$)' % (re.escape(q), re.escape(name)), "", head)
        classes.append('(class grafit%d %s (circuit (use_via %s)) (rule (width %d) (clearance %s)))'
                       % (round(mm * 1000), " ".join(quoted), via.group(1), round(mm * unit), clearance))
    return dsn[:start] + "\n    ".join(classes) + "\n    " + head + dsn[end:]


def parse(text: str) -> list:
    """An s-expression file as nested lists of strings."""
    stack = [[]]
    for token in re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+', text):
        if token == "(":
            stack.append([])
        elif token == ")":
            if len(stack) > 1:
                done = stack.pop()
                stack[-1].append(done)
        else:
            stack[-1].append(token[1:-1] if token.startswith('"') and len(token) > 1 else token)
    return stack[0]


def find(tree, name: str):
    for node in tree:
        if isinstance(node, list):
            if node and node[0] == name:
                yield node
            yield from find(node, name)


def read_session(text: str) -> tuple:
    """([(net, layer, width, [(x, y), ...])], [(net, x, y)]) in millimetres, y as KiCad counts it."""
    tree = parse(text)
    routes = next(find(tree, "routes"), None)
    if routes is None:
        return [], []
    res = next(find(routes, "resolution"), ["resolution", "um", "10"])
    per_mm = float(res[2]) * {"um": 1000, "mm": 1, "mil": 39.3700787, "inch": 0.0393700787}.get(res[1], 1000)
    mm = lambda v: float(v) / per_mm
    wires, vias = [], []
    for net in find(routes, "net"):
        for path in find(net, "path"):
            points = [(mm(x), -mm(y)) for x, y in zip(path[3::2], path[4::2])]
            wires.append((net[1], path[1], mm(path[2]), points))
        for via in find(net, "via"):
            vias.append((net[1], mm(via[2]), -mm(via[3])))
    return wires, vias


def add(pcbnew, board, wires: list, vias: list) -> None:
    point = lambda x, y: pcbnew.VECTOR2I(int(pcbnew.FromMM(x)), int(pcbnew.FromMM(y)))
    nets = {pad.GetNetname(): pad.GetNet() for fp in board.GetFootprints() for pad in fp.Pads()}
    for net, layer, width, points in wires:
        for a, b in zip(points, points[1:]):
            track = pcbnew.PCB_TRACK(board)
            track.SetStart(point(*a))
            track.SetEnd(point(*b))
            track.SetWidth(int(pcbnew.FromMM(width)))
            track.SetLayer(pcbnew.B_Cu if layer == "B.Cu" else pcbnew.F_Cu)
            if net in nets:
                track.SetNet(nets[net])
            board.Add(track)
    for net, x, y in vias:
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(point(x, y))
        via.SetDrill(int(pcbnew.FromMM(0.3)))
        via.SetWidth(int(pcbnew.FromMM(0.6)))
        if net in nets:
            via.SetNet(nets[net])
        board.Add(via)


def unconnected(board) -> int:
    board.BuildConnectivity()
    conn = board.GetConnectivity()
    try:
        return int(conn.GetUnconnectedCount(False))
    except TypeError:
        return int(conn.GetUnconnectedCount())


def main(target: str, jar: str, java: str, wanted: dict) -> dict:
    import pcbnew
    board = pcbnew.LoadBoard(target)
    for track in list(board.GetTracks()):
        board.Delete(track)
    with tempfile.TemporaryDirectory() as tmp:
        dsn, ses = Path(tmp) / "b.dsn", Path(tmp) / "b.ses"
        if not pcbnew.ExportSpecctraDSN(board, str(dsn)):
            return {"error": "DSN export failed"}
        dsn.write_text(widen_classes(dsn.read_text(encoding="utf-8"), wanted), encoding="utf-8")
        # 1.9 wants a desktop (it shows its window while it works); 2.x also runs without one. No usage reports.
        new = not re.search(r"freerouting[-_]?1\.", Path(jar).name)
        extra = ["-Djava.awt.headless=true"] if new else []
        args = ["--gui.enabled=false", "--usage_and_diagnostic_data.disable_analytics=true"] if new else ["-da"]
        done = subprocess.run([java] + extra + ["-jar", jar, "-de", str(dsn), "-do", str(ses), "-mp", "30"] + args,
                              capture_output=True, text=True, timeout=TIMEOUT, cwd=tmp)
        if not ses.is_file():
            return {"error": (done.stderr.strip().splitlines() or ["no result"])[-1][:200]}
        # KiCad's own import needs its window in some versions, so the result is read here
        wires, vias = read_session(ses.read_text(encoding="utf-8", errors="replace"))
    add(pcbnew, board, wires, vias)
    left = unconnected(board)
    if left:
        return {"error": "%d connections left" % left}
    pcbnew.SaveBoard(target, board)
    return {"tracks": len(list(board.GetTracks()))}


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1], sys.argv[2], sys.argv[3], json.loads(sys.argv[4]))))
