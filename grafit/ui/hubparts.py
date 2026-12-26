"""Pieces shared by the model hub and the plugin centre: cards, pictures, chips and the two-part switch."""
import zlib

from PyQt6 import sip
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QImage, QPainter, QPainterPath, QPixmap, QTextDocument
from PyQt6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout,
                             QTextBrowser, QWidget)

from ..extensions import hubnet, model_pages
from .modelcards import AVATARS, Card


def label(text: str, name: str = "", wrap: bool = False) -> QLabel:
    w = QLabel(text, objectName=name)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setWordWrap(wrap)
    return w


def button(text: str, slot, name: str = "chip", tip: str = "") -> QPushButton:
    b = QPushButton(text, objectName=name)
    b.setToolTip(tip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(lambda _=False: slot())
    return b


def scroller() -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    return area


def background(owner, then, fn, *args):
    """Run fn in a thread; `then(result, error)` only if the widget asking is still there."""
    task = hubnet.Task(fn, *args)
    task.done.connect(lambda result, error: None if sip.isdeleted(owner) else then(result, error))
    task.start()


class Avatar(QLabel):
    """A letter on a colour, replaced by the author's picture once it is downloaded."""
    pictures = {}          # org -> QPixmap or None
    waiting = {}           # org -> labels waiting for it

    def __init__(self, name: str, org: str = "", size: int = 40):
        super().__init__((name[:1] or "?").upper())
        self.size_ = size
        self.org = org
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background: %s; color: #ffffff; border-radius: %dpx; font-weight: 700; font-size: %dpx;"
                           % (AVATARS[zlib.crc32((org or name).encode()) % len(AVATARS)], size // 4, size * 2 // 5))
        if not org:
            return
        if org in self.pictures:
            self._show(self.pictures[org])
            return
        queue = self.waiting.setdefault(org, [])
        queue.append(self)
        if len(queue) == 1:
            task = hubnet.Task(model_pages.avatar, org)
            task.done.connect(lambda path, _error, org=org: Avatar.arrived(org, path))
            task.start()

    @classmethod
    def arrived(cls, org: str, path):
        pm = QPixmap(path) if path else QPixmap()
        cls.pictures[org] = None if pm.isNull() else pm
        for w in cls.waiting.pop(org, []):
            if not sip.isdeleted(w):
                w._show(cls.pictures[org])

    def _show(self, pm):
        if pm is None:
            return
        side = self.size_ * 2
        out = QPixmap(side, side)
        out.fill(Qt.GlobalColor.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(0, 0, side, side, side / 4, side / 4)
        p.setClipPath(clip)
        p.drawPixmap(0, 0, pm.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                     Qt.TransformationMode.SmoothTransformation))
        p.end()
        out.setDevicePixelRatio(2)
        self.setStyleSheet("background: transparent;")
        self.setPixmap(out)


def hub_card(clicked=None) -> tuple:
    frame = Card(objectName="hubcard")
    v = QVBoxLayout(frame)
    v.setContentsMargins(12, 11, 12, 11)
    v.setSpacing(4)
    if clicked:
        frame.setCursor(Qt.CursorShape.PointingHandCursor)
        frame.clicked.connect(clicked)
    return frame, v


class Grid(QWidget):
    """Cards in two columns, one when the window is narrow."""

    def __init__(self, cards: list, wide: int = 760):
        super().__init__()
        self.cards, self.wide, self.columns = cards, wide, 0
        self.layout_ = QGridLayout(self)
        self.layout_.setContentsMargins(0, 0, 0, 0)
        self.layout_.setSpacing(8)
        self._place(2)

    def _place(self, columns: int):
        if columns == self.columns:
            return
        self.columns = columns
        for i, c in enumerate(self.cards):
            self.layout_.addWidget(c, i // columns, i % columns)
        for i in range(2):
            self.layout_.setColumnStretch(i, 1 if i < columns else 0)

    def resizeEvent(self, e):
        self._place(2 if self.width() >= self.wide else 1)
        super().resizeEvent(e)


def strip(cards: list, height: int) -> QScrollArea:
    """One row of cards, scrolled sideways."""
    row = QWidget()
    h = QHBoxLayout(row)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(8)
    for c in cards:
        h.addWidget(c)
    h.addStretch(1)
    area = scroller()
    area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.setFixedHeight(height)
    area.setWidget(row)
    return area


class Readme(QTextBrowser):
    """Markdown with its pictures, which are fetched in the background."""
    cache = {}                     # address -> QImage (empty when it cannot be shown)

    def __init__(self):
        super().__init__(objectName="about")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setOpenExternalLinks(True)
        self.text = ""
        self.again = QTimer(self, singleShot=True, interval=250)
        self.again.timeout.connect(self._render)

    def show_markdown(self, text: str):
        self.text = text
        self._render()
        for url in model_pages.pictures(text):
            if url not in self.cache:
                background(self, lambda data, error, url=url: self._arrived(url, data), model_pages.picture, url)

    def _arrived(self, url: str, data):
        img = QImage.fromData(data) if data else QImage()
        if img.width() > 720:
            img = img.scaledToWidth(720, Qt.TransformationMode.SmoothTransformation)
        if img.isNull():
            img = QImage(1, 1, QImage.Format.Format_ARGB32)
            img.fill(Qt.GlobalColor.transparent)
        self.cache[url] = img
        self.again.start()                  # several arrive close together: draw once

    def _render(self):
        keep = self.verticalScrollBar().value()
        self.document().clear()
        self.setMarkdown(self.text)
        self.verticalScrollBar().setValue(keep)

    def loadResource(self, kind, url):
        if kind == QTextDocument.ResourceType.ImageResource.value:
            found = self.cache.get(url.toString())
            if found is not None:
                return found
            blank = QImage(1, 1, QImage.Format.Format_ARGB32)
            blank.fill(Qt.GlobalColor.transparent)
            return blank
        return None                          # nothing else is ever read from disk or network
