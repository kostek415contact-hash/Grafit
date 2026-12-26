"""What changed: the list from CHANGELOG.md, a card in the corner of the window and a full page."""
import html
import re

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QFrame, QHBoxLayout, QTextBrowser, QVBoxLayout

from .hubparts import button, label
from ..system.updater import APP_ROOT, newer
from ..core.i18n import LANG, tr

VERSION = re.compile(r"^## +(\d+(?:\.\d+)*)\s*$")
SHOWN = 6
FILE = "CHANGELOG.en.md" if LANG == "en" else "CHANGELOG.md"


def parse(text: str) -> list:
    """[(version, [change, ...])], newest first, as written in the file."""
    out = []
    for line in text.splitlines():
        m = VERSION.match(line)
        if m:
            out.append((m.group(1), []))
        elif out and line.startswith("- "):
            out[-1][1].append(line[2:].strip())
    return out


def between(text: str, after: str, upto: str) -> list:
    """The changes of every version newer than `after`, up to and including `upto`."""
    return [change for version, rows in parse(text)
            if (not after or newer(version, after)) and not newer(version, upto) for change in rows]


def marked(text: str) -> str:
    """One line of the list as HTML: **bold** and `code` of the file shown as such."""
    out = html.escape(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", out)


def plain(text: str) -> str:
    return re.sub(r"\*\*|`", "", text)


def local() -> str:
    """The changelog that came with this copy of the app."""
    try:
        return (APP_ROOT / FILE).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""


class NewsCard(QFrame):
    """A card floating in the bottom right corner, inside the window."""

    def __init__(self, parent, title: str, versions: str, changes: list, actions: list):
        super().__init__(parent, objectName="news")
        self.setFixedWidth(380)
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 14, 18, 14)
        head = QHBoxLayout()
        head.addWidget(label(title, "section"), 1)
        head.addWidget(button("✕", self.dismiss, "iconbtn", tr("Zamknij")))
        v.addLayout(head)
        v.addWidget(label(versions, "muted"))
        rows = ["• " + plain(text) for text in changes[:SHOWN]]
        if len(changes) > SHOWN:
            rows.append(tr("+ jeszcze %d") % (len(changes) - SHOWN))
        self.text = label("\n".join(rows), "", True)
        self.text.setTextFormat(Qt.TextFormat.PlainText)        # the list comes from the internet
        v.addWidget(self.text)
        row = QHBoxLayout()
        self.buttons = []
        for i, (name, slot) in enumerate(actions):
            if i == len(actions) - 1:
                row.addStretch(1)
            b = button(name, lambda f=slot: f(self), "primary" if i == len(actions) - 1 else "chip")
            self.buttons.append(b)
            row.addWidget(b)
        v.addLayout(row)
        self.place()
        self.show()
        self.raise_()

    def place(self):
        area = self.parentWidget().rect()
        self.ensurePolished()
        layout = self.layout()
        layout.activate()
        # wrapped lines need the height for this width, adjustSize would cut the text
        self.resize(self.width(), max(layout.totalHeightForWidth(self.width()), layout.totalSizeHint().height()))
        self.move(area.right() - self.width() - 16, area.bottom() - self.height() - 16)

    def dismiss(self):
        self.hide()
        self.deleteLater()


class NewsPage(QDialog):
    def __init__(self, text: str, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        view = QTextBrowser(objectName="about")
        view.setFrameShape(QFrame.Shape.NoFrame)
        view.setHtml("".join("<h3>Grafit %s</h3><ul>%s</ul>" % (
            html.escape(version), "".join("<li>%s</li>" % marked(x) for x in rows))
            for version, rows in parse(text)) or tr("<p>Brak listy zmian.</p>"))
        v.addWidget(view)
