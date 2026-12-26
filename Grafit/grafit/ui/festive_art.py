"""The shapes of the holiday decorations. Each is drawn around (0, 0) in a box of about 2*size."""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen

GREEN, WAX = QColor("#3f7d3a"), QColor("#e9e2d0")


def _poly(p: QPainter, points: list):
    path = QPainterPath(QPointF(*points[0]))
    for point in points[1:]:
        path.lineTo(QPointF(*point))
    path.closeSubpath()
    p.drawPath(path)


def _star(s: float, arms: int = 5) -> list:
    return [(math.cos(math.pi * i / arms - math.pi / 2) * (s if i % 2 == 0 else s * .45),
             math.sin(math.pi * i / arms - math.pi / 2) * (s if i % 2 == 0 else s * .45)) for i in range(arms * 2)]


def shape(p: QPainter, name: str, s: float, colour: QColor, phase: float):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(colour)
    dot = lambda x, y, rx, ry=None: p.drawEllipse(QPointF(x, y), rx, rx if ry is None else ry)
    if name in ("flake", "spark"):
        dot(0, 0, s * .45)
    elif name == "star":
        _poly(p, _star(s))
    elif name == "crown":
        _poly(p, [(-s, s * .6), (-s, -s * .5), (-s * .4, 0), (0, -s * .8), (s * .4, 0), (s, -s * .5), (s, s * .6)])
    elif name == "heart":
        path = QPainterPath(QPointF(0, s))
        path.cubicTo(-s * 1.6, -s * .1, -s * .7, -s * 1.2, 0, -s * .35)
        path.cubicTo(s * .7, -s * 1.2, s * 1.6, -s * .1, 0, s)
        p.drawPath(path)
    elif name == "flower":
        for k in range(5):
            a = k * 2 * math.pi / 5 + phase
            dot(math.cos(a) * s * .55, math.sin(a) * s * .55, s * .42)
        p.setBrush(QColor("#f6e27a"))
        dot(0, 0, s * .32)
    elif name in ("petal", "leaf"):
        p.rotate(phase * 57)
        dot(0, 0, s * .95, s * .45)
        if name == "leaf":
            p.setPen(QPen(GREEN.darker(140), 1))
            p.drawLine(QPointF(-s, 0), QPointF(s, 0))
    elif name == "egg":
        dot(0, 0, s * .72, s * .98)
        p.setPen(QPen(QColor("#ffffff"), max(1.0, s * .16)))
        p.drawPolyline([QPointF(x * s * .22, (-1) ** x * s * .14) for x in range(-3, 4)])
    elif name == "drop":
        path = QPainterPath(QPointF(0, -s))
        path.cubicTo(s * .2, -s * .5, s * .7, 0, s * .6, s * .35)
        path.arcTo(QRectF(-s * .6, -s * .25, s * 1.2, s * 1.2), 0, -180)
        path.cubicTo(-s * .7, 0, -s * .2, -s * .5, 0, -s)
        p.drawPath(path)
    elif name == "donut":
        dot(0, 0, s, s * .85)
        p.setBrush(QColor("#f3a7c3"))
        dot(0, -s * .2, s * .78, s * .48)
    elif name == "confetti":
        p.rotate(phase * 90)
        p.drawRect(QRectF(-s * .45, -s * .8, s * .9, s * 1.6))
    elif name == "balloon":
        dot(0, -s * .2, s * .75, s * .9)
        _poly(p, [(0, s * .65), (-s * .18, s * .9), (s * .18, s * .9)])
        p.setPen(QPen(QColor("#8d8d8d"), 1))
        p.drawLine(QPointF(0, s * .9), QPointF(math.sin(phase) * s * .4, s * 2))
    elif name == "gift":
        p.drawRect(QRectF(-s * .8, -s * .55, s * 1.6, s * 1.35))
        p.setBrush(QColor("#f6e27a"))
        p.drawRect(QRectF(-s * .14, -s * .55, s * .28, s * 1.35))
        dot(-s * .28, -s * .75, s * .28, s * .2)
        dot(s * .28, -s * .75, s * .28, s * .2)
    elif name == "bat":
        flap = math.sin(phase * 6) * s * .35
        _poly(p, [(0, -s * .2), (s * .5, -s * .5 - flap), (s * 1.4, -s * .3 - flap), (s * .9, s * .1),
                  (s * .4, 0), (0, s * .4), (-s * .4, 0), (-s * .9, s * .1), (-s * 1.4, -s * .3 - flap),
                  (-s * .5, -s * .5 - flap)])
    elif name == "pumpkin":
        p.setBrush(QColor("#e8892b"))
        for x in (-s * .45, s * .45, 0):
            dot(x, 0, s * .6, s * .75)
        p.setBrush(GREEN)
        p.drawRect(QRectF(-s * .1, -s, s * .2, s * .35))
        p.setBrush(QColor("#2b1a0a"))
        _poly(p, [(-s * .45, -s * .15), (-s * .15, -s * .15), (-s * .3, -s * .4)])
        _poly(p, [(s * .45, -s * .15), (s * .15, -s * .15), (s * .3, -s * .4)])
        _poly(p, [(-s * .5, s * .2), (0, s * .45), (s * .5, s * .2), (0, s * .3)])
    elif name == "candle":                                    # a grave candle: glass, lid and flame
        glow = QColor(colour)
        glow.setAlpha(40)
        p.setBrush(glow)
        dot(0, -s * .6, s * 1.3)
        red = QColor("#9e2b25")
        red.setAlpha(230)
        p.setBrush(red)
        p.drawRoundedRect(QRectF(-s * .55, -s * .2, s * 1.1, s * 1.3), s * .15, s * .15)
        p.setBrush(WAX)
        p.drawRect(QRectF(-s * .65, -s * .34, s * 1.3, s * .18))
        p.setBrush(colour)
        lean = math.sin(phase * 3) * s * .08
        path = QPainterPath(QPointF(lean, -s * 1.15))
        path.quadTo(s * .34, -s * .55, 0, -s * .38)
        path.quadTo(-s * .34, -s * .55, lean, -s * 1.15)
        p.drawPath(path)
    elif name == "bolt":
        _poly(p, [(s * .25, -s), (-s * .55, s * .15), (-s * .05, s * .15), (-s * .3, s), (s * .6, -s * .2),
                  (s * .08, -s * .2)])
    elif name == "paw":
        dot(0, s * .3, s * .5, s * .4)
        for x, y in ((-s * .65, -s * .15), (-s * .25, -s * .55), (s * .25, -s * .55), (s * .65, -s * .15)):
            dot(x, y, s * .2, s * .25)
    elif name == "pizza":
        _poly(p, [(-s * .8, -s * .6), (s * .8, -s * .6), (0, s)])
        p.setBrush(QColor("#b5742f"))
        p.drawRoundedRect(QRectF(-s * .9, -s * .85, s * 1.8, s * .32), s * .15, s * .15)
        p.setBrush(QColor("#c0392b"))
        for x, y in ((-s * .3, -s * .25), (s * .3, -s * .2), (0, s * .3)):
            dot(x, y, s * .17)
    elif name == "block":                                     # a piece of chocolate, a wagon
        p.drawRoundedRect(QRectF(-s * .75, -s * .75, s * 1.5, s * 1.5), s * .2, s * .2)
        p.setBrush(colour.lighter(125))
        p.drawRoundedRect(QRectF(-s * .45, -s * .45, s * .9, s * .9), s * .12, s * .12)
    elif name == "cup":
        p.drawRoundedRect(QRectF(-s * .65, -s * .2, s * 1.1, s * .95), s * .25, s * .25)
        p.setPen(QPen(colour, max(1.0, s * .16)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(s * .25, -s * .05, s * .55, s * .55), -90 * 16, 180 * 16)
        for x in (-s * .3, s * .15):
            steam = QPainterPath(QPointF(x, -s * .4))
            steam.cubicTo(x + s * .3, -s * .65, x - s * .3, -s * .8, x, -s * 1.05)
            p.drawPath(steam)
    elif name == "apple":
        dot(-s * .25, s * .1, s * .55, s * .65)
        dot(s * .25, s * .1, s * .55, s * .65)
        p.setBrush(GREEN)
        dot(s * .25, -s * .7, s * .3, s * .16)
    elif name == "sun":
        dot(0, 0, s * .5)
        p.setPen(QPen(colour, max(1.0, s * .16)))
        for n in range(8):
            a = n * math.pi / 4 + phase * .2
            p.drawLine(QPointF(math.cos(a) * s * .7, math.sin(a) * s * .7), QPointF(math.cos(a) * s, math.sin(a) * s))
    elif name == "bee":
        dot(0, 0, s * .7, s * .48)
        p.setBrush(QColor("#2b2b2b"))
        for x in (-s * .2, s * .2):
            p.drawRect(QRectF(x - s * .08, -s * .44, s * .16, s * .88))
        dot(s * .75, 0, s * .22)
        p.setBrush(QColor(255, 255, 255, 190))
        flap = .22 + .12 * abs(math.sin(phase * 6))
        dot(-s * .25, -s * .55, s * .28, s * flap)
        dot(s * .25, -s * .55, s * .28, s * flap)
    elif name == "smile":
        dot(0, 0, s * .85)
        p.setBrush(QColor("#3a2e00"))
        dot(-s * .3, -s * .22, s * .11, s * .16)
        dot(s * .3, -s * .22, s * .11, s * .16)
        p.setPen(QPen(QColor("#3a2e00"), max(1.0, s * .13)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(-s * .5, -s * .35, s, s * .85), 200 * 16, 140 * 16)
    elif name == "envelope":
        p.drawRoundedRect(QRectF(-s * .85, -s * .55, s * 1.7, s * 1.1), s * .1, s * .1)
        p.setPen(QPen(QColor("#8a6b52"), max(1.0, s * .11)))
        p.drawLine(QPointF(-s * .8, -s * .5), QPointF(0, s * .1))
        p.drawLine(QPointF(0, s * .1), QPointF(s * .8, -s * .5))
    elif name == "book":
        p.drawRoundedRect(QRectF(-s * .65, -s * .8, s * 1.3, s * 1.6), s * .12, s * .12)
        p.setBrush(QColor("#f4f4f4"))
        p.drawRect(QRectF(-s * .42, -s * .66, s * .93, s * 1.32))
        p.setBrush(colour)
        p.drawRect(QRectF(-s * .42, -s * .66, s * .14, s * 1.32))
    elif name == "moon":
        path, bite = QPainterPath(), QPainterPath()
        path.addEllipse(QPointF(0, 0), s * .85, s * .85)
        bite.addEllipse(QPointF(s * .4, -s * .25), s * .75, s * .75)
        p.drawPath(path.subtracted(bite))
    else:                                                     # "question", "pi" and "bit": a character
        font = QFont(p.font())
        font.setPixelSize(int(s * 2.2))
        font.setBold(True)
        p.setFont(font)
        p.setPen(colour)
        text = {"question": "?", "pi": "π"}.get(name) or "01"[int(phase * 10) % 2]
        p.drawText(QRectF(-s, -s * 1.3, s * 2, s * 2.6), Qt.AlignmentFlag.AlignCenter, text)


def garland(p: QPainter, kind: str, width: int, gap: int, colours: tuple, step: int, light: bool):
    """Lights or little flags along the top edge."""
    if kind == "none":
        return
    n = width // gap + 1
    wire = QPainterPath(QPointF(0, 1))
    for i in range(n):
        wire.quadTo(QPointF(i * gap + gap / 2, 9), QPointF((i + 1) * gap, 1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor("#3c6b47" if kind == "lights" else "#8d8d8d"), 1.4))
    p.drawPath(wire)
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(n):
        x = i * gap + gap / 2
        if kind == "flags":
            p.setBrush(QColor(colours[i % len(colours)]))
            _poly(p, [(x - 7, 5), (x + 7, 5), (x, 17)])
            continue
        colour = QColor(("#e0313f", "#f2b632", "#3fb56b", "#3f8fe0", "#d96fd0")[i % 5])
        lit = (i + step) % 3 != 0
        if lit:
            glow = QColor(colour)
            glow.setAlpha(55)
            p.setBrush(glow)
            p.drawEllipse(QPointF(x, 10), 6, 7)
        p.setBrush(colour if lit else colour.darker(220))
        p.drawEllipse(QPointF(x, 10), 2.6, 3.8)
        p.setBrush(QColor("#8a8f7a"))
        p.drawRect(QRectF(x - 1.5, 4.5, 3, 2.5))


def sleigh(p: QPainter, x: float, y: float, time: float, light: bool):
    """Two reindeer and a sleigh, as a silhouette."""
    ink = QColor("#5a4632" if light else "#e9dcc3")
    dot = lambda cx, cy, rx, ry, colour: (p.setBrush(QColor(colour)), p.drawEllipse(QPointF(x + cx, y + cy), rx, ry))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#c8323f"))
    body = QPainterPath(QPointF(x, y + 10))
    body.lineTo(x + 8, y + 28)
    body.lineTo(x + 40, y + 28)
    body.quadTo(x + 50, y + 24, x + 46, y + 14)
    body.lineTo(x + 18, y + 18)
    body.closeSubpath()
    p.drawPath(body)
    dot(25, 8, 8, 9, "#d94b57")                # the driver
    dot(28, -3, 4.5, 4.5, "#f3ded0")
    dot(30, 1, 4.5, 3.5, "#f4f4f4")            # beard
    p.setBrush(QColor("#d94b57"))
    _poly(p, [(x + 23, y - 5), (x + 30, y - 7), (x + 17, y - 12)])
    dot(17, -12, 2.4, 2.4, "#f4f4f4")
    p.setPen(QPen(ink, 1.8))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawLine(QPointF(x + 2, y + 34), QPointF(x + 44, y + 34))
    p.drawArc(QRectF(x + 36, y + 22, 16, 12), -90 * 16, 160 * 16)
    p.drawLine(QPointF(x + 14, y + 28), QPointF(x + 14, y + 34))
    p.drawLine(QPointF(x + 36, y + 28), QPointF(x + 36, y + 34))
    p.setPen(QPen(ink, 1.0))
    p.drawLine(QPointF(x + 46, y + 14), QPointF(x + 172, y + 14))
    for k, dx in enumerate((82, 140)):
        swing = math.sin(time * 11 + k * 1.6) * 5
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ink)
        p.drawEllipse(QPointF(x + dx, y + 18), 13, 7)
        p.drawEllipse(QPointF(x + dx + 16, y + 8), 6, 5)
        p.setPen(QPen(ink, 2.2))
        p.drawLine(QPointF(x + dx + 8, y + 15), QPointF(x + dx + 14, y + 10))
        for leg, way in ((-9, 1), (-5, -1), (6, -1), (10, 1)):
            p.drawLine(QPointF(x + dx + leg, y + 22), QPointF(x + dx + leg + swing * way, y + 34))
        p.setPen(QPen(ink, 1.2))
        for tip in ((13, -5), (20, -6), (23, -1)):
            p.drawLine(QPointF(x + dx + 16, y + 4), QPointF(x + dx + tip[0], y + tip[1]))
    p.setPen(Qt.PenStyle.NoPen)
    dot(163, 9, 2.2, 2.2, "#ff4d4d")           # the first one's red nose


def bunny(p: QPainter, x: float, y: float, time: float, light: bool):
    y -= abs(math.sin(time * 5)) * 16          # hopping
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#8a6b52" if light else "#e9dcc3"))
    for cx, cy, rx, ry in ((24, 26, 17, 11), (42, 16, 9, 8), (40, 2, 3, 10), (47, 3, 3, 9), (16, 34, 10, 4),
                           (38, 34, 5, 4)):
        p.drawEllipse(QPointF(x + cx, y + cy), rx, ry)
    p.setBrush(QColor("#ffffff"))
    p.drawEllipse(QPointF(x + 6, y + 24), 5, 5)
    p.setBrush(QColor("#2b1a0a"))
    p.drawEllipse(QPointF(x + 45, y + 14), 1.6, 1.6)


def ghost(p: QPainter, x: float, y: float, time: float, light: bool):
    y += math.sin(time * 4) * 6
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(120, 130, 150, 200) if light else QColor(240, 244, 255, 200))
    path = QPainterPath(QPointF(x, y + 36))
    path.cubicTo(x - 2, y - 6, x + 34, y - 6, x + 32, y + 36)
    for i in range(3, 0, -1):
        path.quadTo(x + i * 10.7 - 5, y + 28, x + (i - 1) * 10.7, y + 36)
    p.drawPath(path)
    p.setBrush(QColor("#15161a"))
    p.drawEllipse(QPointF(x + 11, y + 13), 3, 4)
    p.drawEllipse(QPointF(x + 21, y + 13), 3, 4)


FLYERS = {"sleigh": (sleigh, 190), "bunny": (bunny, 56), "ghost": (ghost, 36)}     # drawing, width
