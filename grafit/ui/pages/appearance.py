"""Settings → Wygląd: theme, own colours, contrast, text size and how the chat folds. Changes show at once."""
import re

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QLineEdit, QSlider, QSpinBox, QWidget

from .. import festive, theme
from ..rows import Combo, Form, Switch
from ...core.i18n import tr

SWATCHES = {"accent": ("#6f8fb0", "#4f97d8", "#7fa86b", "#e0313f", "#d9822b", "#a583c6", "#4fb6a8"),
            "bg": ("#1a1a1a", "#000000", "#0e141d", "#0c1a12", "#18121d", "#20252b", "#f7f7f5"),
            "fg": ("#e4e4e4", "#ffffff", "#f5efe2", "#cfd6de", "#e2e8de", "#1e2022", "#3a3f45")}
STEPS = (("auto", tr("Zwijaj długie")), ("open", tr("Zawsze rozwinięte")), ("closed", tr("Zawsze zwinięte")))


DECORATIONS = ((festive.AUTO, tr("Automatycznie (według kalendarza)")), (festive.OFF, tr("Wyłączone")))


class Swatch(QAbstractButton):
    def __init__(self, color: str):
        super().__init__(checkable=True)
        self.color = color
        self.setFixedSize(24, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(color)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor(self.color))
        p.setPen(QPen(QColor(theme.c("#e4e4e4" if self.isChecked() else "#555555")), 2.0 if self.isChecked() else 1.0))
        p.drawEllipse(2, 2, 20, 20)


class ColorRow(QWidget):
    """A few ready colours and a field for any other one (no colour dialog window)."""

    def __init__(self, key: str, changed):
        super().__init__()
        self.changed = changed
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(2)
        h.addStretch(1)
        self.swatches = [Swatch(color) for color in SWATCHES[key]]
        for s in self.swatches:
            s.clicked.connect(lambda _=False, color=s.color: self.pick(color))
            h.addWidget(s)
        self.field = QLineEdit()
        self.field.setFixedWidth(82)
        self.field.editingFinished.connect(lambda: self.pick(self.field.text().strip()))
        h.addWidget(self.field)

    def value(self) -> str:
        return self.field.text()

    def show_value(self, color: str):
        self.field.setText(color)
        for s in self.swatches:
            s.setChecked(s.color == color.lower())

    def pick(self, color: str):
        if not color.startswith("#"):
            color = "#" + color
        if re.fullmatch(r"#[0-9a-fA-F]{6}", color) and color.lower() != self._shown():
            self.show_value(color.lower())
            self.changed()

    def _shown(self) -> str:
        return next((s.color for s in self.swatches if s.isChecked()), "")


