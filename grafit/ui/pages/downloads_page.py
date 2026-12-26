"""The download centre: what is being fetched, what waits and what was fetched before."""
import os

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QDialog, QFrame, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from ..hubparts import Avatar, button, label, scroller
from ...core.i18n import tr
from ..modelcards import NameLabel

GIB = 1024 ** 3


def size_text(n: int) -> str:
    return "%.1f GB" % (n / GIB) if n >= GIB / 10 else "%.0f MB" % (n / 1024 ** 2)


def time_left(seconds: float) -> str:
    if seconds < 90:
        return tr("zostało ok. %d s") % seconds
    if seconds < 5400:
        return tr("zostało ok. %d min") % round(seconds / 60)
    return tr("zostało ok. %.1f godz.") % (seconds / 3600)


def _row(name: str, repo: str, note: str) -> tuple:
    """One card: picture, name, a line under it; the caller adds buttons."""
    card = QFrame(objectName="modelcard")
    outer = QVBoxLayout(card)
    outer.setContentsMargins(12, 10, 10, 10)
    h = QHBoxLayout()
    h.addWidget(Avatar(name, repo.partition("/")[0], 32))
    text = QVBoxLayout()
    text.setSpacing(1)
    text.addWidget(NameLabel(name))
    line = label(note, "muted", True)
    text.addWidget(line)
    h.addLayout(text, 1)
    outer.addLayout(h)
    return card, outer, h, line


class DownloadsPage(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        top.addWidget(label(tr("Pobieranie modeli. Zamknięcie tej strony niczego nie przerywa."), "muted"), 1)
        top.addWidget(button(tr("Modele czatu"), win.models.open_library))
        top.addWidget(button(tr("Modele obrazów"), self._images))
        v.addLayout(top)
        self.area = scroller()
        v.addWidget(self.area, 1)
        self.shape = None
        self.bar = self.line = None
        win.downloads.watchers.append(self.sync)
        self.sync()

    def stop(self):
        if self.sync in self.win.downloads.watchers:
            self.win.downloads.watchers.remove(self.sync)

    def _images(self):
        self.win.imaging.open_images()
        self.win.pages.page_widget.show_tab(1)

    def progress_note(self) -> str:
        d = self.win.downloads
        parts = [tr("%s z %s") % (size_text(d.done_bytes), size_text(d.total))]
        if d.speed > 0:
            parts.append("%s/s" % size_text(d.speed))
            parts.append(time_left((d.total - d.done_bytes) / d.speed))
        return " · ".join(parts)

    def sync(self):
        d = self.win.downloads
        shape = (id(d.active), tuple(map(id, d.queue)),
                 tuple((e["repo"], e["name"], e["status"], e["when"]) for e in d.history))
        if shape != self.shape:                      # rebuild only when the lists change, not on every percent
            self.shape = shape
            self.render()
        if self.bar is not None and d.active:
            self.bar.setValue(int(1000 * d.done_bytes / d.total) if d.total else 0)
            self.line.setText(self.progress_note())

    def render(self):
        d = self.win.downloads
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 6, 8, 0)
        v.setSpacing(8)
        self.bar = self.line = None
        self.buttons = {}
        if d.active:
            item = d.active
            v.addWidget(label(tr("Teraz"), "section"))
            card, box, h, self.line = _row(item["name"], item["repo"], "")
            self.buttons["cancel"] = button(tr("Przerwij"), d.cancel)
            h.addWidget(self.buttons["cancel"])
            self.bar = QProgressBar()
            self.bar.setRange(0, 1000)
            self.bar.setTextVisible(False)
            self.bar.setFixedHeight(6)
            box.addWidget(self.bar)
            v.addWidget(card)
        if d.queue:
            v.addWidget(label(tr("W kolejce"), "section"))
            for i, item in enumerate(d.queue):
                card, _box, h, _line = _row(item["name"], item["repo"], size_text(item["size"]))
                if i:
                    h.addWidget(button("↑", lambda item=item: d.move_up(item), "iconbtn", tr("Wcześniej")))
                h.addWidget(button("✕", lambda item=item: d.unqueue(item), "iconbtn", tr("Usuń z kolejki")))
                v.addWidget(card)
        if d.history:
            head = QHBoxLayout()
            head.addWidget(label(tr("Historia"), "section"), 1)
            head.addWidget(button(tr("Wyczyść historię"), lambda: d.forget()))
            v.addLayout(head)
            words = {"done": tr("✓ pobrane"), "failed": tr("✗ błąd"), "cancelled": tr("przerwane")}
            for entry in d.history:
                gone = entry["status"] == "done" and not os.path.isdir(entry["folder"])
                note = " · ".join(x for x in (words.get(entry["status"], ""), size_text(entry["size"]),
                                               entry["when"], tr("usunięte z dysku") if gone else "",
                                               entry.get("error", "")) if x)
                card, _box, h, _line = _row(entry["name"], entry["repo"], note)
                if entry["status"] != "done" or gone:
                    h.addWidget(button(tr("Wznów") if not gone else tr("Pobierz ponownie"),
                                       lambda entry=entry: d.retry(entry)))
                if os.path.isdir(entry["folder"]):
                    h.addWidget(button(tr("Folder"), lambda entry=entry: QDesktopServices.openUrl(
                        QUrl.fromLocalFile(entry["folder"]))))
                h.addWidget(button("✕", lambda entry=entry: d.forget(entry), "iconbtn",
                                   tr("Usuń z listy (plik zostaje)")))
                v.addWidget(card)
        if not (d.active or d.queue or d.history):
            v.addWidget(label(tr("Nic jeszcze nie pobierałeś. Wybierz model w centrum modeli."), "muted", True))
        v.addStretch(1)
        self.area.setWidget(page)
