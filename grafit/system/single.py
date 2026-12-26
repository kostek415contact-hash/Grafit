"""Only one Grafit at a time. A second start hands over what it was asked to open and ends.

A lock file in the data folder says who runs (Qt ignores it when that process is gone, so a crash leaves
nothing to clean up), and a local socket carries the message to the running window."""
import hashlib
import json
import os
from pathlib import Path

from PyQt6.QtCore import QLockFile, QObject, pyqtSignal
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

WAIT_MS = 2000
_held = None


class Instance(QObject):
    asked = pyqtSignal(dict)             # {"open": folder or "", "token": the desktop's activation token}

    def __init__(self, folder: Path, parent=None):
        super().__init__(parent)
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        uid = os.getuid() if hasattr(os, "getuid") else 0
        self.name = "grafit-%d-%s" % (uid, hashlib.sha1(str(folder).encode()).hexdigest()[:10])
        self.lock = QLockFile(str(folder / "grafit.lock"))
        self.lock.setStaleLockTime(0)        # a running program keeps its lock however long it runs
        self.server = None

    def acquire(self) -> bool:
        """True when this is the only one; False when another is already running."""
        global _held
        if not self.lock.tryLock(100):
            return False
        QLocalServer.removeServer(self.name)     # left over after a crash
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self._connected)
        self.server.listen(self.name)
        _held = self
        return True

    def send(self, message: dict) -> bool:
        socket = QLocalSocket()
        socket.connectToServer(self.name)
        if not socket.waitForConnected(WAIT_MS):
            return False
        socket.write(json.dumps(message).encode() + b"\n")
        done = socket.waitForBytesWritten(WAIT_MS)
        socket.disconnectFromServer()
        return done

    def _connected(self):
        socket = self.server.nextPendingConnection()
        if socket is None:
            return
        data = bytearray()

        def read():
            data.extend(bytes(socket.readAll()))
            if b"\n" not in data:
                if len(data) > 65536:
                    socket.abort()
                return
            try:
                message = json.loads(data.split(b"\n", 1)[0])
            except ValueError:
                message = {}
            data.clear()
            socket.disconnectFromServer()
            if isinstance(message, dict):
                self.asked.emit(message)
        socket.readyRead.connect(read)
        socket.disconnected.connect(socket.deleteLater)
        read()                                   # it may have arrived already

    def release(self):
        global _held
        if self.server:
            self.server.close()
            self.server = None
        self.lock.unlock()
        if _held is self:
            _held = None


def release_current():
    """Before a restart: the new process must find the place free."""
    if _held:
        _held.release()
