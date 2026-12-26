"""Asking llama-server about a model or its devices without freezing the window."""
from PyQt6.QtCore import QThread, pyqtSignal

from ...llm import discovery

_ACTIVE = set()   # keeps running probe threads alive even if the dialog closes


class ProbeWorker(QThread):
    result = pyqtSignal(dict)

    def __init__(self, paths):
        super().__init__()
        self.paths = paths

    def run(self):
        for p in self.paths:
            self.result.emit(discovery.probe_binary(p))
