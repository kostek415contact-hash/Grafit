"""Settings and log dialogs."""
import copy

from PyQt6.QtCore import QThread, Qt, pyqtSignal
from PyQt6.QtWidgets import (QApplication, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                             QFrame, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QPlainTextEdit, QSlider, QPushButton, QSpinBox, QVBoxLayout,
                             QWidget)

from . import budget, discovery, estimate, gguf
from .config import DEFAULT_PROFILE
from .modelpage import MemoryPanel, SliderField
from .rows import Form, SettingRow, SettingsNav, Switch
from .updater import UpdatePanel
from .widgets import ContextPanel, InternetPanel, PathField, RemotePanel, ToolsPanel
from .sysinfo import ram_gb
from .server import command_text

# key, label, kind, extra ("slider": low, high, step, special text, decimals, highest typed value)
SAMPLING_FIELDS = [
    ("temperature", "Temperatura", "slider", (0.0, 2.0, 0.05, "", 2, 5.0)),
    ("top_p", "Top P", "slider", (0.0, 1.0, 0.01, "", 2)),
    ("top_k", "Top K", "slider", (0, 100, 1, "Wyłączone", 0, 1000)),
    ("min_p", "Min P", "slider", (0.0, 1.0, 0.01, "Auto", 2)),
    ("repeat_penalty", "Kara za powtórzenia", "slider", (1.0, 2.0, 0.01, "Wyłączone", 2)),
    ("presence_penalty", "Kara za obecność", "slider", (0.0, 2.0, 0.05, "Wyłączone", 2)),
    ("max_tokens", "Maks. liczba tokenów", "slider", (0, 32768, 256, "Maks.", 0, 1048576)),
    ("seed", "Ziarno", "int", (-1, 2147483647, 1, "Losowe")),
]
CONTEXT_FIELD = ("ctx", "Kontekst", "slider", (0, 262144, 1024, "Auto", 0, 1048576))
LOAD_GROUPS = [
    ("PAMIĘĆ", [
        ("cache_k", "Typ cache KV: K", "choice", ["f16", "q8_0", "q4_0"]),
        ("cache_v", "Typ cache KV: V", "choice", ["f16", "q8_0", "q4_0"]),
        ("memory_mode", "Pamięć GPU", "data", [("Ręcznie", "manual"),
                                              ("Automatycznie (limit VRAM)", "budget")]),
        ("ngl", "Warstwy GPU", "slider", (-1, 99, 1, "Auto", 0, 999)),
        ("n_cpu_moe", "Warstwy MoE na CPU", "slider", (0, 99, 1, "Wyłączone", 0, 999)),
        ("vision", "Wizja (obrazy w czacie przez @)", "bool", None),
        ("mmproj", "Plik projektora wizji (puste = obok modelu)", "text", None),
    ]),
    ("SZYBKOŚĆ", [
        ("spec", "Dekodowanie spekulatywne", "data", [("Wyłączone", "off"), ("Z n-gramów (bez drugiego modelu)", "ngram")]),
        ("parallel", "Sloty równoległe", "int", (0, 64, 1, "automatycznie")),
        ("batch", "Rozmiar partii", "int", (0, 65536, 128, "automatycznie")),
        ("ubatch", "Rozmiar mikropartii", "int", (0, 65536, 64, "automatycznie")),
        ("tensor_split", "Równoległość tensorowa (2+ karty)", "bool", None),
        ("flash_attn", "Flash-attn", "choice", ["on", "off", "auto"]),
        ("threads", "Wątki CPU", "int", (0, 256, 1, "automatycznie")),
    ]),
    ("WYJŚCIE", [
        ("reasoning_budget", "Budżet rozumowania (tokeny)", "int", (-1, 1048576, 256, "bez limitu")),
        ("reasoning_message", "Komunikat budżetu rozumowania", "text", None),
        ("jinja", "Szablon czatu z modelu (--jinja)", "bool", None),
        ("chat_template", "Własny szablon czatu (puste = z modelu)", "multi", None),
    ]),
    ("SERWER", [
        ("load_mode", "Mmap / Mlock", "data", [("Automatycznie", "auto"), ("Mmap", "mmap"), ("Mlock", "mlock"),
                                              ("Mmap + Mlock", "mmap+mlock"), ("Bez mmap", "none")]),
        ("ctx_checkpoints", "Punkty kontrolne kontekstu", "int", (-1, 1024, 1, "automatycznie")),
        ("cache_ram", "RAM pamięci podręcznej (MiB)", "int", (-1, 1048576, 512, "automatycznie")),
        ("fit", "Auto-dopasowanie pamięci (--fit)", "choice", ["default", "on", "off"]),
        ("fit_target", "Zapas VRAM na kartę, MiB (--fit-target)", "text", None),
        ("fit_ctx", "Minimalny kontekst dla --fit", "int", (0, 1048576, 1024, "domyślny")),
        ("host", "Host", "text", None),
        ("port", "Port", "int", (1, 65535, 1, "")),
        ("extra_args", "Dodatkowe argumenty", "multi", None),
        ("lora", "Adapter LoRA (ścieżka)", "text", None),
    ]),
]
SAMPLING_KEYS = [s[0] for s in SAMPLING_FIELDS]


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
    if mem and mem.get("tps"):
        bits.append("ostatnio %.1f tok/s (%s)" % (mem["tps"], mem["date"]))
    return " · ".join(bits)


