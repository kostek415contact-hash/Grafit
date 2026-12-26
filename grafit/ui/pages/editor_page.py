"""Looking at and changing the project's files without leaving the window."""
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import (QColor, QFont, QKeySequence, QShortcut, QSyntaxHighlighter, QTextCharFormat,
                         QTextCursor)
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QSplitter,
                             QVBoxLayout, QWidget)

from .. import highlight, theme
from ...core.i18n import tr
from ...workspace import attach, editfile
from ...workspace.project import ToolError
from ..hubparts import button, label

SHOWN = 1500
QUOTED = 6000              # a longer selection is named by its lines only
ROLE = Qt.ItemDataRole.UserRole


class Colours(QSyntaxHighlighter):
    def __init__(self, document, rel: str):
        super().__init__(document)
        self.pattern = highlight.pattern_for(highlight.lang_of(rel))

    def highlightBlock(self, text):
        if self.pattern is None or len(text) > 2000:
            return
        for start, length, kind in highlight.spans(self.pattern, text):
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(theme.c(highlight.COLORS[kind])))
            self.setFormat(start, length, fmt)


class EditorPage(QDialog):
    def __init__(self, win, rel: str = ""):
        super().__init__(win)
        self.win = win
        self.project = win.projects.project
        self.rel, self.doc, self.colours = "", None, None
        self.drafts = editfile.drafts(self.project) if self.project else {}
        self.files = attach.list_files(self.project, 20000) if self.project else []
        split = QSplitter()
        split.setChildrenCollapsible(False)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(split)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        self.find = QLineEdit(placeholderText=tr("Szukaj pliku…"))
        self.find.textChanged.connect(self.fill)
        lv.addWidget(self.find)
        self.list = QListWidget()
        self.list.currentItemChanged.connect(lambda now, _old: now and self.open(now.data(ROLE)))
        lv.addWidget(self.list)
        split.addWidget(left)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.title = label(tr("Wybierz plik z listy.") if self.project else tr("Najpierw otwórz projekt."), "muted")
        rv.addWidget(self.title)
        self.edit = QPlainTextEdit(objectName="term")
        self.edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        font = QFont("monospace")
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.edit.setFont(font)
        self.edit.setTabStopDistance(4 * self.edit.fontMetrics().horizontalAdvance(" "))
        self.edit.setEnabled(False)
        self.edit.textChanged.connect(self._typed)
        self.edit.selectionChanged.connect(lambda: self.btn_fix.setEnabled(
            bool(self.doc) and self.edit.textCursor().hasSelection()))
        rv.addWidget(self.edit, 1)
        row = QHBoxLayout()
        self.status = label("", "muted", True)
        row.addWidget(self.status, 1)
        self.btn_fix = button(tr("Popraw to"), lambda _=False: self.fix_selection(), "chip",
                              tr("Zaznacz fragment, kliknij, dopisz co jest źle i naciśnij Enter"))
        self.btn_chat = button(tr("Do czatu"), lambda _=False: self.to_chat(), "chip")
        self.btn_revert = button(tr("Odrzuć zmiany"), lambda _=False: self.revert(), "chip")
        self.btn_force = button(tr("Nadpisz mimo to"), lambda _=False: self.save(True), "chip")
        self.btn_save = button(tr("Zapisz"), lambda _=False: self.save(), "primary", "Ctrl+S")
        for w in (self.btn_fix, self.btn_chat, self.btn_revert, self.btn_force, self.btn_save):
            row.addWidget(w)
        rv.addLayout(row)
        split.addWidget(right)
        split.setSizes([260, 700])
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.save,
                  context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.later = QTimer(self, singleShot=True, interval=1500)      # keeps the draft while you type
        self.later.timeout.connect(self.stop)
        self.fill()
        self._buttons()
        if rel:
            self.open(rel)

    # ---------- the list
    def fill(self, *_):
        words = self.find.text().casefold()
        found = attach.match(self.files, words, SHOWN) if words else self.files[:SHOWN]
        unsaved = [r for r in self.drafts if words in r.casefold()]
        self.list.blockSignals(True)
        self.list.clear()
        for rel in unsaved + [r for r in found if r not in self.drafts]:
            item = QListWidgetItem(("● " if rel in self.drafts else "") + rel)
            item.setData(ROLE, rel)
            self.list.addItem(item)
            if rel == self.rel:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)

    # ---------- one file
    def open(self, rel: str):
        if rel == self.rel:
            return
        self.stop()
        missing = False
        try:
            doc = editfile.read(self.project, rel)
        except (ToolError, OSError) as e:
            try:
                missing = rel in self.drafts and not self.project.resolve(rel).exists()
            except ToolError:
                missing = False
            if not missing:
                self.status.setText(str(e))
                return
            doc = editfile.gone()
        base = editfile.draft_base(self.project, rel) if rel in self.drafts else None
        stale = not missing and base is not None and base != doc.base
        if stale:
            doc.base = base                          # so that saving asks first
        self.rel, self.doc = "", None                # nothing is "typed" while the text is put in
        if self.colours:
            self.colours.setDocument(None)
        self.edit.setPlainText(self.drafts.get(rel, doc.text))
        self.colours = Colours(self.edit.document(), rel)
        self.rel, self.doc = rel, doc
        self.edit.setEnabled(True)
        try:
            self.project.check_write(rel)
            note = ""
        except ToolError:
            note = tr(" · model nie może zmieniać tego pliku, Ty możesz")
        self.title.setText(rel + note)
        if missing:
            note = tr("Tego pliku nie ma już na dysku. To niezapisana treść; „Zapisz” utworzy go od nowa.")
        elif stale:
            note = tr("Przywrócone niezapisane zmiany, ale plik zmienił się od tamtej pory.")
        else:
            note = tr("Przywrócone niezapisane zmiany.") if rel in self.drafts else ""
        self.status.setText(note)
        self._buttons()

    def _clear(self):
        self.rel, self.doc = "", None
        self.edit.clear()
        self.edit.setEnabled(False)
        self.title.setText(tr("Wybierz plik z listy."))
        self._buttons()

    @property
    def dirty(self) -> bool:
        return bool(self.doc) and self.edit.toPlainText() != self.doc.text

    def _typed(self):
        if not self.doc:
            return
        marked = self.rel in self.drafts
        if self.dirty:
            self.drafts[self.rel] = self.edit.toPlainText()
            self.later.start()
        else:
            self.drafts.pop(self.rel, None)
            editfile.keep_draft(self.project, self.rel, None)
        if marked != (self.rel in self.drafts):
            self.fill()
        self._buttons()

    def _buttons(self):
        self.btn_save.setEnabled(self.dirty)
        self.btn_revert.setEnabled(self.dirty)
        self.btn_chat.setEnabled(bool(self.doc))
        self.btn_fix.setEnabled(bool(self.doc) and self.edit.textCursor().hasSelection())
        self.btn_force.hide()

    def stop(self):
        """Also called by the window when the page closes: unsaved text goes to disk as a draft."""
        if self.doc and self.dirty:
            editfile.keep_draft(self.project, self.rel, self.edit.toPlainText(), self.doc.base)

    def save(self, force: bool = False):
        if not self.doc or not (self.dirty or force):
            return
        try:
            self.doc = editfile.save(self.project, self.rel, self.doc, self.edit.toPlainText(), force)
        except editfile.Changed:
            self.status.setText(tr("Plik zmienił się na dysku (np. zmienił go model). „Odrzuć zmiany” wczyta nową "
                                   "wersję, „Nadpisz mimo to” zapisze Twoją (starą zachowam w kopii)."))
            self.btn_force.show()
            return
        except (ToolError, OSError) as e:
            self.status.setText(tr("Nie zapisano: %s") % e)
            return
        self.drafts.pop(self.rel, None)
        editfile.keep_draft(self.project, self.rel, None)
        self.fill()
        self._buttons()
        self.status.setText(tr("Zapisano."))

    def revert(self):
        rel = self.rel
        self.drafts.pop(rel, None)
        editfile.keep_draft(self.project, rel, None)
        self._clear()
        self.open(rel)
        self.fill()

    def to_chat(self):
        if not self.rel:
            return
        rel = self.rel
        self.stop()
        self.win.pages.close_page()
        self.win.composer._mention(rel)

    def go_to(self, line: int):
        """Puts the cursor on a line (from 1) and shows it in the middle."""
        if not self.doc or line < 1:
            return
        block = self.edit.document().findBlockByNumber(min(line, self.edit.blockCount()) - 1)
        self.edit.setTextCursor(QTextCursor(block))
        self.edit.centerCursor()

    def fix_selection(self):
        """Puts the marked lines into the chat box; you add what is wrong and send."""
        cur = self.edit.textCursor()
        if not self.doc or not cur.hasSelection():
            return
        text = self.edit.document()
        first = text.findBlock(cur.selectionStart()).blockNumber() + 1
        last = text.findBlock(max(cur.selectionEnd() - 1, cur.selectionStart())).blockNumber() + 1
        if self.dirty:                       # the model reads the file from disk
            self.save()
            if self.dirty:
                return
        chosen = cur.selectedText().replace("\u2029", "\n").strip("\n")
        ask = tr("Popraw to w pliku %s, linie %d–%d:") % (self.rel, first, last)
        if len(chosen) <= QUOTED and "```" not in chosen:
            ask += "\n```\n%s\n```" % chosen
        self.win.pages.close_page()
        box = self.win.ui.input
        old = box.toPlainText().rstrip()
        box.setPlainText((old + "\n\n" if old else "") + ask + "\n")
        box.moveCursor(QTextCursor.MoveOperation.End)
        box.setFocus()
