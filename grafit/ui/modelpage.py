"""Widgets of the two model pages: sliders with a value box and the memory summary."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QAbstractSpinBox, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QSlider, QSpinBox,
                             QVBoxLayout, QWidget)

from ..llm import estimate
from ..core.i18n import tr

GIB = 1024 ** 3


class _Slider(QSlider):
    def wheelEvent(self, e):          # scrolling the page must not change a setting
        e.ignore()


class _Spin(QSpinBox):
    def wheelEvent(self, e):
        e.ignore()


class _DSpin(QDoubleSpinBox):
    def wheelEvent(self, e):
        e.ignore()


class SliderField(QWidget):
    """Slider plus an editable value. `special` is shown instead of the lowest value ("Auto")."""
    valueChanged = pyqtSignal(float)

    def __init__(self, low, high, step, special="", decimals=0, box_high=None):
        super().__init__()
        self.low, self.step, self.decimals = low, step, decimals
        self.slider = _Slider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, max(1, int(round((high - low) / step))))
        self.box = _DSpin() if decimals else _Spin()
        if decimals:
            self.box.setDecimals(decimals)
        self.box.setRange(low, box_high if box_high is not None else high)
        self.box.setSingleStep(step)
        if special:
            self.box.setSpecialValueText(special)
        self.box.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.box.setFixedWidth(130)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.slider, 1)
        h.addWidget(self.box)
        self.slider.valueChanged.connect(self._from_slider)
        self.box.valueChanged.connect(self._from_box)

    def _from_slider(self, i):
        self.box.setValue(self._cast(self.low + i * self.step))

    def _from_box(self, v):
        self.slider.blockSignals(True)
        self.slider.setValue(int(round((v - self.low) / self.step)))
        self.slider.blockSignals(False)
        self.valueChanged.emit(float(v))

    def _cast(self, v):
        return round(v, self.decimals) if self.decimals else int(round(v))

    def value(self):
        return self._cast(self.box.value())

    def setValue(self, v):
        self.box.setValue(self._cast(float(v)))
        self._from_box(self.box.value())

    def set_high(self, high):
        v = self.value()
        self.slider.blockSignals(True)
        self.slider.setMaximum(max(1, int(round((high - self.low) / self.step))))
        self.slider.blockSignals(False)
        self.setValue(v)


class MemoryPanel(QFrame):
    """Estimated memory for the current choices, and what the running server really uses."""

    def __init__(self):
        super().__init__(objectName="card")
        v = QVBoxLayout(self)
        self.head = QLabel(tr("Zużycie pamięci (szacunek)"))
        v.addWidget(self.head)
        self.grid = QGridLayout()
        self.grid.setColumnStretch(0, 1)
        v.addLayout(self.grid)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        v.addWidget(self.note)
        self.values = {}
        for row, (key, label) in enumerate((("gpu", "GPU"), ("all", "GPU + RAM"), ("weights", tr("Wagi")),
                                            ("kv", tr("Cache KV")), ("tables", tr("Tabele wyszukiwania")),
                                            ("real", tr("Zmierzone po ostatnim starcie")))):
            name, val = QLabel(label), QLabel("")
            val.setAlignment(Qt.AlignmentFlag.AlignRight)
            self.grid.addWidget(name, row, 0)
            self.grid.addWidget(val, row, 1)
            self.values[key] = (name, val)

    def _set(self, key, text):
        for w in self.values[key]:
            w.setVisible(bool(text))
        self.values[key][1].setText(text)

    def update_for(self, p: dict, gpu, measured=None):
        auto = p.get("memory_mode") == "budget"
        r = estimate.estimate(p.get("model_path"), p.get("ctx", 0), -1 if auto else p.get("ngl", -1),
                              0 if auto else p.get("n_cpu_moe", 0), p.get("cache_k"), p.get("cache_v"))
        real = ""
        if measured:
            vram, ram = measured
            real = " · ".join(x for x in ("GPU %.2f GiB" % (vram / GIB) if vram is not None else "",
                                          "RAM %.2f GiB" % (ram / GIB) if ram is not None else "") if x)
        self._set("real", real)
        if not r:
            for k in ("gpu", "all", "weights", "kv", "tables"):
                self._set(k, "")
            self.note.setText(tr("Wybierz plik modelu, żeby zobaczyć szacunek."))
            return
        weights, kv = r["gpu"] + r["cpu"], r["kv_gpu"] + r["kv_cpu"]
        on_gpu = r["gpu"] + r["kv_gpu"]
        self._set("gpu", "" if auto else "%.2f GiB" % (on_gpu / GIB))
        self._set("all", "%.2f GiB" % ((weights + kv) / GIB))
        self._set("weights", "%.2f GiB" % (weights / GIB) +
                  ("" if auto else tr(" · %d z %d warstw na GPU") % (r["layers_gpu"], r["layers_total"])))
        self._set("kv", "%.2f GiB" % (kv / GIB))
        self._set("tables", tr("%.2f GiB (na dysku)") % (r["tables"] / GIB) if r["tables"] else "")
        note = tr("Bez buforów obliczeniowych (zwykle ok. 1 GiB więcej).")
        if auto:
            note = tr("Podział między GPU i RAM dobierze llama-server przy starcie. ") + note
        elif gpu and on_gpu > gpu[1] * 1024 * 1024 - GIB / 2:
            note = tr("Obecnie mało pamięci VRAM jest wolnej (%.1f GiB). ") % (gpu[1] / 1024) + note
        self.note.setText(note)
