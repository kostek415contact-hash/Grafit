"""Images view (ComfyUI)."""
from pathlib import Path

from PyQt6.QtCore import QSize, Qt, QUrl
from PyQt6.QtGui import QDesktopServices, QIcon, QPixmap
from PyQt6.QtWidgets import (QDialog, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                             QPlainTextEdit, QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

from ...modes import comfy
from ..hubparts import button, label, scroller
from .imagehub import ImageModels
from ..modelcards import Segmented
from ..rows import Combo
from ..widgets import PathField
from ...core.i18n import tr

SIZES = ((512, 512), (768, 768), (512, 768), (768, 512), (1024, 1024), (832, 1216), (1216, 832))


def _card(title: str = "") -> tuple:
    card = QFrame(objectName="setcard")
    v = QVBoxLayout(card)
    v.setContentsMargins(14, 11, 14, 12)
    v.setSpacing(6)
    if title:
        v.addWidget(label(title, "modelname"))
    return card, v


class ImagesPage(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        d = win.cfg.data.get("image", {})
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        self.seg = Segmented([tr("Tworzenie"), tr("Modele")], self.show_tab)
        page.addWidget(self.seg, 0, Qt.AlignmentFlag.AlignLeft)
        self.stack = QStackedWidget()
        page.addWidget(self.stack, 1)
        make = QWidget()
        self.stack.addWidget(make)
        self.models = None
        self.seg.set_current(0)
        outer = QHBoxLayout(make)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(16)

        body = QWidget()
        col = QVBoxLayout(body)
        col.setContentsMargins(0, 0, 8, 0)
        col.setSpacing(8)

        card, v = _card(tr("Co ma być na obrazie?"))
        self.prompt = QPlainTextEdit(d.get("prompt", ""))
        self.prompt.setPlaceholderText(tr("Opisz obraz (najlepiej po angielsku)"))
        self.prompt.setFixedHeight(110)
        v.addWidget(self.prompt)
        self.english = label(tr("Te modele rozumieją tylko angielski. Polski opis da przypadkowy obraz."), "muted", True)
        v.addWidget(self.english)
        self.prompt.textChanged.connect(self._language)
        self._language()
        v.addWidget(label(tr("Czego unikać"), "muted"))
        self.negative = QLineEdit(d.get("negative", "blurry, low quality, text, watermark"))
        v.addWidget(self.negative)
        col.addWidget(card)

        card, v = _card(tr("Model obrazów"))
        v.addWidget(label(tr("To nie jest model czatu. Obrazy rysuje osobny program ComfyUI własnym modelem "
                             "(plik z folderu models/checkpoints), więc wybór modelu czatu nic tu nie zmienia."),
                          "muted", True))
        row = QHBoxLayout()
        self.checkpoint = Combo()
        row.addWidget(self.checkpoint, 1)
        row.addWidget(button("↻", self.refresh_models, "iconbtn", tr("Odśwież listę modeli")))
        v.addLayout(row)
        self.checkpoint.activated.connect(lambda _: self.apply_preset())
        v.addWidget(button(tr("Centrum modeli obrazów"), lambda: self.show_tab(1)))
        v.addWidget(label(tr("Rozmiar"), "muted"))
        self.size = Combo()
        for w, h in SIZES:
            shape = tr("kwadrat") if w == h else tr("pionowy") if h > w else tr("poziomy")
            self.size.addItem("%d × %d" % (w, h), (w, h))
            self.size.setItemData(self.size.count() - 1, shape, Qt.ItemDataRole.ToolTipRole)
        self.size.setCurrentIndex(max(0, self.size.findText(d.get("size", "512 × 512"))))
        v.addWidget(self.size)
        col.addWidget(card)

        card, v = _card(tr("Dokładność"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        self.steps = QSpinBox()
        self.steps.setRange(1, 100)
        self.steps.setValue(d.get("steps", 25))
        self.cfg_scale = QDoubleSpinBox()
        self.cfg_scale.setRange(0.0, 20.0)
        self.cfg_scale.setSingleStep(0.5)
        self.cfg_scale.setValue(d.get("cfg", 7.0))
        self.seed = QSpinBox()
        self.seed.setRange(-1, 2 ** 31 - 1)
        self.seed.setSpecialValueText(tr("losowe"))
        self.seed.setValue(d.get("seed", -1))
        for i, (name, help_text, box) in enumerate((
                (tr("Kroki"), tr("więcej = dokładniej i wolniej"), self.steps),
                ("CFG", tr("jak mocno trzymać się opisu"), self.cfg_scale),
                (tr("Ziarno"), tr("ta sama liczba = ten sam obraz"), self.seed))):
            box.setToolTip(help_text)
            box.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)      # type, or use the wheel
            grid.addWidget(label(name, "muted"), 0, i)
            grid.addWidget(box, 1, i)
        v.addLayout(grid)
        v.addWidget(label(tr("Kroki: więcej to dokładniej i wolniej. CFG: jak mocno trzymać się opisu. "
                          "Ziarno: ta sama liczba daje ten sam obraz."), "muted", True))
        col.addWidget(card)

        card, v = _card(tr("Własny workflow (opcjonalnie)"))
        self.workflow = QLineEdit(d.get("workflow", ""))
        self.workflow.setPlaceholderText(tr("plik API z {prompt}, {negative}, {seed}"))
        v.addWidget(PathField(self.workflow, suffix=".json"))
        col.addWidget(card)
        col.addStretch(1)

        left = QWidget()
        left.setFixedWidth(400)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        area = scroller()
        area.setWidget(body)
        lv.addWidget(area, 1)
        row = QHBoxLayout()
        self.btn_go = button(tr("Generuj"), self.generate, "primary")
        self.btn_stop = button("Stop", win.imaging.stop_image)
        row.addWidget(self.btn_go, 1)
        row.addWidget(self.btn_stop)
        lv.addLayout(row)
        outer.addWidget(left)

        right = QVBoxLayout()
        self.status = label("", "muted", True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        right.addWidget(self.status)
        card, v = _card()
        self.preview = QLabel(tr("Tu pojawi się obraz."), objectName="muted")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(320, 320)
        v.addWidget(self.preview, 1)
        right.addWidget(card, 1)
        head = QHBoxLayout()
        head.addWidget(label(tr("Ostatnie obrazy"), "section"), 1)
        head.addWidget(button(tr("Otwórz folder"), self.open_folder))
        right.addLayout(head)
        self.gallery = scroller()
        self.gallery.setFixedHeight(112)
        right.addWidget(self.gallery)
        outer.addLayout(right, 1)
        self.shown = ""
        self.listed = None
        self.sync()
        self.finished.connect(lambda _: self.stop())
        if comfy.alive(win.imaging.comfy_url):
            self.load_checkpoints()
        else:
            self.list_from_disk()
            if not comfy.find_comfy(win.cfg.data.get("comfy_dir", "")):
                self.status.setText(tr("Nie znaleziono ComfyUI. Wskaż folder w Ustawienia → Narzędzia."))
            else:
                self.status.setText(tr("ComfyUI nie działa. Uruchomię je przy pierwszym generowaniu."))

    def comfy_folder(self) -> str:
        return comfy.find_comfy(self.win.cfg.data.get("comfy_dir", ""))

    def stop(self):                          # also called when the page is closed
        if self.models:
            self.models.stop()

    def show_tab(self, index: int):
        if index and self.models is None:    # made when first asked for: it goes to the internet
            self.models = ImageModels(self.win)
            self.models.chosen.connect(self.use)
            self.models.removed.connect(lambda _: self.refresh_models())
            self.stack.addWidget(self.models)
        self.stack.setCurrentIndex(index)
        self.seg.set_current(index)

    def use(self, name: str):
        """A model picked in the centre: select it, with settings that suit it."""
        self.refresh_models()
        if self.checkpoint.findText(name) < 0:
            self.checkpoint.addItem(name)
        self.checkpoint.setCurrentText(name)
        self.apply_preset()
        self.win.cfg.data["image"] = self.params()
        self.win.cfg.save()
        if self.models:
            self.models.render_local()
        self.show_tab(0)

    def apply_preset(self):
        size, steps, cfg = comfy.preset(self.checkpoint.currentText())
        self.size.setCurrentIndex(max(0, self.size.findText(size)))
        self.steps.setValue(steps)
        self.cfg_scale.setValue(cfg)

    def refresh_models(self):
        if comfy.alive(self.win.imaging.comfy_url):
            self.load_checkpoints()
        else:
            self.list_from_disk()

    def _language(self):
        self.english.setVisible(any(c in "ąćęłńóśźż" for c in self.prompt.toPlainText().lower()))

    def list_from_disk(self):
        wanted = self.win.cfg.data.get("image", {}).get("checkpoint", "")
        names = comfy.on_disk(self.comfy_folder())
        self.checkpoint.clear()
        self.checkpoint.addItems(names)
        if wanted in names:
            self.checkpoint.setCurrentText(wanted)

    def folder(self) -> Path:
        return comfy.output_dir(self.win.projects.project.root if self.win.projects.project else None)

    def recent(self) -> list:
        found = []
        try:
            for f in self.folder().glob("*"):
                if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") and f.is_file():
                    found.append((f.stat().st_mtime, str(f)))
        except OSError:
            pass
        return [p for _t, p in sorted(found, reverse=True)[:12]]

    def show_image(self, path: str):
        pm = QPixmap(path)
        if not pm.isNull():
            self.shown = path
            self.preview.setPixmap(pm.scaled(560, 560, Qt.AspectRatioMode.KeepAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation))
            self.preview.setToolTip(path)

    def open_folder(self):
        folder = self.folder()
        if folder.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
        else:
            self.status.setText(tr("Folder powstanie po pierwszym obrazie: %s") % folder)

    def _fill_gallery(self):
        paths = self.recent()
        if paths == self.listed:
            return
        self.listed = paths
        box = QWidget()
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        self.thumbs = {}
        for p in paths:
            b = self.thumbs[p] = button("", lambda p=p: self.show_image(p), "chip", Path(p).name)
            pm = QPixmap(p)
            b.setIcon(QIcon(pm.scaled(176, 176, Qt.AspectRatioMode.KeepAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation)))
            b.setIconSize(QSize(88, 88))
            h.addWidget(b)
        if not paths:
            h.addWidget(label(tr("Jeszcze nic nie ma w %s") % self.folder(), "muted", True))
        h.addStretch(1)
        self.gallery.setWidget(box)

    def load_checkpoints(self):
        try:
            names = comfy.checkpoints(self.win.imaging.comfy_url)
        except (OSError, ValueError, KeyError, IndexError):
            self.status.setText(tr("Nie udało się pobrać listy modeli (czy ComfyUI działa?)."))
            return []
        wanted = self.win.cfg.data.get("image", {}).get("checkpoint", "")
        self.checkpoint.clear()
        self.checkpoint.addItems(names)
        if wanted in names:
            self.checkpoint.setCurrentText(wanted)
        if not names:
            self.status.setText(tr("W ComfyUI nie ma modelu generującego obrazy. Pobierz SD 1.5 (ok. 2 GB):\n")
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
            self.status.setText(tr("Najpierw opisz obraz."))
            return
        self.win.cfg.data["image"] = p
        self.win.cfg.save()
        self.win.imaging.generate_image(dict(p))

    def sync(self):
        """Reflect the window's job state (the job goes on when the page is closed)."""
        running = self.win.imaging.image_job is not None
        self.btn_go.setEnabled(not running)
        self.btn_stop.setEnabled(running)
        if self.win.imaging.image_status:
            self.status.setText(self.win.imaging.image_status)
        self._fill_gallery()
        last = self.win.imaging.last_image
        if last and Path(last).is_file():
            if last != self.shown:
                self.show_image(last)
        elif not self.shown and self.listed:
            self.show_image(self.listed[0])
