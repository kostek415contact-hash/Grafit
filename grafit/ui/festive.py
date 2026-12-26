"""Christmas decorations over the window: falling snow, a string of lights and, now and then, a sleigh.

The layer lets every click through. Only the places that changed are repainted, so what lies underneath is not
redrawn as a whole, and nothing moves while the window cannot be seen or you are working in another program."""
import datetime
import math
import random

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QRegion
from PyQt6.QtWidgets import QApplication, QWidget

from . import theme

AUTO, ON, OFF = "auto", "on", "off"
TICK_MS = 66
FLAKES = 55
LIGHTS_GAP = 46                 # pixels between two bulbs
BULBS = ("#e0313f", "#f2b632", "#3fb56b", "#3f8fe0", "#d96fd0")
GARLAND_H = 18
SLEIGH_Y = 60                   # below the top bar of the window
SLEIGH_EVERY = 45.0             # seconds
SLEIGH_W, SLEIGH_H = 190, 46


def in_season(today: datetime.date) -> bool:
    return today.month == 12 or (today.month == 1 and today.day <= 6)


def wanted(choice: str, today: datetime.date | None = None) -> bool:
    return choice == ON or (choice != OFF and in_season(today or datetime.date.today()))


class Festive(QWidget):
    def __init__(self, host: QWidget, choice: str = AUTO):
        super().__init__(host)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.random = random.Random()
        self.flakes = []                    # [x, y, size, fall speed, sway phase]
        self.time = 0.0
        self.sleigh = None                  # x of the sleigh while it flies
        self.next_sleigh = 8.0
        self.enabled = False
        self.timer = QTimer(self)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self.tick)
        self.set_choice(choice)

    def set_choice(self, choice: str):
        self.enabled = wanted(choice)
        self.setVisible(self.enabled)
        if self.enabled:
            self.place()
            self.timer.start()
        else:
            self.timer.stop()

    def place(self):
        self.setGeometry(self.parentWidget().rect())
        self.raise_()

    # ---------- movement
    def _flake(self, top: bool) -> list:
        r = self.random
        size = r.choice((1.4, 1.8, 2.2, 2.6, 3.4, 4.6))
        return [r.uniform(0, max(1, self.width())), r.uniform(-20, 0) if top else r.uniform(0, max(1, self.height())),
                size, 0.35 + size * 0.28, r.uniform(0, 6.28)]

    @staticmethod
    def _flake_rect(flake: list) -> QRect:
        x, y, size = flake[:3]
        return QRect(int(x - size) - 2, int(y - size) - 2, int(size * 2) + 5, int(size * 2) + 5)

    def _sleigh_rect(self) -> QRect:
        return QRect(int(self.sleigh) - 4, SLEIGH_Y - 16, SLEIGH_W + 8, SLEIGH_H + 24)

    def tick(self):
        window = self.window()
        away = QApplication.applicationState() == Qt.ApplicationState.ApplicationInactive
        if not self.isVisible() or window.isMinimized() or away or self.width() < 50:
            return
        # no event filter on the window: it could still be called while the window is being destroyed
        if self.size() != self.parentWidget().size():
            self.place()
        elif self.parentWidget().children()[-1] is not self:   # a page or card opened after us
            self.raise_()
        self.time += TICK_MS / 1000
        dirty = QRegion()
        if len(self.flakes) != FLAKES:
            self.flakes = [self._flake(False) for _ in range(FLAKES)]
        for i, f in enumerate(self.flakes):
            dirty += self._flake_rect(f)
            f[0] += math.sin(self.time * 1.3 + f[4]) * 0.6
            f[1] += f[3] * 1.3
            if f[1] > self.height() + 6:
                f = self.flakes[i] = self._flake(True)
            dirty += self._flake_rect(f)
        if self.sleigh is None and self.time >= self.next_sleigh:
            self.sleigh = float(-SLEIGH_W)
        if self.sleigh is not None:
            dirty += self._sleigh_rect()
            self.sleigh += 8
            dirty += self._sleigh_rect()
            if self.sleigh > self.width():
                self.sleigh, self.next_sleigh = None, self.time + SLEIGH_EVERY
        if int(self.time * 1000) % 500 < TICK_MS:              # the lights change twice a second
            dirty += QRect(0, 0, self.width(), GARLAND_H)
        self.update(dirty)

    # ---------- drawing
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        light = QColor(theme.c("#1a1a1a")).lightness() > 128
        self._lights(p, light)
        if self.sleigh is not None:
            self._sleigh(p, light)
        snow = QColor("#8fb3d9" if light else "#ffffff")      # white snow does not show on a light theme
        p.setPen(Qt.PenStyle.NoPen)
        for x, y, size, _speed, _phase in self.flakes:
            snow.setAlpha(min(220, 80 + int(size * 32)))
            p.setBrush(snow)
            p.drawEllipse(QPointF(x, y), size, size)

    def _lights(self, p: QPainter, light: bool):
        step = int(self.time * 2)
        wire = QPainterPath(QPointF(0, 1))
        n = self.width() // LIGHTS_GAP + 1
        for i in range(n):
            wire.quadTo(QPointF(i * LIGHTS_GAP + LIGHTS_GAP / 2, 9), QPointF((i + 1) * LIGHTS_GAP, 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#3c6b47" if light else "#2f5c3c"), 1.6))
        p.drawPath(wire)
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(n):
            x = i * LIGHTS_GAP + LIGHTS_GAP / 2
            colour = QColor(BULBS[i % len(BULBS)])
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

    def _sleigh(self, p: QPainter, light: bool):
        """Two reindeer and a sleigh, as a silhouette, gently rising and falling."""
        x, y = self.sleigh, SLEIGH_Y + math.sin(self.time * 3) * 4
        ink = QColor("#5a4632" if light else "#e9dcc3")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#c8323f"))                          # the sleigh
        body = QPainterPath(QPointF(x, y + 10))
        body.lineTo(x + 8, y + 28)
        body.lineTo(x + 40, y + 28)
        body.quadTo(x + 50, y + 24, x + 46, y + 14)
        body.lineTo(x + 18, y + 18)
        body.closeSubpath()
        p.drawPath(body)
        p.setBrush(QColor("#d94b57"))
        p.drawEllipse(QPointF(x + 25, y + 8), 8, 9)            # the driver
        p.setBrush(QColor("#f3ded0"))
        p.drawEllipse(QPointF(x + 28, y - 3), 4.5, 4.5)
        p.setBrush(QColor("#f4f4f4"))
        p.drawEllipse(QPointF(x + 30, y + 1), 4.5, 3.5)        # beard
        p.setBrush(QColor("#d94b57"))
        hat = QPainterPath(QPointF(x + 23, y - 5))
        hat.lineTo(x + 30, y - 7)
        hat.lineTo(x + 17, y - 12)
        hat.closeSubpath()
        p.drawPath(hat)
        p.setBrush(QColor("#f4f4f4"))
        p.drawEllipse(QPointF(x + 17, y - 12), 2.4, 2.4)
        p.setPen(QPen(ink, 1.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(x + 2, y + 34), QPointF(x + 44, y + 34))      # runner
        p.drawArc(QRectF(x + 36, y + 22, 16, 12), -90 * 16, 160 * 16)
        p.drawLine(QPointF(x + 14, y + 28), QPointF(x + 14, y + 34))
        p.drawLine(QPointF(x + 36, y + 28), QPointF(x + 36, y + 34))
        p.setPen(QPen(ink, 1.0))
        p.drawLine(QPointF(x + 46, y + 14), QPointF(x + 172, y + 14))    # reins
        for k, dx in enumerate((82, 140)):
            swing = math.sin(self.time * 11 + k * 1.6) * 5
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
        p.setBrush(QColor("#ff4d4d"))
        p.drawEllipse(QPointF(x + 163, y + 9), 2.2, 2.2)       # the first one's red nose