class AppearancePanel(QWidget):
    def __init__(self, cfg, preview=None):
        super().__init__()
        self.cfg, self.preview = cfg, preview
        self.before = dict(cfg.data.get("theme") or {}), dict(cfg.data.get("chat") or {})
        self.decorations_before = festive.OFF if cfg.data.get("festive") == festive.OFF else festive.AUTO
        self.amount_before = festive.saved_amount(cfg.data)
        self.fps_before = festive.saved_fps(cfg.data)
        self.rest_before = bool(cfg.data.get("festive_pause", False))
        chat = cfg.data.get("chat") or {}
        now = theme.palette(cfg.data.get("theme"))
        f = Form(self)
        f.setContentsMargins(0, 0, 0, 0)

        f.addRow(QLabel(tr("Motyw"), objectName="group"))
        self.name = Combo()
        for name in list(theme.PRESETS) + [theme.CUSTOM]:
            self.name.addItem(tr(name), name)
        self.name.setCurrentIndex(max(0, self.name.findData(now["name"])))
        f.addRow(tr("Motyw"), self.name, tr("Gotowy zestaw kolorów albo własny."))
        self.colors = {}
        for key, label, desc in (("accent", tr("Akcent"), tr("Przyciski, przełączniki i odnośniki.")),
                                 ("bg", tr("Tło"), tr("Kolor okna. Jasne tło daje jasny motyw.")),
                                 ("fg", tr("Tekst"), tr("Kolor liter i ikon."))):
            row = self.colors[key] = ColorRow(key, self._own_color)
            row.show_value(now[key])
            f.addRow(label, row, desc)
        self.contrast = self._slider(0, 100, int(now["contrast"]))
        f.addRow(tr("Kontrast"), self.contrast, tr("Jak mocno karty i ramki odcinają się od tła."))
        self.font = self._slider(12, 19, int(now["font"]))
        f.addRow(tr("Wielkość liter"), self.font, tr("Tekst w całej aplikacji."))

        self.decorations = Combo()
        for value, label in DECORATIONS:
            self.decorations.addItem(label, value)
        self.decorations.setCurrentIndex(max(0, self.decorations.findData(self.decorations_before)))
        f.addRow(tr("Dekoracje świąteczne"), self.decorations,
                 tr("Animacje w tle w dni świąt, każde święto ma własne. Nie zasłaniają tekstu."))
        self.amount = QSlider(Qt.Orientation.Horizontal)
        self.amount.setRange(*festive.AMOUNT)
        self.amount.setSingleStep(5)
        self.amount.setPageStep(20)
        self.amount.setValue(self.amount_before)
        self.amount.setEnabled(self.decorations_before != festive.OFF)
        self.amount.valueChanged.connect(self._decorate)
        self.amount_label = QLabel(objectName="muted")
        self.amount_label.setMinimumWidth(44)
        box = QWidget()
        line = QHBoxLayout(box)
        line.setContentsMargins(0, 0, 0, 0)
        line.addWidget(self.amount, 1)
        line.addWidget(self.amount_label)
        self.amount_label.setText("%d%%" % self.amount_before)
        f.addRow(tr("Ilość cząsteczek"), box, tr("Śnieg, serca, liście i reszta: w lewo mniej, w prawo więcej."))

        self.fps = Combo()
        for value in festive.FRAME_MS:
            self.fps.addItem(tr("%d klatek na sekundę") % value, value)
        self.fps.setCurrentIndex(self.fps.findData(self.fps_before))
        self.fps.setEnabled(self.decorations_before != festive.OFF)
        self.fps.currentIndexChanged.connect(self._decorate)
        f.addRow(tr("Płynność animacji"), self.fps, tr("60 jest płynniejsze, ale mocniej obciąża procesor."))

        self.rest = Switch()
        self.rest.setChecked(self.rest_before)
        self.rest.setEnabled(self.decorations_before != festive.OFF)
        self.rest.toggled.connect(self._decorate)
        f.addRow(tr("Stój, gdy model pracuje"), self.rest,
                 tr("Dekoracje zatrzymują się na czas odpowiedzi, a procesor zostaje dla modelu."))

        f.addRow(QLabel(tr("Czat"), objectName="group"))
        self.language = Combo()
        self.language.addItem("Polski", "pl")
        self.language.addItem("English", "en")
        self.language.setCurrentIndex(max(0, self.language.findData(cfg.data.get("language", "pl"))))
        self.language.currentIndexChanged.connect(self._language)
        f.addRow("Język / Language", self.language, "Po ponownym uruchomieniu / after restart")
        self.steps = Combo()
        for value, label in STEPS:
            self.steps.addItem(label, value)
        self.steps.setCurrentIndex(max(0, self.steps.findData(chat.get("steps", "auto"))))
        f.addRow(tr("Kroki pracy"), self.steps, tr("Czytane pliki, wyszukiwania i pluginy. Strzałka zwija i rozwija."))
        self.thinking = Switch()
        self.thinking.setChecked(bool(chat.get("thinking", False)))
        f.addRow(tr("Pokazuj całe myślenie"), self.thinking,
                 tr("Wyłączone: myślenie widać w czasie pracy, potem zwija się do jednego wiersza."))

        self.think_limit = QSpinBox()
        self.think_limit.setRange(0, 100000)
        self.think_limit.setSingleStep(1000)
        self.think_limit.setSpecialValueText(tr("bez limitu"))
        self.think_limit.setValue(int(chat.get("think_limit", 6000)))
        f.addRow(tr("Limit myślenia (tokeny)"), self.think_limit,
                 tr("Gdy model myśli dłużej nad jednym krokiem, Grafit przerywa i pyta jeszcze raz bez myślenia. "
                    "Chroni przed kręceniem się w kółko."))
        self.think_limit.valueChanged.connect(self.apply)

        self.name.currentIndexChanged.connect(lambda _i: self._preset(self.name.currentData()))
        self.steps.currentIndexChanged.connect(self.apply)
        self.thinking.toggled.connect(self.apply)
        self.decorations.currentIndexChanged.connect(self._decorate)

    def _decorate(self, *_):
        self.cfg.data["festive"] = self.decorations.currentData()
        self.cfg.data["festive_level"] = self.amount.value()
        self.cfg.data["festive_fps"] = self.fps.currentData()
        self.cfg.data["festive_pause"] = self.rest.isChecked()
        self.amount_label.setText("%d%%" % self.amount.value())
        self.amount.setEnabled(self.cfg.data["festive"] != festive.OFF)
        self.fps.setEnabled(self.cfg.data["festive"] != festive.OFF)
        self.rest.setEnabled(self.cfg.data["festive"] != festive.OFF)
        window = getattr(self.preview, "__self__", None)          # the window part that repaints the theme
        layer = getattr(getattr(window, "ui", None), "festive", None)
        if layer:
            if self.cfg.data["festive"] != layer.choice:
                layer.set_choice(self.cfg.data["festive"])
            layer.set_amount(self.cfg.data["festive_level"])
            layer.set_fps(self.cfg.data["festive_fps"])

    def _language(self, _i):
        self.cfg.data["language"] = self.language.currentData()
        self.cfg.save()

    def _slider(self, low: int, high: int, value: int) -> QSlider:
        s = QSlider(Qt.Orientation.Horizontal)
        s.setRange(low, high)
        s.setValue(value)
        s.valueChanged.connect(self.apply)
        return s

    def _preset(self, name: str):
        colors = theme.PRESETS.get(name)
        if colors:
            for key, row in self.colors.items():
                row.show_value(colors[key])
        self.apply()

    def _own_color(self):
        self.name.blockSignals(True)
        self.name.setCurrentIndex(self.name.findData(theme.CUSTOM))
        self.name.blockSignals(False)
        self.apply()

    def apply(self, *_):
        """Put the choice into the settings and show it."""
        data = {"name": self.name.currentData(), "contrast": self.contrast.value(), "font": self.font.value()}
        if data["name"] == theme.CUSTOM:
            data.update({key: row.value() for key, row in self.colors.items()})
        self.cfg.data["theme"] = data
        self.cfg.data["chat"] = {"steps": self.steps.currentData(), "thinking": self.thinking.isChecked(),
                                 "think_limit": self.think_limit.value()}
        if self.preview:
            self.preview(data)

    def revert(self):
        self.cfg.data["theme"], self.cfg.data["chat"] = dict(self.before[0]), dict(self.before[1])
        self.decorations.setCurrentIndex(self.decorations.findData(self.decorations_before))
        self.amount.setValue(self.amount_before)
        self.fps.setCurrentIndex(self.fps.findData(self.fps_before))
        self.rest.setChecked(self.rest_before)
        if self.preview:
            self.preview(self.cfg.data["theme"])
