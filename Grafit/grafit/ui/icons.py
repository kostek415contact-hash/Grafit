"""Small line icons drawn with QPainter (no image files needed)."""
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QIconEngine, QPainter, QPainterPath, QPen, QPixmap

from . import theme

_P = {
    "file": [[(6, 3), (14, 3), (19, 8), (19, 21), (6, 21), (6, 3)], [(14, 3), (14, 8), (19, 8)], [(9, 13), (16, 13)],
             [(9, 17), (16, 17)]],
    "new": [[(10, 4), (4, 4), (4, 20), (20, 20), (20, 14)], [(9, 15), (10, 11), (18, 3), (21, 6), (13, 14), (9, 15)]],
    "model": [[(12, 3), (20, 7), (20, 17), (12, 21), (4, 17), (4, 7), (12, 3)], [(4, 7), (12, 11), (20, 7)], [(12, 11), (12, 21)]],
    "folder": [[(3, 19), (3, 5), (9, 5), (11, 8), (21, 8), (21, 19), (3, 19)]],
    "logs": [[(4, 6), (10, 12), (4, 18)], [(12, 19), (20, 19)]],
    "chart": [[(4, 4), (4, 20), (20, 20)], [(7, 15), (11, 10), (14, 13), (19, 7)]],
    "image": [[(3, 4), (21, 4), (21, 20), (3, 20), (3, 4)], [(3, 17), (9, 11), (14, 16), (17, 13), (21, 17)], [(15, 8), (16.5, 9.5), (18, 8), (16.5, 6.5), (15, 8)]],
    "download": [[(12, 4), (12, 15)], [(7, 10), (12, 15), (17, 10)], [(4, 19), (20, 19)]],
    "trash": [[(5, 7), (19, 7)], [(9, 7), (9, 4), (15, 4), (15, 7)], [(7, 7), (8, 20), (16, 20), (17, 7)]],
    "back": [[(11, 5), (4, 12), (11, 19)], [(4, 12), (20, 12)]],
    "search": [[(10, 4), (14, 5.5), (16, 10), (14, 14.5), (10, 16), (5.5, 14.5), (4, 10), (5.5, 5.5), (10, 4)], [(14.5, 14.5), (20, 20)]],
    "more": [[(5, 12), (5.2, 12)], [(12, 12), (12.2, 12)], [(19, 12), (19.2, 12)]],
    "mic": [[(9, 5), (10, 3), (14, 3), (15, 5), (15, 11), (14, 13), (10, 13), (9, 11), (9, 5)], [(6, 11), (7, 15), (10, 17), (14, 17), (17, 15), (18, 11)], [(12, 17), (12, 21)], [(8, 21), (16, 21)]],
    "terminal": [[(4, 6), (10, 12), (4, 18)], [(12, 18), (20, 18)]],
    "git": [[(7, 4), (7, 20)], [(7, 14), (17, 10), (17, 8)], [(5, 4), (9, 4)], [(5, 20), (9, 20)], [(15, 8), (19, 8)]],
    "plugin": [[(4, 8), (9, 8), (9, 5.5), (11, 4), (13, 5.5), (13, 8), (18, 8), (18, 13), (20.5, 13), (21.5, 15), (20.5, 17), (18, 17), (18, 20), (4, 20), (4, 8)]],
    "eye": [[(3, 12), (7, 7), (12, 5.5), (17, 7), (21, 12), (17, 17), (12, 18.5), (7, 17), (3, 12)], [(10, 10.5), (12, 9.5), (14, 10.5), (14.5, 12), (14, 13.5), (12, 14.5), (10, 13.5), (9.5, 12), (10, 10.5)]],
    "queue": [[(9, 6), (20, 6)], [(9, 12), (20, 12)], [(9, 18), (20, 18)], [(3.5, 6), (5.5, 6)], [(3.5, 12), (5.5, 12)], [(3.5, 18), (5.5, 18)]],
    "upload": [[(12, 16), (12, 4)], [(7, 9), (12, 4), (17, 9)], [(4, 20), (20, 20)]],
    "at": [[(15.5, 12), (14.5, 14.5), (12, 15.5), (9.5, 14.5), (8.5, 12), (9.5, 9.5), (12, 8.5), (14.5, 9.5), (15.5, 12), (16, 14.5), (18, 15), (20.5, 12), (19, 6.5), (12, 3.5), (5.5, 6), (3.5, 12), (5.5, 18), (12, 20.5), (17, 19.5)]],
    "palette": [[(12, 3), (5.5, 5.5), (3, 12), (5.5, 18.5), (12, 21), (14, 19.5), (13, 16.5), (15, 15), (19, 15.5), (21, 12), (18.5, 5.5), (12, 3)], [(7.5, 11), (7.7, 11)], [(10.5, 7.5), (10.7, 7.5)], [(15, 8), (15.2, 8)]],
    "panel": [[(3, 4), (21, 4), (21, 20), (3, 20), (3, 4)], [(15, 4), (15, 20)]],
}


def _draw(name: str, color: str, size: int) -> QPixmap:
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size * 2 / 24, size * 2 / 24)
    p.setPen(QPen(QColor(color), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    if name == "settings":
        p.drawEllipse(QRectF(9, 9, 6, 6))
        for i in range(8):
            p.save()
            p.translate(12, 12)
            p.rotate(i * 45)
            p.drawLine(QPointF(0, -6.5), QPointF(0, -9.5))
            p.restore()
        p.drawEllipse(QRectF(5.5, 5.5, 13, 13))
    for line in _P.get(name, []):
        path = QPainterPath(QPointF(*line[0]))
        for pt in line[1:]:
            path.lineTo(QPointF(*pt))
        p.drawPath(path)
    p.end()
    return pm


class _Themed(QIconEngine):
    """Draws the icon when it is shown, so it follows the current theme."""

    def __init__(self, name: str, color: str, size: int):
        super().__init__()
        self.args = name, color, size

    def pixmap(self, wanted, mode, state):
        name, color, size = self.args
        pm = _draw(name, theme.c(color), size).scaled(wanted, Qt.AspectRatioMode.KeepAspectRatio,
                                                      Qt.TransformationMode.SmoothTransformation)
        if mode == QIcon.Mode.Disabled:
            faded = QPixmap(pm.size())
            faded.fill(Qt.GlobalColor.transparent)
            p = QPainter(faded)
            p.setOpacity(.4)
            p.drawPixmap(0, 0, pm)
            p.end()
            return faded
        return pm

    def paint(self, painter, rect, mode, state):
        painter.drawPixmap(rect, self.pixmap(rect.size() * 2, mode, state))

    def clone(self):
        return _Themed(*self.args)


def icon(name: str, color: str = "#d6d6d6", size: int = 18) -> QIcon:
    return QIcon(_Themed(name, color, size))
