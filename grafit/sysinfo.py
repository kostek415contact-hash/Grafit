"""Light system readouts: RAM from /proc, VRAM from nvidia-smi (async)."""
from PyQt6 import sip
from PyQt6.QtCore import QObject, QProcess, QTimer, pyqtSignal


def ram_gb():
    try:
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, v = line.split(":", 1)
                info[k] = int(v.split()[0])
        total = info["MemTotal"] / 1048576
        used = total - info["MemAvailable"] / 1048576
        return used, total
    except (OSError, KeyError, ValueError):
        return None


class GpuPoller(QObject):
    updated = pyqtSignal(object)   # (used_gb, total_gb) or None

    def __init__(self, parent=None, interval_ms=3000):
        super().__init__(parent)
        self._proc = None
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self.poll)

    def start(self):
        self.poll()
        self._timer.start()

    def stop(self):
        self._timer.stop()
        p, self._proc = self._proc, None
        if p is not None:
            try:
                p.disconnect()
                p.kill()
                p.waitForFinished(500)
            except RuntimeError:
                pass

    def poll(self):
        if self._proc is not None:
            return
        p = QProcess(self)
        p.finished.connect(lambda *_: self._done(p))
        p.errorOccurred.connect(lambda err: self._error(p, err))
        self._proc = p
        p.start("nvidia-smi", ["--query-gpu=memory.used,memory.total",
                               "--format=csv,noheader,nounits"])

    def _done(self, p):
        if sip.isdeleted(self) or sip.isdeleted(p):
            return                        # the window is going away
        if p is not self._proc:
            return
        out = bytes(p.readAllStandardOutput()).decode("utf-8", "replace").strip()
        self._proc = None
        p.deleteLater()
        try:
            used, total = [float(x) for x in out.splitlines()[0].split(",")]
            self.updated.emit((used / 1024, total / 1024))
        except (ValueError, IndexError):
            self.updated.emit(None)

    def _error(self, p, err):
        if sip.isdeleted(self) or sip.isdeleted(p):
            return                        # the window is going away
        if p is not self._proc or err != QProcess.ProcessError.FailedToStart:
            return
        self._proc = None
        p.deleteLater()
        self.updated.emit(None)
