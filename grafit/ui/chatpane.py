"""Keeps the chat on screen up to date without redrawing what did not change.

A long chat takes tens of milliseconds to lay out, and while the model writes that happened 12 times a
second. Only the last turn changes then, so only that part of the document is replaced."""
from PyQt6.QtGui import QTextBlockFormat, QTextCharFormat, QTextCursor, QTextDocument


class ChatPane:
    def __init__(self, browser):
        self.browser = browser
        self.clear()

    def clear(self):
        self._head = self._tail = self._style = None
        self._mark = self._revision = 0

    def _end(self) -> QTextCursor:
        cursor = QTextCursor(self.browser.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        return cursor

    def show(self, head: str, tail: str) -> str:
        """"same" (nothing to do), "tail" (only the end was replaced) or "all"."""
        doc = self.browser.document()
        style = (doc.defaultStyleSheet(), self.browser.font().toString())
        # somebody else wrote into the browser (clear, setHtml): start over
        untouched = self._head is not None and doc.revision() == self._revision and style == self._style
        if untouched and head == self._head and tail == self._tail:
            return "same"
        if untouched and head == self._head and head:
            cursor = self._end()
            cursor.beginEditBlock()
            cursor.setPosition(self._mark)
            cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
            cursor.removeSelectedText()
            cursor.setBlockFormat(self._last[0])          # removing changes the line it leaves behind
            cursor.setBlockCharFormat(self._last[1])
            done = "tail"
        else:
            self.browser.setHtml(head)
            cursor = self._end()
            cursor.beginEditBlock()
            self._mark = cursor.position()
            self._last = cursor.blockFormat(), cursor.blockCharFormat()
            done = "all"
        if not head:
            cursor.endEditBlock()
            self.browser.setHtml(tail)                  # nothing to keep
            self._head, self._tail, self._style, self._revision = head, tail, style, doc.revision()
            return "all"
        if tail:
            cursor.insertBlock(QTextBlockFormat(), QTextCharFormat())      # or the tail joins the last line
            start = cursor.position()
            cursor.insertHtml(tail)
            # the first inserted paragraph takes the empty line's margins: give it its own back
            own = QTextDocument()
            own.setDefaultStyleSheet(doc.defaultStyleSheet())
            own.setDefaultFont(doc.defaultFont())
            own.setHtml(tail)
            cursor.setPosition(start)
            cursor.setBlockFormat(own.firstBlock().blockFormat())
            cursor.setBlockCharFormat(own.firstBlock().charFormat())
        cursor.endEditBlock()
        self._head, self._tail, self._style, self._revision = head, tail, style, doc.revision()
        return done
