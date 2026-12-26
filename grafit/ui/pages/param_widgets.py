"""The controls of one setting: making them from a description and reading or writing their value."""
from PyQt6.QtWidgets import QComboBox, QLineEdit, QPlainTextEdit, QSpinBox

from ..modelpage import SliderField
from ..rows import Combo, Switch
from .settings_fields import BudgetSlider


def make(spec):
    """(key, label, kind, extra) -> the control for it."""
    _key, _label, kind, extra = spec
    if kind == "text":
        w = QLineEdit()
    elif kind == "int":
        w = QSpinBox()
        w.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        w.setRange(extra[0], extra[1])
        w.setSingleStep(extra[2])
        if extra[3]:
            w.setSpecialValueText(extra[3])
    elif kind == "slider":
        w = SliderField(*extra)
    elif kind == "data":
        w = Combo()
        for label, value in extra:
            w.addItem(label, value)
    elif kind == "multi":
        w = QPlainTextEdit()
        w.setFixedHeight(80)
    elif kind == "choice":
        w = Combo()
        w.addItems(extra)
    else:
        w = Switch()
    return w


def set_value(w, value):
    if isinstance(w, QLineEdit):
        w.setText(str(value))
    elif isinstance(w, QPlainTextEdit):
        w.setPlainText(str(value))
    elif isinstance(w, QSpinBox):
        w.setValue(int(value))
    elif isinstance(w, (SliderField, BudgetSlider)):
        w.setValue(float(value))
    elif isinstance(w, QComboBox):
        if w.itemData(0) is not None:
            w.setCurrentIndex(max(0, w.findData(value)))
        else:
            w.setCurrentText(str(value))
    else:
        w.setChecked(bool(value))


def get_value(w):
    if isinstance(w, QLineEdit):
        return w.text().strip()
    if isinstance(w, QPlainTextEdit):
        return w.toPlainText().strip()
    if isinstance(w, (QSpinBox, SliderField, BudgetSlider)):
        return w.value()
    if isinstance(w, QComboBox):
        return w.currentData() if w.itemData(0) is not None else w.currentText()
    return w.isChecked()
