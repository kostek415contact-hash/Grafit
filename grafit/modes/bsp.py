"""The order to paint the faces of a small model in, exact from every side (a BSP tree). Without it a part
laid on a surface shows through in a pattern of triangles."""
import math

MAX_FACES = 6000                # above this the tree takes too long to build in Python


def _sub(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def normal(points) -> tuple:
    u, v = _sub(points[1], points[0]), _sub(points[2], points[0])
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    length = math.sqrt(_dot(n, n))
    return (n[0] / length, n[1] / length, n[2] / length) if length else (0.0, 0.0, 0.0)


class Face:
    __slots__ = ("points", "normal", "colour", "order")

    def __init__(self, points, n, colour, order):
        self.points, self.normal, self.colour, self.order = points, n, colour, order


def _split(face: Face, n, d, eps) -> tuple:
    """(the part in front of the plane, the part behind it, whether the face lies in the plane)."""
    sides = [_dot(n, p) - d for p in face.points]
    if all(-eps <= s <= eps for s in sides):
        return None, None, True
    if all(s >= -eps for s in sides):
        return face, None, False
    if all(s <= eps for s in sides):
        return None, face, False
    front, back = [], []
    for i, p in enumerate(face.points):
        s, t, q = sides[i], sides[(i + 1) % len(sides)], face.points[(i + 1) % len(sides)]
        if s >= -eps:
            front.append(p)
        if s <= eps:
            back.append(p)
        if (s > eps and t < -eps) or (s < -eps and t > eps):
            k = s / (s - t)
            cut = (p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k, p[2] + (q[2] - p[2]) * k)
            front.append(cut)
            back.append(cut)
    return (Face(front, face.normal, face.colour, face.order),
            Face(back, face.normal, face.colour, face.order), False)


def _splitter(faces: list, eps: float) -> Face:
    """Of a few candidates the one that cuts the fewest others."""
    sample = faces[::max(1, len(faces) // 40)]

    def cost(candidate):
        n, d = candidate.normal, _dot(candidate.normal, candidate.points[0])
        cuts = 0
        for other in sample:
            sides = [_dot(n, p) - d for p in other.points]
            cuts += max(sides) > eps and min(sides) < -eps
        return cuts
    return min(faces[::max(1, len(faces) // 6)], key=cost)


def build(vertices: list, triangles: list):
    """The tree of a mesh: [normal, d, faces in that plane, front, back], or None when it is too big."""
    if not triangles or len(triangles) > MAX_FACES:
        return None
    span = max(max(v[i] for v in vertices) - min(v[i] for v in vertices) for i in range(3)) or 1.0
    eps = span * 1e-5
    faces = []
    for order, (a, b, c, colour) in enumerate(triangles):
        points = [vertices[a], vertices[b], vertices[c]]
        n = normal(points)
        if any(n):
            faces.append(Face(points, n, colour, order))
    if not faces:
        return None
    root = [None] * 5
    todo, made = [(root, faces)], 0
    while todo:
        node, group = todo.pop()
        first = _splitter(group, eps)
        n, d = first.normal, _dot(first.normal, first.points[0])
        here, front, back = [first], [], []
        for face in group:
            if face is first:
                continue
            f, b, flat = _split(face, n, d, eps)
            if flat:
                here.append(face)
            if f:
                front.append(f)
            if b:
                back.append(b)
        made += len(here)
        if made > MAX_FACES * 4:            # a mesh that keeps cutting itself
            return None
        node[0], node[1], node[2] = n, d, here
        for slot, part in ((3, front), (4, back)):
            if part:
                node[slot] = [None] * 5
                todo.append((node[slot], part))
    return root


def ordered(tree, view) -> list:
    """The faces from the farthest to the nearest, seen along `view` (the direction towards the viewer).
    In one plane: those turned away first, then by their order in the file, so a later part is on top."""
    out, todo = [], [(tree, False)]
    while todo:
        node, emit = todo.pop()
        if node is None:
            continue
        if emit:
            out += sorted(node[2], key=lambda f: (_dot(f.normal, view) > 0, f.order))
            continue
        near, far = (node[3], node[4]) if _dot(node[0], view) > 0 else (node[4], node[3])
        todo += [(near, False), (node, True), (far, False)]
    return out
