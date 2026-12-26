"""Choosing a model file when the library cannot decide for you."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QListWidget, QListWidgetItem, QVBoxLayout

from ...core.i18n import tr
from .settings_fields import describe_info


class ModelPickerDialog(QDialog):
    def __init__(self, models, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Wykryte modele"))
        self.resize(760, 460)
        self.selected = None
        self.list = QListWidget()
        labels = {"mmproj": tr("projektor wizji, nie wybieraj jako model"), "draft": tr("model pomocniczy")}
        for m in models:
            gb = m["size"] / 1024 ** 3
            parts = tr(" · %d części") % m["parts"] if m["parts"] > 1 else ""
            extra = " · " + labels[m["kind"]] if m["kind"] in labels else ""
            meta = describe_info(m)
            it = QListWidgetItem("%s\n%.1f GB%s · %s%s%s" % (m["name"], gb, parts, m["repo"] or m["path"], extra,
                                                            "\n" + meta if meta else ""))
            it.setData(Qt.ItemDataRole.UserRole, m["path"])
            if m["kind"] != "model":
                it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsSelectable & ~Qt.ItemFlag.ItemIsEnabled)
            self.list.addItem(it)
        self.list.itemDoubleClicked.connect(lambda _: self._ok())
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._ok)
        btns.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("Znaleziono %d plików GGUF (modele dzielone pokazane raz).") % len(models)))
        lay.addWidget(self.list)
        lay.addWidget(btns)

    def _ok(self):
        it = self.list.currentItem()
        if it:
            self.selected = it.data(Qt.ItemDataRole.UserRole)
            self.accept()
