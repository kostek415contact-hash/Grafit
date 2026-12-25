"""Settings and log dialogs."""
import copy

from PyQt6.QtCore import QThread, Qt, pyqtSignal
from PyQt6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                             QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QPlainTextEdit, QSlider, QPushButton, QSpinBox, QVBoxLayout,
                             QWidget)

from . import budget, discovery, gguf
from .updater import UpdatePanel
from .widgets import ContextPanel, InternetPanel, PathField, RemotePanel, Sections, ToolsPanel
from .sysinfo import ram_gb
from .server import command_text

# key, label, kind, extra
SERVER_FIELDS = [
    ("name", "Nazwa profilu", "text", None),
    ("model_path", "Plik modelu (GGUF)", "file", None),
    ("ctx", "Kontekst (tokeny; 0 = auto)", "int", (0, 1048576, 1024)),
    ("ngl", "Warstwy na GPU (-ngl; najmniej = auto)", "int", (-1, 999, 1)),
    ("n_cpu_moe", "Eksperci MoE na CPU (0 = wyłączone)", "int", (0, 999, 1)),
    ("fit", "Auto-dopasowanie pamięci (--fit)", "choice", ["default", "on", "off"]),
    ("fit_target", "Zapas VRAM na kartę, MiB (--fit-target)", "text", None),
    ("fit_ctx", "Minimalny kontekst dla --fit (0 = domyślny)", "int", (0, 1048576, 1024)),
    ("flash_attn", "Flash-attn", "choice", ["on", "off", "auto"]),
    ("cache_k", "Cache KV: K", "choice", ["f16", "q8_0", "q4_0"]),
    ("cache_v", "Cache KV: V", "choice", ["f16", "q8_0", "q4_0"]),
    ("threads", "Wątki CPU (0 = auto)", "int", (0, 256, 1)),
    ("batch", "Batch", "int", (0, 65536, 128)),
    ("ubatch", "Ubatch", "int", (0, 65536, 64)),
    ("host", "Host", "text", None),
    ("port", "Port", "int", (1, 65535, 1)),
    ("jinja", "Szablon czatu z modelu (--jinja)", "bool", None),
    ("extra_args", "Własne argumenty", "text", None),
]
SAMPLING_FIELDS = [
    ("temperature", "Temperatura", "float", (0.0, 5.0, 0.05)),
    ("top_p", "Top-p", "float", (0.0, 1.0, 0.01)),
    ("top_k", "Top-k", "int", (0, 1000, 1)),
    ("min_p", "Min-p", "float", (0.0, 1.0, 0.01)),
    ("max_tokens", "Maks. tokenów odpowiedzi (0 = bez limitu)", "int", (0, 1048576, 256)),
]


class BudgetSlider(QWidget):
    """Slider in GB with a selectable step (0.5 GB, 1 GB or 0.1 GB)."""
    valueChanged = pyqtSignal(float)

    def __init__(self, maximum_gb: float):
        super().__init__()
        self.step = 0.5
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(5, max(10, int(round(maximum_gb * 10))))
        self.maximum_gb = self.slider.maximum() / 10
        self.label = QLabel()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.slider, 1)
        h.addWidget(self.label)
        self.slider.valueChanged.connect(self._moved)
        self._show()

    def _show(self):
        self.label.setText("%.1f z %.1f GB" % (self.value(), self.maximum_gb))

    def _moved(self, v):
        step = max(1, int(round(self.step * 10)))
        if self.slider.isSliderDown() and v % step:
            self.slider.setValue(min(self.slider.maximum(), max(5, round(v / step) * step)))
            return
        self._show()
        self.valueChanged.emit(self.value())

    def value(self) -> float:
        return self.slider.value() / 10

    def setValue(self, gb: float):
        self.slider.setValue(int(round(float(gb) * 10)))
        self._show()

    def set_step(self, step: float):
        self.step = step
        self.slider.setSingleStep(max(1, int(round(step * 10))))
        self.slider.setPageStep(max(1, int(round(step * 10))))


def model_rows(cfg) -> list:
    """Detected models enriched with GGUF metadata and remembered speed."""
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        rows = discovery.find_models(discovery.default_model_roots(cfg.data["models_dir"]))
        for m in rows:
            if m["kind"] == "model":
                m["info"] = gguf.read_info(m["path"])
                m["memory"] = cfg.recall_model(m["path"])
    finally:
        QApplication.restoreOverrideCursor()
    return rows


