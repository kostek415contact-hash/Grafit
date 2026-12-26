"""Small pieces the model and plugin screens share: model names, cards, segmented switch, confirm bar."""
import re
from pathlib import Path
from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton

from ..core.i18n import tr

QUANT = re.compile(r"(?i)(?:^|[-_.])((?:UD-)?(?:IQ\d\w*|Q\d\w*|BF16|F16|F32))(?=$|[-.])")
SIZE = re.compile(r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?[BM])(?![A-Za-z0-9])", re.I)
AVATARS = ("#4a6d94", "#5d7f68", "#86695a", "#6e628c", "#7d5f6e", "#5b7a80")


def quant_of(name: str) -> str:
    m = QUANT.search(name)
    return m.group(1) if m else name


def group(rows: list) -> list:
    """One entry per model: the quantizations of one repository share a card."""
    out = {}
    for m in rows:
        if m["kind"] != "model":
            continue
        repo = m.get("repo") or ""
        key = repo or m["path"]
        if key not in out:
            if repo:
                publisher, _, name = repo.rpartition("/")
            else:
                publisher, name = Path(m["path"]).parent.name, m["name"]
            size = SIZE.search(name)
            out[key] = {"key": key, "name": name, "publisher": publisher,
                        "label": size.group(1).upper() if size else "", "variants": []}
        out[key]["variants"].append(m)
    for g in out.values():
        g["bytes"] = sum(v["size"] for v in g["variants"])
    return sorted(out.values(), key=lambda g: g["name"].lower())


class NameLabel(QLabel):
    """A long name ends with … instead of widening the card."""

    def __init__(self, text: str):
        super().__init__(objectName="modelname")
        self.full = text
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setText(text)

    def minimumSizeHint(self):
        return QSize(60, super().minimumSizeHint().height())

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.full) + 6, super().sizeHint().height())

    def resizeEvent(self, e):
        self.setText(self.fontMetrics().elidedText(self.full, Qt.TextElideMode.ElideRight, self.width() - 2))
        super().resizeEvent(e)


class Card(QFrame):
    clicked = pyqtSignal()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()


def _label(text, name="", tip=""):
    w = QLabel(text, objectName=name)
    w.setTextFormat(Qt.TextFormat.PlainText)
    if tip:
        w.setToolTip(tip)
    return w


class Segmented(QFrame):
    """"Odkrywaj | Na tym komputerze": one pill, one part chosen."""

    def __init__(self, texts: list, chosen):
        super().__init__(objectName="seg")
        h = QHBoxLayout(self)
        h.setContentsMargins(3, 3, 3, 3)
        h.setSpacing(2)
        self.buttons = []
        for i, text in enumerate(texts):
            b = QPushButton(text, objectName="seg", checkable=True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, n=i: chosen(n))
            h.addWidget(b)
            self.buttons.append(b)

    def set_current(self, index: int):
        for i, b in enumerate(self.buttons):
            b.setChecked(i == index)


class ConfirmBar(QFrame):
    """"Delete this?" inside the page, not in a window of its own."""

    def __init__(self):
        super().__init__(objectName="modelcard")
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 8, 10, 8)
        self.text = _label("")
        self.text.setWordWrap(True)
        h.addWidget(self.text, 1)
        self.yes = QPushButton(tr("Usuń"), objectName="danger")
        self.no = QPushButton(tr("Anuluj"))
        for b in (self.yes, self.no):
            b.setAutoDefault(False)
            h.addWidget(b)
        self.action = None
        self.yes.clicked.connect(self._do)
        self.no.clicked.connect(self.hide)
        self.hide()

    def ask(self, text: str, action):
        self.text.setText(text)
        self.action = action
        self.show()

    def _do(self):
        action, self.action = self.action, None
        self.hide()
        if action:
            action()
