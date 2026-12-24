"""Run the project's test or build command and capture the end of its output."""
from PyQt6.QtCore import QObject, QProcess, QTimer, pyqtSignal

TAIL = 6000
TIMEOUT_MS = 10 * 60 * 1000


class CommandRunner(QObject):
    finished = pyqtSignal(int, str)          # exit code (-1: could not run / killed), output tail

    def __init__(self, parent=None):
        super().__init__(parent)
        self.proc = None
        self._out = b""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.kill)

    @property
    def running(self) -> bool:
        return self.proc is not None

    def start(self, command: str, cwd: str):
        self._out = b""
        p = QProcess(self)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        p.setWorkingDirectory(cwd)
        p.readyReadStandardOutput.connect(self._read)
        p.finished.connect(lambda code, status: self._done(
            code if status == QProcess.ExitStatus.NormalExit else -1))
        p.errorOccurred.connect(lambda e: e == QProcess.ProcessError.FailedToStart and self._done(-1))
        self.proc = p
        # setsid: stopping kills the whole process group, not only the shell
        p.start("setsid", ["-w", "bash", "-c", "echo $$; " + command])
        self._timer.start(TIMEOUT_MS)

    def _read(self):
        if self.proc is not None:
            self._out = (self._out + bytes(self.proc.readAllStandardOutput()))[-TAIL * 4:]

    def _pgid(self):
        head = self._out.split(b"\n", 1)[0]
        return int(head) if head.isdigit() else None

    def kill(self):
        import os
        import signal
        if self.proc is None:
            return
        self._read()
        pg = self._pgid()
        if pg and pg > 1:
            try:
                os.killpg(pg, signal.SIGKILL)
            except OSError:
                pass
        self.proc.kill()

    def _done(self, code: int):
        if self.proc is None:
            return
        self._read()
        self._timer.stop()
        p, self.proc = self.proc, None
        p.deleteLater()
        text = self._out.decode("utf-8", "replace")
        first, _, rest = text.partition("\n")
        self.finished.emit(code, (rest if first.strip().isdigit() else text)[-TAIL:])
