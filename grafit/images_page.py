"""Images view (ComfyUI)."""
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel,
                             QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QVBoxLayout,
                             QWidget)

from . import comfy
from .widgets import PathField

SIZES = ((512, 512), (768, 768), (512, 768), (768, 512), (1024, 1024), (832, 1216), (1216, 832))


class ImagesPage(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        d = win.cfg.data.get("image", {})
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        left = QWidget()
        form = QFormLayout(left)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.prompt = QPlainTextEdit(d.get("prompt", ""))
        self.prompt.setPlaceholderText("Opisz obraz (najlepiej po angielsku)")
        self.prompt.setFixedHeight(90)
        form.addRow("Opis", self.prompt)
        self.negative = QLineEdit(d.get("negative", "blurry, low quality, text, watermark"))
        form.addRow("Czego unikać", self.negative)
        row = QHBoxLayout()
        self.checkpoint = QComboBox()
        refresh = QPushButton("Odśwież")
        refresh.clicked.connect(self.load_checkpoints)
        row.addWidget(self.checkpoint, 1)
        row.addWidget(refresh)
        form.addRow("Model obrazów", row)
        self.size = QComboBox()
        for w, h in SIZES:
            self.size.addItem("%d × %d" % (w, h), (w, h))
        self.size.setCurrentIndex(max(0, self.size.findText(d.get("size", "512 × 512"))))
        form.addRow("Rozmiar", self.size)
        self.steps = QSpinBox()
        self.steps.setRange(1, 100)
        self.steps.setValue(d.get("steps", 25))
        form.addRow("Kroki", self.steps)
        self.cfg_scale = QDoubleSpinBox()
        self.cfg_scale.setRange(0.0, 20.0)
        self.cfg_scale.setSingleStep(0.5)
        self.cfg_scale.setValue(d.get("cfg", 7.0))
        form.addRow("CFG", self.cfg_scale)
        self.seed = QSpinBox()
        self.seed.setRange(-1, 2 ** 31 - 1)
        self.seed.setSpecialValueText("losowe")
        self.seed.setValue(d.get("seed", -1))
        form.addRow("Ziarno", self.seed)
        self.workflow = QLineEdit(d.get("workflow", ""))
        self.workflow.setPlaceholderText("opcjonalnie: własny workflow (API) z {prompt}, {negative}, {seed}")
        form.addRow("Własny workflow", PathField(self.workflow, suffix=".json"))
        row = QHBoxLayout()
        self.btn_go = QPushButton("Generuj", objectName="primary")
        self.btn_go.clicked.connect(self.generate)
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.clicked.connect(win.stop_image)
        row.addWidget(self.btn_go)
        row.addWidget(self.btn_stop)
        row.addStretch(1)
        form.addRow(row)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(left)
        area.setFixedWidth(380)
        outer.addWidget(area)

        right = QVBoxLayout()
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.preview = QLabel("Tu pojawi się obraz.", objectName="muted")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(320, 320)
        right.addWidget(self.status)
        right.addWidget(self.preview, 1)
        outer.addLayout(right, 1)
        self.sync()
        if comfy.alive(win.comfy_url):
            self.load_checkpoints()
        elif not comfy.find_comfy(win.cfg.data.get("comfy_dir", "")):
            self.status.setText("Nie znaleziono ComfyUI. Wskaż folder w Ustawienia → Narzędzia.")
        else:
            self.status.setText("ComfyUI nie działa. Uruchomię je przy pierwszym generowaniu.")

    def load_checkpoints(self):
        try:
            names = comfy.checkpoints(self.win.comfy_url)
        except (OSError, ValueError, KeyError, IndexError):
            self.status.setText("Nie udało się pobrać listy modeli (czy ComfyUI działa?).")
            return []
        wanted = self.win.cfg.data.get("image", {}).get("checkpoint", "")
        self.checkpoint.clear()
        self.checkpoint.addItems(names)
        if wanted in names:
            self.checkpoint.setCurrentText(wanted)
        if not names:
            self.status.setText("W ComfyUI nie ma modelu generującego obrazy. Pobierz SD 1.5 (ok. 2 GB):\n"
                                + comfy.CHECKPOINT_COMMAND)
        return names

    def params(self) -> dict:
        w, h = self.size.currentData()
        return {"prompt": self.prompt.toPlainText().strip(), "negative": self.negative.text().strip(),
                "checkpoint": self.checkpoint.currentText(), "width": w, "height": h, "size": self.size.currentText(),
                "steps": self.steps.value(), "cfg": self.cfg_scale.value(), "seed": self.seed.value(),
                "workflow": self.workflow.text().strip()}

    def generate(self):
        p = self.params()
        if not p["prompt"]:
            self.status.setText("Najpierw opisz obraz.")
            return
        self.win.cfg.data["image"] = p
        self.win.cfg.save()
        self.win.generate_image(dict(p))

    def sync(self):
        """Reflect the window's job state (the job goes on when the page is closed)."""
        running = self.win.image_job is not None
        self.btn_go.setEnabled(not running)
        self.btn_stop.setEnabled(running)
        if self.win.image_status:
            self.status.setText(self.win.image_status)
        if self.win.last_image and Path(self.win.last_image).is_file():
            pm = QPixmap(self.win.last_image)
            if not pm.isNull():
                self.preview.setPixmap(pm.scaled(560, 560, Qt.AspectRatioMode.KeepAspectRatio,
                                                 Qt.TransformationMode.SmoothTransformation))
