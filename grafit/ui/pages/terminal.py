"""Your own terminal inside the window. The model has no access to it. One command at a time,
without a real terminal behind it, so programs that ask questions will not work here."""
import os
import shutil
import signal

from PyQt6 import sip
from PyQt6.QtCore import QEvent, QObject, QProcess, QProcessEnvironment, Qt, pyqtSignal
from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLineEdit, QPlainTextEdit, QVBoxLayout

from ..hubparts import button, label
from ...core.i18n import tr

MAX_LOG = 200_000
ANSI = __import__("re").compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|\r(?!\n)")


class Shell(QObject):
    """Lives as long as the window, so a command keeps running while you are elsewhere."""
    changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.log, self.last, self.history, self.proc = "", "", [], None

    @property
    def running(self) -> bool:
        return self.proc is not None

    def run(self, command: str, folder: str):
        if self.proc or not command.strip():
            return
        if not self.history or self.history[-1] != command:
            self.history.append(command)
        self.last = ""
        self._add("$ %s\n" % command, output=False)
        p = self.proc = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("TERM", "dumb")
        env.insert("GIT_PAGER", "cat")
        env.insert("PAGER", "cat")
        p.setProcessEnvironment(env)
        p.setWorkingDirectory(folder)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        p.readyReadStandardOutput.connect(self._read)
        p.finished.connect(lambda code, _status: self._finished(code))
        p.errorOccurred.connect(lambda e: e == QProcess.ProcessError.FailedToStart and self._finished(127))
        # its own group, so that Stop ends everything the command started
        if shutil.which("setsid"):
            p.start("setsid", ["bash", "-c", command])
        else:
            p.start("bash", ["-c", command])
        p.closeWriteChannel()
        self.changed.emit()

    def _add(self, text: str, output: bool = True):
        self.log = (self.log + text)[-MAX_LOG:]
        if output:
            self.last = (self.last + text)[-MAX_LOG:]

    def _read(self):
        if self.proc:
            self._add(ANSI.sub("", bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")))
            self.changed.emit()

    def _finished(self, code: int):
        if self.proc is None:
            return
        self._read()
        self._add(tr("[koniec, kod %d]\n") % code, output=False)
        self.proc.deleteLater()
        self.proc = None
        self.changed.emit()

    def stop(self):
        if self.proc is None:
            return
        pid = int(self.proc.processId())
        try:
            if pid and os.getpgid(pid) == pid:
                os.killpg(pid, signal.SIGKILL)
        except OSError:
            pass
        self.proc.kill()
        self.proc.waitForFinished(2000)


class TerminalPage(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win, self.shell, self.at = win, win.pages.shell, len(win.pages.shell.history)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        folder = str(win.projects.project.root) if win.projects.project else os.path.expanduser("~")
        self.folder = folder
        v.addWidget(label(tr("Folder: %s. To Twój terminal, model nie ma do niego dostępu.") % folder, "muted", True))
        self.view = QPlainTextEdit(objectName="term")
        self.view.setReadOnly(True)
        v.addWidget(self.view, 1)
        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText(tr("polecenie i Enter (strzałki: poprzednie)"))
        self.input.returnPressed.connect(self.run)
        self.input.installEventFilter(self)
        row.addWidget(self.input, 1)
        self.btn_stop = button("■ Stop", self.shell.stop)
        row.addWidget(self.btn_stop)
        row.addWidget(button(tr("Wyczyść"), self.clear))
        row.addWidget(button(tr("Przekaż wynik modelowi"), self.send_to_model, "primary",
                             tr("Wklej wynik ostatniego polecenia do pola czatu")))
        v.addLayout(row)
        self.shell.changed.connect(self.refresh)
        self.refresh()
        self.input.setFocus()

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Type.KeyPress and e.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down) and self.shell.history:
            self.at = max(0, min(len(self.shell.history), self.at + (-1 if e.key() == Qt.Key.Key_Up else 1)))
            self.input.setText(self.shell.history[self.at] if self.at < len(self.shell.history) else "")
            return True
        return super().eventFilter(obj, e)

    def refresh(self):
        if sip.isdeleted(self) or sip.isdeleted(self.view):
            return
        self.view.setPlainText(self.shell.log)
        self.view.moveCursor(QTextCursor.MoveOperation.End)
        self.btn_stop.setEnabled(self.shell.running)

    def run(self):
        if self.shell.running:
            return
        self.shell.run(self.input.text(), self.folder)
        self.input.clear()
        self.at = len(self.shell.history)

    def clear(self):
        self.shell.log = self.shell.last = ""
        self.refresh()

    def send_to_model(self):
        if not self.shell.last.strip() or not self.shell.history:
            return
        text = tr("Wynik polecenia `%s`:\n```\n%s\n```\n") % (self.shell.history[-1], self.shell.last.strip()[-6000:])
        win = self.win
        win.pages.close_page()
        win.ui.input.setPlainText(text)
        win.ui.input.setFocus()