# one line under the title of a setting
HINTS = {
    "temperature": "Im wyżej, tym bardziej różne odpowiedzi. Do kodu zwykle nisko.",
    "top_p": "Model wybiera tylko spośród najbardziej prawdopodobnych słów.",
    "top_k": "Ile najlepszych kandydatów bierze pod uwagę.",
    "min_p": "Odrzuca słowa dużo mniej prawdopodobne od najlepszego.",
    "max_tokens": "Najdłuższa pojedyncza odpowiedź.",
    "seed": "Ta sama liczba daje powtarzalne odpowiedzi.",
    "ctx": "Ile tekstu model pamięta naraz. Większy kontekst zajmuje więcej pamięci.",
    "cache_k": "Mniejszy typ oszczędza VRAM.",
    "cache_v": "Mniejszy typ oszczędza VRAM.",
    "ngl": "Ile warstw trafia na kartę graficzną.",
    "n_cpu_moe": "Eksperci modelu MoE liczeni na procesorze, gdy brakuje VRAM.",
    "reasoning_budget": "Ile tokenów model może poświęcić na myślenie.",
    "extra_args": "Dopisywane do komendy llama-server.",
}


class SettingsDialog(QDialog):
    def __init__(self, cfg, parent=None, measured=None):
        super().__init__(parent)
        self.setWindowTitle("Ustawienia")
        self.measured = measured
        self.gpu = budget.gpu_memory()
        self.cfg = cfg
        self.mode = None            # "save" | "new"
        self.widgets = {}
        tabs = self.sections = SettingsNav()
        tabs.addGroup("Aplikacja")

        app_tab = QWidget()
        f0 = Form(app_tab)
        f0.setContentsMargins(0, 0, 0, 0)
        self.binary = QLineEdit(cfg.data["server_binary"])
        f0.addRow("Plik llama-server", self._with_browse(self.binary, False),
                  "Pełna ścieżka albo nazwa z PATH.")
        self.btn_detect = QPushButton("Wykryj automatycznie")
        self.btn_detect.clicked.connect(self._detect_binaries)
        self.detect_status = QLabel("")
        self.found = QListWidget()
        self.found.setMaximumHeight(150)
        self.found.itemClicked.connect(lambda it: self.binary.setText(it.data(Qt.ItemDataRole.UserRole)))
        f0.addRow(self.btn_detect, self.detect_status)
        f0.addRow(self.found)
        self.found.hide()
        f0.addRow(QLabel("Działanie", objectName="group"))
        self.notify = self._app_switch("notify", True)
        f0.addRow("Powiadomienia systemowe", self.notify, "Długa odpowiedź, czekająca zgoda, gotowy obraz.")
        self.tray = self._app_switch("close_to_tray", False)
        f0.addRow("Zamykaj do zasobnika", self.tray,
                  "Zamknięcie okna chowa Grafit, a model zostaje w pamięci.")
        f0.addRow(QLabel("Aktualizacje", objectName="group"))
        f0.addRow(UpdatePanel(cfg))
        tabs.addTab(app_tab, "Ogólne", "settings", "Preferencje całej aplikacji.")
        tabs.addGroup("Model")

        smp = QWidget()
        f2 = Form(smp, {spec[1]: HINTS.get(spec[0], "") for spec in SAMPLING_FIELDS})
        f2.setContentsMargins(0, 0, 0, 0)
        self.system_prompt = QPlainTextEdit()
        self.system_prompt.setFixedHeight(110)
        f2.addRow("Prompt systemowy", self.system_prompt)
        for spec in SAMPLING_FIELDS:
            f2.addRow(spec[1], self._make(spec))
        b = QPushButton("Resetuj próbkowanie")
        b.clicked.connect(lambda: self._reset(SAMPLING_KEYS))
        f2.addRow(b)
        tabs.addTab(smp, "Prompt i generowanie", "new", "Jak model odpowiada w tym profilu.")

        load = QWidget()
        hints = {spec[1]: HINTS.get(spec[0], "") for spec in [CONTEXT_FIELD] + [x for _t, g in LOAD_GROUPS for x in g]}
        f1 = Form(load, hints)
        f1.setContentsMargins(0, 0, 0, 0)
        f1.addRow("Nazwa profilu", self._make(("name", "", "text", None)))
        f1.addRow("Plik modelu (GGUF)", self._make(("model_path", "", "file", None)))
        self.memory_note = QLabel("")
        self.memory_note.setWordWrap(True)
        f1.addRow(self.memory_note)
        self.memory_panel = MemoryPanel()
        f1.addRow(self.memory_panel)
        f1.addRow(CONTEXT_FIELD[1], self._make(CONTEXT_FIELD))
        self.advanced = Switch("Ustawienia zaawansowane")
        self.advanced.setChecked(True)
        f1.addRow(self.advanced)
        adv = QWidget()
        fa = Form(adv, hints)
        fa.setContentsMargins(0, 0, 0, 0)
        for title, specs in LOAD_GROUPS:
            fa.addRow(QLabel(title, objectName="group"))
            for spec in specs:
                fa.addRow(spec[1], self._make(spec))
                if spec[0] == "memory_mode":
                    self._budget_rows(fa)
        f1.addRow(adv)
        self.advanced.toggled.connect(adv.setVisible)
        f1.addRow("Zapamiętaj dla tego modelu", self._make(("remember", "", "bool", None)),
                  "Zawsze wczytuj ten model z tymi ustawieniami.")
        b = QPushButton("Resetuj wszystko")
        b.clicked.connect(lambda: self._reset([k for k in self.widgets if k not in ("name", "model_path")], True))
        f1.addRow(b)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setFixedHeight(90)
        f1.addRow("Podgląd komendy serwera", self.preview)
        tabs.addTab(load, "Wczytywanie modelu", "model", "Pamięć, szybkość i serwer dla tego profilu.")
        tabs.addTab(ContextPanel(cfg), "Kontekst", "logs", "Co dzieje się, gdy czat robi się długi.")
        tabs.addGroup("Agent i połączenia")
        tabs.addTab(ToolsPanel(cfg), "Narzędzia", "folder", "Programy, z których korzysta Grafit.")
        tabs.addTab(InternetPanel(cfg), "Internet", "search", "Dostęp modelu do sieci.")
        tabs.addTab(RemotePanel(cfg), "Model sieciowy", "panel", "Opcjonalny model zgodny z API OpenAI.")

        btns = QDialogButtonBox()
        b_save = btns.addButton("Zapisz", QDialogButtonBox.ButtonRole.AcceptRole)
        b_new = btns.addButton("Zapisz jako nowy profil", QDialogButtonBox.ButtonRole.ActionRole)
        b_cancel = btns.addButton("Anuluj", QDialogButtonBox.ButtonRole.RejectRole)
        b_save.clicked.connect(lambda: self._finish("save"))
        b_new.clicked.connect(lambda: self._finish("new"))
        b_cancel.clicked.connect(self.reject)

        card = QFrame(objectName="setcard")
        card.setMaximumWidth(1120)
        cv = QVBoxLayout(card)
        cv.setContentsMargins(1, 1, 1, 1)
        cv.setSpacing(0)
        self.btn_close = QPushButton("✕", objectName="iconbtn")
        self.btn_close.setToolTip("Zamknij (Esc)")
        self.btn_close.clicked.connect(self.reject)
        cv.addWidget(tabs, 1)
        foot = QHBoxLayout()
        foot.setContentsMargins(16, 8, 16, 12)
        foot.addStretch(1)
        foot.addWidget(btns)
        cv.addLayout(foot)
        # the close button floats over the top right corner of the card
        self.btn_close.setParent(card)
        self.btn_close.resize(34, 32)
        self.card = card

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addStretch(1)
        lay.addWidget(card, 100)
        lay.addStretch(1)
        self._fill(cfg.active_profile())
        self.widgets["memory_mode"].currentIndexChanged.connect(self._mode_changed)
        self._mode_changed()
        for w in self.widgets.values():
            self._connect_change(w)
        self.widgets["model_path"].textChanged.connect(self._model_changed)
        self.binary.textChanged.connect(self._update_preview)
        self._update_preview()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.layout().activate()
        self.btn_close.move(self.card.width() - 46, 10)
        self.btn_close.raise_()

    def showEvent(self, e):
        super().showEvent(e)
        self.btn_close.move(self.card.width() - 46, 10)
        self.btn_close.raise_()

    def _app_switch(self, key, default):
        box = Switch()
        box.setChecked(bool(self.cfg.data.get(key, default)))

        def save(on):
            self.cfg.data[key] = bool(on)
            self.cfg.save()
        box.toggled.connect(save)
        return box

    def _budget_rows(self, form):
        ram = ram_gb()
        self.widgets["vram_budget_gb"] = BudgetSlider(self.gpu[0] / 1024 if self.gpu else 24)
        self.widgets["ram_budget_gb"] = BudgetSlider(ram[1] if ram else 64)
        form.addRow("Limit VRAM dla modelu", self.widgets["vram_budget_gb"])
        form.addRow("Limit RAM (ostrzeżenie)", self.widgets["ram_budget_gb"])
        step = QComboBox()
        for label, val in (("0,5 GB", 0.5), ("1 GB", 1.0), ("Dowolny (0,1 GB)", 0.1)):
            step.addItem(label, val)
        step.currentIndexChanged.connect(lambda _: [self.widgets[k].set_step(step.currentData())
                                                    for k in ("vram_budget_gb", "ram_budget_gb")])
        form.addRow("Krok suwaka limitów", step)

    def _reset(self, keys, prompt=False):
        for k in keys:
            self._set(k, DEFAULT_PROFILE[k])
        if prompt:
            self.system_prompt.setPlainText(DEFAULT_PROFILE["system_prompt"])
        self._update_preview()

    def _model_changed(self, *_):
        data = estimate.model_tensors(self.widgets["model_path"].text().strip())
        layers, ctx_max = 98, 262144
        if data:
            kv = data[0]
            arch = kv.get("general.architecture", "")
            layers = kv.get(arch + ".block_count") or layers
            ctx_max = kv.get(arch + ".context_length") or ctx_max
        self.widgets["ngl"].set_high(layers + 1)
        self.widgets["n_cpu_moe"].set_high(layers)
        self.widgets["ctx"].set_high(ctx_max)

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
            w.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
            w.setRange(extra[0], extra[1])
            w.setSingleStep(extra[2])
            if extra[3]:
                w.setSpecialValueText(extra[3])
            container = w
        elif kind == "slider":
            w = SliderField(*extra)
            container = w
        elif kind == "data":
            w = QComboBox()
            for label, value in extra:
                w.addItem(label, value)
            container = w
        elif kind == "multi":
            w = QPlainTextEdit()
            w.setFixedHeight(80)
            container = w
        elif kind == "choice":
            w = QComboBox()
            w.addItems(extra)
            container = w
        else:
            w = Switch()
            container = w
        self.widgets[key] = w
        return container

    def _connect_change(self, w):
        for sig in ("currentIndexChanged", "textChanged", "valueChanged", "toggled"):
            if hasattr(w, sig):
                getattr(w, sig).connect(self._update_preview)
                return

    def _set(self, key, value):
        w = self.widgets[key]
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

    def _get(self, key):
        w = self.widgets[key]
        if isinstance(w, QLineEdit):
            return w.text().strip()
        if isinstance(w, QPlainTextEdit):
            return w.toPlainText().strip()
        if isinstance(w, (QSpinBox, SliderField, BudgetSlider)):
            return w.value()
        if isinstance(w, QComboBox):
            return w.currentData() if w.itemData(0) is not None else w.currentText()
        return w.isChecked()

    def _fill(self, profile):
        self._set("model_path", profile["model_path"])
        self._model_changed()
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
            self.memory_panel.update_for(p, self.gpu, self.measured)
            if p["vision"]:
                p["mmproj_path"] = p["mmproj"] or discovery.find_mmproj(p["model_path"])
            if p["chat_template"]:
                p["chat_template_file"] = "<własny szablon>"
            if p["memory_mode"] == "budget":
                p, _notes = budget.effective_profile(p, self.gpu, 0)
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
