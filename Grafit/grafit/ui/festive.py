"""Holiday decorations behind the window's content: what belongs to the day (core/holidays.py) falls, rises or
flies by under the text, never over it.

The layer lets every click through. Only the places that changed are repainted, so what lies underneath is not
redrawn as a whole, and nothing moves while the window cannot be seen or you are working in another program."""
import datetime
import math
import random
import time

from PyQt6.QtCore import QPointF, QRect, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPen, QRegion
from PyQt6.QtWidgets import QApplication, QWidget

from . import festive_art, theme
from ..core import holidays

AUTO, OFF = "auto", "off"
FRAME_MS = {30: 33, 60: 16}     # frames a second -> timer interval; 60 is smoother and costs twice the work
TICK_MS = FRAME_MS[30]
STEP = 0.066                    # speeds below are "per STEP seconds", so they do not depend on the frame rate
GARLAND_GAP = 46
GARLAND_H = 20
FLYER_Y = 60                    # below the top bar of the window
FLYER_EVERY = 45.0              # seconds
COUNT = {"fall": 16, "rise": 12, "burst": 0, "still": 9}
FLAKES = 24                     # snowflakes are small, so a few more of them
AMOUNT = (5, 300)               # the setting, in percent
USUAL = 25                      # where the slider stands at first
FULL = 3.75                     # at 100% this many times the counts above (80% is already three times)


def amount_of(value) -> int:
    try:
        return max(AMOUNT[0], min(AMOUNT[1], int(value)))
    except (TypeError, ValueError):
        return USUAL


def saved_amount(data: dict) -> int:
    """The setting; 0.29.0 kept it on another scale (100 was the usual, 300 the most)."""
    if "festive_level" in data:
        return amount_of(data["festive_level"])
    old = data.get("festive_amount")
    return amount_of(round(old / FULL)) if isinstance(old, (int, float)) else USUAL


def saved_fps(data: dict) -> int:
    return 60 if data.get("festive_fps") == 60 else 30


def chosen(choice: str, today: datetime.date | None = None):
    """The holiday to show: the day's own ("auto"), a picked one, or None."""
    if choice == OFF:
        return None
    if choice in holidays.ALL:
        return holidays.ALL[choice]
    if choice == "on":                                   # saved by 0.25.0
        return holidays.ALL["christmas"]
    return holidays.on(today or datetime.date.today())


