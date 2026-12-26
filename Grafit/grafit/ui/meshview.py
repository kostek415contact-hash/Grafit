"""A 3D model you can turn with the mouse and zoom with the wheel. Painted by Qt itself (no OpenGL, no extra
libraries): faces are drawn from the farthest to the nearest, which is plenty for props."""
import math

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from ..core.i18n import tr
from ..modes import model3d

PAPER = "#14161a"
FAST = 8000                     # while you drag, a bigger model is drawn in part


class MeshView(QWidget):
    def __init__(self):
        super().__init__()
        self.mesh = None
        self.faces = 0               # triangles of the file, before splitting
        self.problem = ""
        self.wire = False
        self.yaw, self.pitch, self.zoom = -35.0, 25.0, 1.0
        self.offset = QPointF()
        self._grab = None
        self.setMinimumSize(200, 200)
        self.setToolTip(tr("Przeciąganie: obrót, prawy przycisk: przesuwanie, kółko: powiększenie, dwuklik: od nowa"))

    def show_file(self, path):
        self.mesh, self.problem, self.faces = None, "", 0
        if path:
            try:
                mesh = model3d.load(path)
                self.faces = len(mesh.triangles)
                self.mesh = model3d.subdivide(mesh)
                self.size_m = mesh.size()
            except model3d.ModelError as e:
                self.problem = str(e)
        self.reset()

    def is_empty(self) -> bool:
        return self.mesh is None

    def reset(self):
        self.yaw, self.pitch, self.zoom, self.offset = -35.0, 25.0, 1.0, QPointF()
        self.update()

    def zoom_by(self, factor: float):
        self.zoom = min(20.0, max(0.3, self.zoom * factor))
        self.update()

    def projected(self) -> list:
        """[(depth, polygon, colour)] in painting order."""
        mesh = self.mesh
        bounds = mesh.bounds()
        centre = [(low + high) / 2 for low, high in bounds]
        radius = math.sqrt(sum((high - low) ** 2 for low, high in bounds)) / 2 or 1.0
        scale = min(self.width(), self.height()) / 2 / radius * 0.92 * self.zoom
        cy, sy = math.cos(math.radians(self.yaw)), math.sin(math.radians(self.yaw))
        cp, sp = math.cos(math.radians(self.pitch)), math.sin(math.radians(self.pitch))
        mx, my = self.width() / 2 + self.offset.x(), self.height() / 2 + self.offset.y()
        seen = []                       # (right, up, towards the viewer)
        for x, y, z in mesh.vertices:
            x, y, z = x - centre[0], y - centre[1], z - centre[2]
            x, y = x * cy - y * sy, x * sy + y * cy
            seen.append((x, z * cp + y * sp, z * sp - y * cp))
        out = []
        step = max(1, len(mesh.triangles) // FAST) if self._grab is not None else 1
        for a, b, c, colour in mesh.triangles[::step]:
            p, q, r = seen[a], seen[b], seen[c]
            u = (q[0] - p[0], q[1] - p[1], q[2] - p[2])
            v = (r[0] - p[0], r[1] - p[1], r[2] - p[2])
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            length = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
            # light from the upper left of the viewer; both sides are lit, models have wrong normals often enough
            light = 0.35 + 0.65 * abs((-0.35 * n[0] + 0.55 * n[1] + 0.75 * n[2]) / length)
            polygon = QPolygonF([QPointF(mx + s[0] * scale, my - s[1] * scale) for s in (p, q, r)])
            shade = QColor(*(min(255, int(k * light)) for k in colour))
            out.append((p[2] + q[2] + r[2], polygon, shade))
        out.sort(key=lambda t: t[0])
        return out

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(PAPER))
        if self.mesh is None:
            p.setPen(QColor("#9a9a9a"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                       tr("Nie da się pokazać modelu: %s") % self.problem if self.problem else tr("Brak podglądu"))
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing, self._grab is None)
        for _depth, polygon, colour in self.projected():
            p.setBrush(colour)
            p.setPen(QPen(QColor("#7fb2ff") if self.wire else colour, 0.6))
            p.drawPolygon(polygon)
        p.setPen(QColor("#9a9a9a"))
        if max(self.size_m) < 0.5:                  # a board or a small part reads better in millimetres
            text = tr("%.0f × %.0f × %.0f mm · %d trójkątów") % (*(1000 * v for v in self.size_m), self.faces)
        else:
            text = tr("%.2f × %.2f × %.2f m · %d trójkątów") % (*self.size_m, self.faces)
        p.drawText(10, self.height() - 10, text)

    def wheelEvent(self, e):
        self.zoom_by(1.2 ** (e.angleDelta().y() / 120))
        e.accept()

    def mousePressEvent(self, e):
        self._grab = (e.position(), e.button())
        self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._grab is None:
            return
        last, button = self._grab
        move = e.position() - last
        if button == Qt.MouseButton.RightButton:
            self.offset += move
        else:
            self.yaw = (self.yaw + move.x() * 0.6) % 360
            self.pitch = min(89.0, max(-89.0, self.pitch + move.y() * 0.6))
        self._grab = (e.position(), button)
        self.update()

    def mouseReleaseEvent(self, _):
        self._grab = None
        self.unsetCursor()
        self.update()

    def mouseDoubleClickEvent(self, _):
        self.reset()
