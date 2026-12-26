"""Reading a 3D model for the preview: OBJ (with its .mtl colours) and STL. Plain Python, no libraries."""
import struct
from dataclasses import dataclass
from pathlib import Path

SUFFIXES = (".obj", ".stl")
MAX_BYTES = 40_000_000
MAX_TRIANGLES = 120_000
GREY = (170, 170, 176)


class ModelError(Exception):
    pass


@dataclass
class Mesh:
    vertices: list                  # [(x, y, z)], z is up
    triangles: list                 # [(a, b, c, (r, g, b))]

    def bounds(self) -> tuple:
        return tuple((min(v[i] for v in self.vertices), max(v[i] for v in self.vertices)) for i in range(3))

    def size(self) -> tuple:
        return tuple(high - low for low, high in self.bounds())


def _materials(path: Path) -> dict:
    """name -> colour from a .mtl file next to the model."""
    out, name = {}, ""
    try:
        if path.is_symlink() or path.stat().st_size > 1_000_000:
            return out
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            part = line.split()
            if part[:1] == ["newmtl"]:
                name = " ".join(part[1:])
            elif part[:1] == ["Kd"] and name:
                out[name] = tuple(max(0, min(255, round(255 * float(x)))) for x in part[1:4])
    except (OSError, ValueError):
        pass
    return out


def _obj(path: Path, y_up: bool) -> Mesh:
    vertices, triangles, colours, colour = [], [], {}, GREY
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        part = line.split()
        if not part:
            continue
        if part[0] == "v":
            x, y, z = (float(n) for n in part[1:4])
            vertices.append((x, -z, y) if y_up else (x, y, z))
        elif part[0] == "f":
            face = []
            for item in part[1:]:
                i = int(item.split("/")[0])
                face.append(i - 1 if i > 0 else len(vertices) + i)
            for i in range(1, len(face) - 1):
                triangles.append((face[0], face[i], face[i + 1], colour))
            if len(triangles) > MAX_TRIANGLES:
                raise ModelError("too many triangles")
        elif part[0] == "mtllib":
            colours.update(_materials(path.parent / Path(" ".join(part[1:])).name))   # never outside its folder
        elif part[0] == "usemtl":
            colour = colours.get(" ".join(part[1:]), GREY)
    return Mesh(vertices, triangles)


def _stl(path: Path) -> Mesh:
    data = path.read_bytes()
    vertices, triangles, seen = [], [], {}

    def point(p) -> int:
        i = seen.get(p)
        if i is None:
            i = seen[p] = len(vertices)
            vertices.append(p)
        return i

    def face(points):
        if len(triangles) >= MAX_TRIANGLES:
            raise ModelError("too many triangles")
        triangles.append((*(point(p) for p in points), GREY))
    count = struct.unpack_from("<I", data, 80)[0] if len(data) >= 84 else -1
    if count >= 0 and len(data) == 84 + 50 * count:                  # binary
        for n in range(count):
            v = struct.unpack_from("<12f", data, 84 + 50 * n)
            face((v[3:6], v[6:9], v[9:12]))
    else:
        corners = []
        for line in data.decode("utf-8", "replace").splitlines():
            part = line.split()
            if part[:1] == ["vertex"]:
                corners.append(tuple(float(x) for x in part[1:4]))
                if len(corners) == 3:
                    face(corners)
                    corners = []
    return Mesh(vertices, triangles)


def load(path, y_up: bool = True) -> Mesh:
    """y_up: OBJ files written by Blender and by most tools point Y upwards."""
    path = Path(path)
    try:
        if path.stat().st_size > MAX_BYTES:
            raise ModelError("file too large")
        mesh = _stl(path) if path.suffix.lower() == ".stl" else _obj(path, y_up)
    except ModelError:
        raise
    except (OSError, ValueError, IndexError, struct.error) as e:
        raise ModelError(str(e)[:200])
    if not mesh.triangles or any(not 0 <= i < len(mesh.vertices) for t in mesh.triangles for i in t[:3]):
        raise ModelError("no usable faces")
    return mesh


def subdivide(mesh: Mesh, limit: int = 6000) -> Mesh:
    """Split long triangles, so that sorting them by depth (the viewer has no depth buffer) goes right."""
    vertices = list(mesh.vertices)
    longest = max(mesh.size()) / 8 or 1.0
    middles, done, todo = {}, [], list(mesh.triangles)

    def length(a, b):
        return sum((vertices[a][i] - vertices[b][i]) ** 2 for i in range(3))

    def middle(a, b):
        key = (a, b) if a < b else (b, a)
        if key not in middles:
            middles[key] = len(vertices)
            vertices.append(tuple((vertices[a][i] + vertices[b][i]) / 2 for i in range(3)))
        return middles[key]
    while todo:
        a, b, c, colour = todo.pop()
        edge, (p, q, r) = max((length(a, b), (a, b, c)), (length(b, c), (b, c, a)), (length(c, a), (c, a, b)))
        if edge <= longest * longest or len(done) + len(todo) + 2 > limit:
            done.append((a, b, c, colour))
            continue
        m = middle(p, q)
        todo += [(p, m, r, colour), (m, q, r, colour)]
    return Mesh(vertices, done)