class Festive(QWidget):
    def __init__(self, host: QWidget, choice: str = AUTO, amount: int = USUAL, fps: int = 30):
        super().__init__(host)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.random = random.Random()
        self.holiday = None
        self.choice = choice
        self.amount = amount_of(amount)
        self.items = []                  # dicts: x, y, vx, vy, size, phase, shape, colour, life
        self.time = 0.0
        self.flyer = None                # x of the sleigh, bunny or ghost while it crosses
        self.next_flyer = 8.0
        self.next_burst = 0.5
        self.day = None
        self.enabled = False
        self.timer = QTimer(self)
        self.set_fps(fps)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)      # a coarse one is uneven enough to be seen
        self.timer.timeout.connect(self._frame)
        self.last = 0.0
        self.midnight = QTimer(self)
        self.midnight.timeout.connect(self._new_day)
        self.midnight.start(60_000)
        self.set_choice(choice)

    def set_fps(self, fps: int):
        self.timer.setInterval(FRAME_MS.get(fps, TICK_MS))

    def hold(self, wait: bool):
        """Stand still while the model works: the processor is its own then."""
        if wait:
            self.timer.stop()
        elif self.enabled and not self.timer.isActive():
            self.last = time.monotonic()
            self.timer.start()

    def set_choice(self, choice: str):
        self.choice, self.day = choice, datetime.date.today()
        self.holiday = chosen(choice, self.day)
        self.enabled = self.holiday is not None
        self.items, self.flyer, self.next_flyer = [], None, self.time + 8
        self.next_burst = self.time + .3
        self.setVisible(self.enabled)
        self.place()
        if self.enabled:
            self.timer.start()
        else:
            self.timer.stop()

    def _new_day(self):
        """The program may stay open over midnight."""
        if datetime.date.today() != self.day:
            self.set_choice(self.choice)

    def place(self):
        host = self.parentWidget()
        if host.layout() is not None:        # a strip of its own for the garland, so it covers nothing
            hung = self.enabled and self.holiday.garland != "none"
            host.layout().setContentsMargins(0, GARLAND_H if hung else 0, 0, 0)
        self.setGeometry(host.rect())
        self.lower()

    # ---------- movement
    def _item(self, anywhere: bool) -> dict:
        r, h = self.random, self.holiday
        size = r.choice((1.8, 2.6, 3.6, 4.6, 6.5) if h.shapes == ("flake",) else (6, 7, 8, 9, 11))
        width, height = max(1, self.width()), max(1, self.height())
        speed = 0.7 + size * 0.22
        item = {"x": r.uniform(0, width), "size": size, "phase": r.uniform(0, 6.28), "life": None, "vx": 0.0,
                "shape": r.choice(h.shapes), "colour": r.choice(h.colours)}
        if h.motion == "still":                  # candles stand along the bottom edge, evenly
            item.update(x=(len(self.items) + .5) * width / self.wanted(), size=11.0, vy=0.0, y=height - 16.0)
        elif h.motion == "rise":
            item.update(vy=-speed, y=r.uniform(0, height) if anywhere else height + 24)
        else:
            item.update(vy=speed, y=r.uniform(0, height) if anywhere else r.uniform(-30, -10))
        return item

    def _burst(self):
        """One firework."""
        r = self.random
        x, y = r.uniform(.1, .9) * self.width(), r.uniform(.12, .5) * self.height()
        colour = r.choice(self.holiday.colours)
        sparks = max(8, round(32 * FULL * self.amount / 100))
        for k in range(sparks):
            a, speed = k * math.tau / sparks, r.uniform(2.6, 6.0)
            self.items.append({"x": x, "y": y, "vx": math.cos(a) * speed, "vy": math.sin(a) * speed, "size": 7.0,
                               "phase": 0.0, "shape": "spark", "colour": colour, "life": r.randint(14, 24)})

    @staticmethod
    def _rect(item: dict) -> QRect:
        dot = item.get("shape") in ("flake", "spark")    # a dot needs a much smaller piece of the window redrawn
        s = item["size"] * .5 + 2 if dot else item["size"] * 2.4
        return QRect(int(item["x"] - s), int(item["y"] - s), int(s * 2) + 2, int(s * 2) + 2)

    def _flyer_rect(self) -> QRect:
        width = festive_art.FLYERS[self.holiday.flyer][1]
        return QRect(int(self.flyer) - 6, FLYER_Y - 24, width + 16, 72)

    def wanted(self) -> int:
        h = self.holiday
        usual = FLAKES if h.shapes == ("flake",) else COUNT[h.motion]
        return max(1, round(usual * FULL * self.amount / 100)) if usual else 0

    def set_amount(self, percent: int):
        self.amount = amount_of(percent)
        if self.holiday is None or self.holiday.motion == "burst":
            return                               # fireworks take it into account as they go
        if self.holiday.motion == "still":
            self.items = []                      # candles are spread again
        del self.items[self.wanted():]
        while len(self.items) < self.wanted():
            self.items.append(self._item(True))
        self.update()

    def _move(self, dirty: QRegion, step: float) -> QRegion:
        h = self.holiday
        if h.motion == "burst":
            if self.time >= self.next_burst:
                self._burst()
                self.next_burst = self.time + self.random.uniform(.5, 1.3)
        else:
            while len(self.items) < self.wanted():     # only what is missing: the others keep their places
                self.items.append(self._item(True))
        for i, it in enumerate(self.items):
            dirty += self._rect(it)
            if h.motion == "still":
                it["phase"] += .12 * step
            elif it["life"] is not None:                 # a spark slows down, drops and goes out
                it["life"] -= step
                slow = .93 ** step
                it["vx"], it["vy"] = it["vx"] * slow, it["vy"] * slow + .14 * step
                it["x"], it["y"] = it["x"] + it["vx"] * step, it["y"] + it["vy"] * step
            else:
                it["phase"] += .05 * step
                it["x"] += math.sin(self.time * 1.3 + it["phase"]) * .6 * step
                it["y"] += it["vy"] * step
                if it["y"] > self.height() + 30 or it["y"] < -40:
                    it = self.items[i] = self._item(False)
            dirty += self._rect(it)
        self.items = [it for it in self.items if it["life"] is None or it["life"] > 0]
        return dirty

    def _frame(self):
        """One frame of the timer: things move as far as the time that really passed, so a late frame
        does not slow them down and an early one does not make them jump."""
        now = time.monotonic()
        passed, self.last = now - self.last, now
        self.tick(max(.01, min(passed, .1)))            # after a pause: go on, do not leap

    def tick(self, passed: float = TICK_MS / 1000):
        window = self.window()
        away = QApplication.applicationState() == Qt.ApplicationState.ApplicationInactive
        if not self.enabled or not self.isVisible() or window.isMinimized() or away or self.width() < 50:
            return
        # no event filter on the window: it could still be called while the window is being destroyed
        if self.size() != self.parentWidget().size():
            self.place()
        step = passed / STEP
        blink = int(self.time * 2)
        self.time += passed
        dirty = self._move(QRegion(), step)
        if self.holiday.flyer:
            if self.flyer is None and self.time >= self.next_flyer:
                self.flyer = float(-festive_art.FLYERS[self.holiday.flyer][1])
            if self.flyer is not None:
                dirty += self._flyer_rect()
                self.flyer += 8 * step
                dirty += self._flyer_rect()
                if self.flyer > self.width():
                    self.flyer, self.next_flyer = None, self.time + FLYER_EVERY
        if int(self.time * 2) != blink:                        # the lights change twice a second
            dirty += QRect(0, 0, self.width(), GARLAND_H)
        self.update(dirty)

    # ---------- drawing
    @staticmethod
    def _ink(name: str, alpha: int, light: bool) -> QColor:
        colour = QColor(name)
        if light and colour.lightness() > 215:               # white does not show on a light theme
            colour = QColor("#8fb3d9")
        colour.setAlpha(alpha)
        return colour

    def paintEvent(self, e):
        h = self.holiday
        if h is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        light = QColor(theme.c("#1a1a1a")).lightness() > 128
        festive_art.garland(p, h.garland, self.width(), GARLAND_GAP, h.colours, int(self.time * 2), light)
        if self.flyer is not None:
            festive_art.FLYERS[h.flyer][0](p, self.flyer, FLYER_Y, self.time, light)
        dots = {}                        # flakes and sparks are plain dots: all alike are drawn in one go
        for it in self.items:
            if it["life"] is not None:                   # sixteen steps of fading are enough
                alpha = max(0, min(255, int(it["life"] * 18))) | 15
            else:
                alpha = 255 if it["shape"] == "candle" else min(225, 110 + int(it["size"] * 24))
            if it["shape"] in ("flake", "spark"):
                dots.setdefault((it["colour"], alpha, it["size"]), []).append(QPointF(it["x"], it["y"]))
                continue
            colour = self._ink(it["colour"], alpha, light)
            p.save()
            p.translate(QPointF(it["x"], it["y"]))
            festive_art.shape(p, it["shape"], it["size"], colour, it["phase"])
            p.restore()
        for (name, alpha, size), places in dots.items():
            p.setPen(QPen(self._ink(name, alpha, light), size * .9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPoints(places)