def describe_info(m: dict) -> str:
    i, bits = m.get("info") or {}, []
    if i.get("arch"):
        bits.append(i["arch"])
    if i.get("layers"):
        bits.append("%d warstw" % i["layers"])
    if i.get("experts"):
        bits.append("MoE %d/%d" % (i.get("experts_used", 0), i["experts"]))
    if i.get("ctx_max"):
        bits.append("maks. kontekst %dk" % (i["ctx_max"] // 1024))
    if i.get("tools") is not None:
        bits.append("narzędzia: tak" if i["tools"] else "narzędzia: NIE")
    mem = m.get("memory")
    if mem:
        bits.append("ostatnio %.1f tok/s (%s)" % (mem["tps"], mem["date"]))
    return " · ".join(bits)


class SettingsDialog(QDialog):
    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ustawienia")
        self.cfg = cfg
        self.mode = None            # "save" | "new"
        self.widgets = {}
        tabs = self.sections = Sections()

        app_tab = QWidget()
        f0 = QFormLayout(app_tab)
        f0.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        self.binary = QLineEdit(cfg.data["server_binary"])
        f0.addRow("Plik llama-server", self._with_browse(self.binary, False))
        f0.addRow(QLabel("Pełna ścieżka albo nazwa z PATH."))
        self.btn_detect = QPushButton("Wykryj automatycznie")
        self.btn_detect.clicked.connect(self._detect_binaries)
        self.detect_status = QLabel("")
        self.found = QListWidget()
        self.found.setMaximumHeight(150)
        self.found.itemClicked.connect(lambda it: self.binary.setText(it.data(Qt.ItemDataRole.UserRole)))
        f0.addRow(self.btn_detect, self.detect_status)
        f0.addRow(self.found)
        self.found.hide()
        tabs.addTab(app_tab, "Aplikacja")

        srv = QWidget()
        f1 = QFormLayout(srv)
        f1.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        for spec in SERVER_FIELDS:
            f1.addRow(spec[1], self._make(spec))
        tabs.addTab(srv, "Model i serwer")

        mem = QWidget()
        fm = QFormLayout(mem)
        fm.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        gpu = budget.gpu_memory()
        ram = ram_gb()
        mode = QComboBox()
        mode.addItem("Ręczny (warstwy i eksperci z działu „Model i serwer”)", "manual")
        mode.addItem("Budżet VRAM (llama-server dopasowuje sam)", "budget")
        self.widgets["memory_mode"] = mode
        fm.addRow("Tryb pamięci", mode)
        self.widgets["vram_budget_gb"] = BudgetSlider(gpu[0] / 1024 if gpu else 24)
        self.widgets["ram_budget_gb"] = BudgetSlider(ram[1] if ram else 64)
        fm.addRow("Limit VRAM dla modelu", self.widgets["vram_budget_gb"])
        fm.addRow("Limit RAM (ostrzeżenie)", self.widgets["ram_budget_gb"])
        step = QComboBox()
        for label, val in (("0,5 GB", 0.5), ("1 GB", 1.0), ("Dowolny (0,1 GB)", 0.1)):
            step.addItem(label, val)
        step.currentIndexChanged.connect(lambda _: [self.widgets[k].set_step(step.currentData())
                                                    for k in ("vram_budget_gb", "ram_budget_gb")])
        fm.addRow("Krok suwaka", step)
        hint = QLabel(("Teraz wolne: %.1f GB z %.1f GB VRAM. " % (gpu[1] / 1024, gpu[0] / 1024) if gpu else
                       "Nie odczytano karty (nvidia-smi). ") +
                      "W trybie budżetu kontekst ustawiasz sam (0 = auto), reszta dobiera się przy starcie modelu.")
        hint.setWordWrap(True)
        fm.addRow(hint)
        self.memory_note = QLabel("")
        self.memory_note.setWordWrap(True)
        fm.addRow(self.memory_note)
        tabs.addTab(mem, "Pamięć")

        smp = QWidget()
        f2 = QFormLayout(smp)
        f2.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        for spec in SAMPLING_FIELDS:
            f2.addRow(spec[1], self._make(spec))
        self.system_prompt = QPlainTextEdit()
        self.system_prompt.setMinimumHeight(140)
        f2.addRow("Prompt systemowy", self.system_prompt)
        tabs.addTab(smp, "Próbkowanie i prompt")
        tabs.addTab(ContextPanel(cfg), "Kontekst")
        tabs.addTab(ToolsPanel(cfg), "Narzędzia")
        tabs.addTab(InternetPanel(cfg), "Internet")
        tabs.addTab(RemotePanel(cfg), "Model sieciowy")
        tabs.addTab(UpdatePanel(cfg), "Aktualizacje")

        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setMaximumHeight(80)
        btns = QDialogButtonBox()
        b_save = btns.addButton("Zapisz", QDialogButtonBox.ButtonRole.AcceptRole)
        b_new = btns.addButton("Zapisz jako nowy profil", QDialogButtonBox.ButtonRole.ActionRole)
        b_cancel = btns.addButton("Anuluj", QDialogButtonBox.ButtonRole.RejectRole)
        b_save.clicked.connect(lambda: self._finish("save"))
        b_new.clicked.connect(lambda: self._finish("new"))
        b_cancel.clicked.connect(self.reject)

        lay = QVBoxLayout(self)
        lay.addWidget(tabs)
        lay.addWidget(QLabel("Podgląd komendy serwera"))
        lay.addWidget(self.preview)
        lay.addWidget(btns)
        self._fill(cfg.active_profile())
        self.widgets["memory_mode"].currentIndexChanged.connect(self._mode_changed)
        self._mode_changed()
        for w in self.widgets.values():
            self._connect_change(w)
        self.binary.textChanged.connect(self._update_preview)
        self._update_preview()

    # --- widgets
    def _with_browse(self, edit, is_model):
        start = self.cfg.data["models_dir"] if is_model else "/usr/local/bin"
        field = PathField(edit, suffix=".gguf" if is_model else "", start=start)
        if is_model:
            d = QPushButton("Wykryj")
            d.clicked.connect(lambda: self._pick_detected(edit, field))
            field.row.addWidget(d)
        return field

    def _pick_detected(self, edit, field):
        if getattr(self, "picker", None) is not None:
            self.picker.setVisible(not self.picker.isVisible())
            return
        self.picker = ModelPickerDialog(model_rows(self.cfg), self)
        self.picker.setWindowFlags(Qt.WindowType.Widget)
        self.picker.setMinimumHeight(300)

        def done(result):
            if result and self.picker.selected:
                edit.setText(self.picker.selected)
                mem = self.cfg.recall_model(self.picker.selected)
                if mem:
                    for k, v in mem["settings"].items():
                        if k in self.widgets:
                            self._set(k, v)
                    self.memory_note.setText("Przywrócono ustawienia zapamiętane dla tego modelu (%s)." % mem["date"])
        self.picker.finished.connect(done)
        field.lay.addWidget(self.picker)
        self.picker.show()

    def _make(self, spec):
        key, _label, kind, extra = spec
        if kind == "text":
            w = QLineEdit()
            container = w
        elif kind == "file":
            w = QLineEdit()
            container = self._with_browse(w, True)
        elif kind == "int":
            w = QSpinBox()
            w.setRange(extra[0], extra[1])
            w.setSingleStep(extra[2])
            if key == "ngl":
                w.setSpecialValueText("auto (nie przekazuj)")
            container = w
        elif kind == "float":
            w = QDoubleSpinBox()
            w.setRange(extra[0], extra[1])
            w.setSingleStep(extra[2])
            w.setDecimals(2)
            container = w
        elif kind == "choice":
            w = QComboBox()
            w.addItems(extra)
            container = w
        else:
            w = QCheckBox()
            container = w
        self.widgets[key] = w
        return container

    def _connect_change(self, w):
        if isinstance(w, QComboBox) and w is self.widgets.get("memory_mode"):
            w.currentIndexChanged.connect(self._update_preview)
            return
        for sig in ("textChanged", "valueChanged", "currentTextChanged", "toggled"):
            if hasattr(w, sig):
                getattr(w, sig).connect(self._update_preview)
                return

    def _set(self, key, value):
        w = self.widgets[key]
        if isinstance(w, QLineEdit):
            w.setText(str(value))
        elif isinstance(w, (QSpinBox,)):
            w.setValue(int(value))
        elif isinstance(w, (QDoubleSpinBox, BudgetSlider)):
            w.setValue(float(value))
        elif key == "memory_mode":
            w.setCurrentIndex(max(0, w.findData(value)))
        elif isinstance(w, QComboBox):
            w.setCurrentText(str(value))
        else:
            w.setChecked(bool(value))

    def _get(self, key):
        w = self.widgets[key]
        if isinstance(w, QLineEdit):
            return w.text().strip()
        if key == "memory_mode":
            return w.currentData()
        if isinstance(w, (QSpinBox, QDoubleSpinBox, BudgetSlider)):
            return w.value()
        if isinstance(w, QComboBox):
            return w.currentText()
        return w.isChecked()

    def _fill(self, profile):
        for key in self.widgets:
            self._set(key, profile[key])
        self.system_prompt.setPlainText(profile.get("system_prompt", ""))

    def collect_profile(self) -> dict:
        p = copy.deepcopy(self.cfg.active_profile())
        for key in self.widgets:
            p[key] = self._get(key)
        p["system_prompt"] = self.system_prompt.toPlainText().strip()
        return p

    def _mode_changed(self, *_):
        manual = self.widgets["memory_mode"].currentData() == "manual"
        for k in ("ngl", "n_cpu_moe", "fit", "fit_target"):
            self.widgets[k].setEnabled(manual)
        for k in ("vram_budget_gb", "ram_budget_gb"):
            self.widgets[k].setEnabled(not manual)
        self._update_preview()

    def _update_preview(self, *_):
        if not hasattr(self, "preview"):
            return
        try:
            p = self.collect_profile()
            if p["memory_mode"] == "budget":
                p, _notes = budget.effective_profile(p, budget.gpu_memory(), 0)
            self.preview.setPlainText(command_text(p, self.binary.text().strip()))
        except Exception as e:  # noqa: BLE001
            self.preview.setPlainText("(błąd w argumentach: %s)" % e)

    def _finish(self, mode):
        self.mode = mode
        self.accept()

    def _detect_binaries(self):
        paths = discovery.find_binaries([self.binary.text().strip()])
        self.found.clear()
        self.found.setVisible(bool(paths))
        if not paths:
            self.detect_status.setText("Nie znaleziono llama-server. Zbuduj go albo wskaż plik ręcznie.")
            return
        self.detect_status.setText("Sprawdzam %d plików…" % len(paths))
        self.btn_detect.setEnabled(False)
        w = ProbeWorker(paths)
        _ACTIVE.add(w)
        w.result.connect(self._on_probe)
        w.finished.connect(lambda: (_ACTIVE.discard(w), self._probe_done()))
        w.start()

    def _on_probe(self, info):
        if info["gpu"]:
            txt = "%s\n%s · GPU: %s" % (info["path"], info["version"] or "?", "; ".join(info["devices"]))
        elif info["ok"]:
            txt = "%s\n%s · BRAK GPU (tylko CPU)" % (info["path"], info["version"] or "?")
        else:
            txt = "%s\nnie uruchamia się" % info["path"]
        it = QListWidgetItem(txt)
        it.setData(Qt.ItemDataRole.UserRole, info["path"])
        self.found.addItem(it)
        if info["gpu"] and not self.found.currentItem():
            self.found.setCurrentItem(it)
            self.binary.setText(info["path"])

    def _probe_done(self):
        self.btn_detect.setEnabled(True)
        self.detect_status.setText("Gotowe. Kliknij wpis, żeby go wybrać (zaznaczono pierwszy z GPU).")

    def binary_path(self) -> str:
        return self.binary.text().strip()


class LogsDialog(QDialog):
    def __init__(self, server, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Logi llama-server")
        self.resize(820, 520)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setMaximumBlockCount(5000)
        self.view.setPlainText("\n".join(server.lines))
        lay = QVBoxLayout(self)
        lay.addWidget(self.view)
        server.log.connect(self.view.appendPlainText)


_ACTIVE = set()   # keeps running probe threads alive even if the dialog closes


class ProbeWorker(QThread):
    result = pyqtSignal(dict)

    def __init__(self, paths):
        super().__init__()
        self.paths = paths

    def run(self):
        for p in self.paths:
            self.result.emit(discovery.probe_binary(p))


class ModelPickerDialog(QDialog):
    def __init__(self, models, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Wykryte modele")
        self.resize(760, 460)
        self.selected = None
        self.list = QListWidget()
        labels = {"mmproj": "projektor wizji, nie wybieraj jako model", "draft": "model pomocniczy"}
        for m in models:
            gb = m["size"] / 1024 ** 3
            parts = " · %d części" % m["parts"] if m["parts"] > 1 else ""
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
        lay.addWidget(QLabel("Znaleziono %d plików GGUF (modele dzielone pokazane raz)." % len(models)))
        lay.addWidget(self.list)
        lay.addWidget(btns)

    def _ok(self):
        it = self.list.currentItem()
        if it:
            self.selected = it.data(Qt.ItemDataRole.UserRole)
            self.accept()
