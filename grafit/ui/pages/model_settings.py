"""The settings page of one model."""
import copy
import os

from PyQt6.QtCore import QThread, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QMenu, QComboBox, QDialog, QDialogButtonBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QStackedWidget, QVBoxLayout,
    QWidget)

from ...llm import budget, discovery, estimate
from ...core.config import DEFAULT_PROFILE
from ...llm.discovery import SPLIT_RE
from ..icons import icon
from ..modelhub import NameLabel, quant_of
from ..modelpage import MemoryPanel, SliderField
from ..rows import Combo, Form, Info, SettingRow, Switch
from ...system.sysinfo import ram_gb
from ...llm.server import command_text
from ...core.i18n import tr
from ...core import profile_files
from .settings_fields import (
    BudgetSlider, CONTEXT_FIELD, GENERATION_GROUPS, HELP, LOAD_GROUPS, SAMPLING_FIELDS, describe_info)


class ModelSettingsDialog(QDialog):
    """Settings of one model, kept in its own named profiles. Nothing is stored until "Zapisz"."""
    applied = pyqtSignal(str)          # "save" or "load"

    def __init__(self, cfg, parent=None, measured=None, path=None):
        super().__init__(parent)
        self.cfg, self.measured = cfg, measured
        self.path = cfg.active_profile().get("model_path", "") if path is None else path
        self.gpu = budget.gpu_memory()
        self.mode = None            # "save" | "load"
        self.widgets = {}
        self.rows = {}
        rows = cfg.profiles_of(self.path)
        self.drafts = [copy.deepcopy(cfg.profiles[i]) for i in rows] or [cfg.new_profile(self.path)]
        chosen = cfg.profile_index(self.path)
        self.current = rows.index(chosen) if chosen in rows else 0

        v = QVBoxLayout(self)
        v.setContentsMargins(16, 10, 16, 12)
        v.setSpacing(8)

        head = QHBoxLayout()
        self.btn_back = QPushButton("‹", objectName="iconbtn")
        self.btn_back.setToolTip(tr("Wróć do listy bez zapisywania (Esc)"))
        self.btn_back.clicked.connect(self.reject)
        head.addWidget(self.btn_back)
        name = os.path.basename(self.path)
        short = SPLIT_RE.sub("", name).removesuffix(".gguf")
        quant = quant_of(name) if quant_of(name) != name else ""
        if quant and short.endswith(quant):
            short = short[:-len(quant)].rstrip("-_.")
        title = NameLabel("%s · %s" % (short, quant) if quant else short or tr("Ustawienia modelu"))
        title.setObjectName("rowtitle")
        title.setToolTip(self.path)
        head.addWidget(title, 1)
        self.tabs = []
        self.stack = QStackedWidget()
        for i, label in enumerate((tr("Wczytywanie"), tr("Generowanie"))):
            b = QPushButton(label, objectName="view", checkable=True)
            b.clicked.connect(lambda _=False, n=i: self.show_tab(n))
            head.addWidget(b)
            self.tabs.append(b)
        v.addLayout(head)
        v.addWidget(self.stack, 1)
        self._load_tab()
        self._generation_tab()

        # the profile and the actions, always in reach at the bottom
        line = QFrame(objectName="hline")
        line.setFixedHeight(1)
        v.addWidget(line)
        bar = QHBoxLayout()
        bar.addWidget(QLabel(tr("Profil"), objectName="rowtitle"))
        bar.addWidget(Info(tr("Zestaw ustawień tego modelu, np. „Kodowanie” i „Długi kontekst”. Model wczytuje się "
                           "z profilem wybranym tutaj albo na liście modeli.")))
        self.profile_list = Combo()
        self.profile_list.activated.connect(self._chose)
        bar.addWidget(self.profile_list, 1)
        self.btn_new = QPushButton("+", objectName="iconbtn")
        self.btn_new.setToolTip(tr("Nowy profil (kopia bieżącego)"))
        self.btn_new.clicked.connect(lambda _=False: self.add_profile())
        self.btn_rename = QPushButton("✎", objectName="iconbtn")
        self.btn_rename.setToolTip(tr("Zmień nazwę profilu"))
        self.btn_rename.clicked.connect(lambda _=False: self.rename())
        self.btn_delete = QPushButton("", objectName="iconbtn")
        self.btn_delete.setIcon(icon("trash"))
        self.btn_delete.setToolTip(tr("Usuń profil"))
        self.btn_delete.clicked.connect(lambda _=False: self.delete_profile())
        self.btn_files = QPushButton("⋯", objectName="iconbtn")
        self.btn_files.setToolTip(tr("Eksport i import profilu"))
        self.btn_files.clicked.connect(lambda _=False: self.files_menu().popup(
            self.btn_files.mapToGlobal(self.btn_files.rect().topLeft())))
        for w in (self.btn_new, self.btn_rename, self.btn_delete, self.btn_files):
            bar.addWidget(w)
        v.addLayout(bar)
        self.name_edit = self._make(("name", "", "text", None))
        self.name_edit.setPlaceholderText(tr("Nazwa profilu"))
        self.name_edit.hide()
        self.name_edit.editingFinished.connect(self._renamed)
        v.addWidget(self.name_edit)
        keep = QHBoxLayout()
        keep.addWidget(self._make(("remember", "", "bool", None)))
        self.widgets["remember"].setText(tr("Zawsze wczytuj z tymi ustawieniami"))
        keep.addWidget(Info(tr("Ustawienia wrócą same, nawet po usunięciu i ponownym dodaniu modelu.")))
        keep.addStretch(1)
        v.addLayout(keep)
        self.status = QLabel("", objectName="muted")
        keep.addWidget(self.status)
        foot = QHBoxLayout()
        self.btn_load = QPushButton(tr("Wczytaj model"), objectName="primary")
        self.btn_load.clicked.connect(lambda _=False: self._finish("load"))
        self.btn_load.setVisible(bool(self.path))
        self.btn_save = QPushButton(tr("Zapisz"))
        self.btn_save.clicked.connect(lambda _=False: self._finish("save"))
        self.btn_reset = QPushButton(tr("Resetuj wszystko"))
        self.btn_reset.clicked.connect(lambda _=False: self._reset(
            [k for k in self.widgets if k not in ("name", "remember")], True))
        for w in (self.btn_load, self.btn_save, self.btn_reset):
            foot.addWidget(w)
        foot.addStretch(1)
        v.addLayout(foot)

        self._fill(self.drafts[self.current])
        self._refresh_profile_list()
        self.widgets["memory_mode"].currentIndexChanged.connect(self._mode_changed)
        self._mode_changed()
        for w in self.widgets.values():
            self._connect_change(w)
        self.system_prompt.textChanged.connect(self._update_preview)
        self.show_tab(0)
        self._update_preview()

    # --- layout
    def _page(self):
        page = QWidget()
        form = Form(page)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        page.setContentsMargins(0, 0, 12, 0)
        area.setWidget(page)
        self.stack.addWidget(area)
        return form

    def _row(self, form, key, title, control):
        row = SettingRow(title, control, HELP.get(key, ""))
        form.addWidget(row)
        if key in DEFAULT_PROFILE and key not in ("name", "model_path"):
            self.rows[key] = row
            row.reset.clicked.connect(lambda _=False, k=key: self._reset([k]))
        return row

    def _load_tab(self):
        form = self._page()
        self.memory_panel = MemoryPanel()
        form.addWidget(self.memory_panel)
        self._row(form, "ctx", tr("Kontekst"), self._make(CONTEXT_FIELD))
        titles = {"PAMIĘĆ": tr("PAMIĘĆ")}
        for title, specs in LOAD_GROUPS:
            if title == "SERWER":
                self.advanced = Switch(tr("Pokaż ustawienia serwera (dla zaawansowanych)"))
                form.addWidget(self.advanced)
                server = QWidget()
                inner = Form(server)
                form.addWidget(server)
                server.setVisible(False)
                self.advanced.toggled.connect(server.setVisible)
                target = inner
            else:
                target = form
            target.addWidget(QLabel(titles.get(title, title), objectName="group"))
            for spec in specs:
                self._row(target, spec[0], spec[1], self._make(spec))
                if spec[0] == "memory_mode":
                    self._budget_rows(target)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setFixedHeight(90)
        inner.addWidget(SettingRow(tr("Podgląd komendy serwera"), self.preview,
                                   tr("Tak Grafit uruchomi llama-server z tymi ustawieniami.")))

    def _generation_tab(self):
        form = self._page()
        self.system_prompt = QPlainTextEdit()
        self.system_prompt.setFixedHeight(100)
        self._row(form, "system_prompt", tr("Prompt systemowy"), self.system_prompt)
        specs = {s[0]: s for s in SAMPLING_FIELDS}
        for title, keys in GENERATION_GROUPS:
            form.addWidget(QLabel(title, objectName="group"))
            for key in keys:
                self._row(form, key, specs[key][1], self._make(specs[key]))

    def show_tab(self, index: int):
        self.stack.setCurrentIndex(index)
        for i, b in enumerate(self.tabs):
            b.setChecked(i == index)

    # --- profiles
    def _refresh_profile_list(self):
        self.profile_list.clear()
        self.profile_list.addItems([p["name"] for p in self.drafts])
        self.profile_list.insertSeparator(len(self.drafts))
        self.profile_list.addItem(tr("Ustawienia domyślne"), "defaults")
        self.profile_list.setCurrentIndex(self.current)
        self.btn_delete.setEnabled(len(self.drafts) > 1)

    def _chose(self, index: int):
        if self.profile_list.itemData(index) == "defaults":
            self.use_defaults()
        else:
            self.switch_profile(index)

    def use_defaults(self):
        """A profile holding the default values; it is created the first time it is asked for."""
        index = next((i for i, p in enumerate(self.drafts) if p["name"] == tr("Domyślne")), None)
        if index is None:
            self.add_profile(tr("Domyślne"))
            self._reset([k for k in self.widgets if k not in ("name", "remember")], True)
        else:
            self.switch_profile(index)

    def rename(self):
        self.name_edit.setVisible(self.name_edit.isHidden())
        if not self.name_edit.isHidden():
            self.name_edit.setFocus()
            self.name_edit.selectAll()

    def _renamed(self):
        self.drafts[self.current] = self.collect_profile()
        self._refresh_profile_list()

    def switch_profile(self, index: int):
        """Keep the edits of the shown profile and show another one."""
        self.drafts[self.current] = self.collect_profile()
        self.current = index
        self._fill(self.drafts[index])
        self._refresh_profile_list()
        self._mode_changed()

    def add_profile(self, name: str = ""):
        self.drafts[self.current] = self.collect_profile()
        copy_of = copy.deepcopy(self.drafts[self.current])
        taken = {p["name"] for p in self.drafts}
        n = len(self.drafts) + 1
        while not name or name in taken:
            name, n = tr("Profil %d") % n, n + 1
        copy_of["name"] = name
        self.drafts.append(copy_of)
        self.current = len(self.drafts) - 1
        self._fill(copy_of)
        self._refresh_profile_list()

    def delete_profile(self):
        if len(self.drafts) < 2:
            return
        del self.drafts[self.current]
        self.current = max(0, self.current - 1)
        self._fill(self.drafts[self.current])
        self._refresh_profile_list()
        self._mode_changed()

    def profiles_to_save(self):
        self.drafts[self.current] = self.collect_profile()
        return self.drafts, self.current

    # --- profiles as files
    def files_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.addAction(tr("Eksportuj ten profil")).triggered.connect(lambda _=False: self.export_profile())
        sub = menu.addMenu(tr("Importuj profil"))
        for path in profile_files.files():
            sub.addAction(path.stem.replace("&", "&&")).triggered.connect(
                lambda _=False, p=path: self.import_profile(p))
        if sub.isEmpty():
            sub.addAction(tr("Brak plików w %s") % profile_files.folder()).setEnabled(False)
        return menu

    def export_profile(self):
        name = SPLIT_RE.sub("", os.path.basename(self.path)).removesuffix(".gguf")
        try:
            path = profile_files.export(self.collect_profile(), name)
        except OSError as e:
            self.status.setText(tr("Nie udało się zapisać: %s") % e)
            return
        self.status.setText(tr("Zapisano: %s") % path)

    def import_profile(self, path):
        """The file becomes one more profile of this model; "Zapisz" keeps it."""
        try:
            name, settings = profile_files.read(path)
        except (OSError, ValueError):
            self.status.setText(tr("To nie jest plik profilu Grafita."))
            return
        self.add_profile("" if name in {p["name"] for p in self.drafts} else name)
        self._fill(dict(self.collect_profile(), **settings))
        self._refresh_profile_list()
        self._mode_changed()
        self.status.setText(tr("Zaimportowano. Kliknij „Zapisz”, aby zachować."))

    # --- values
    def _fill(self, profile):
        self._set_limits()
        for key in self.widgets:
            if key in profile:
                self._set(key, profile[key])
        self.system_prompt.setPlainText(profile.get("system_prompt", ""))

    def collect_profile(self) -> dict:
        p = copy.deepcopy(self.drafts[self.current])
        for key in self.widgets:
            p[key] = self._get(key)
        p["model_path"] = self.path
        p["system_prompt"] = self.system_prompt.toPlainText().strip()
        return p

    def _reset(self, keys, prompt=False):
        for k in keys:
            if k == "system_prompt":
                prompt = True
            elif k in self.widgets:
                self._set(k, DEFAULT_PROFILE[k])
        if prompt:
            self.system_prompt.setPlainText(DEFAULT_PROFILE["system_prompt"])
        self._update_preview()

    def _set_limits(self):
        data = estimate.model_tensors(self.path)
        layers, ctx_max = 98, 262144
        if data:
            kv = data[0]
            arch = kv.get("general.architecture", "")
            layers = kv.get(arch + ".block_count") or layers
            ctx_max = kv.get(arch + ".context_length") or ctx_max
        self.widgets["ngl"].set_high(layers + 1)
        self.widgets["n_cpu_moe"].set_high(layers)
        self.widgets["ctx"].set_high(ctx_max)

    def _finish(self, mode):
        self.mode = mode
        self.status.setText(tr("Zapisano.") if mode == "save" else "")
        self.applied.emit(mode)

    def _budget_rows(self, form):
        ram = ram_gb()
        self.widgets["vram_budget_gb"] = BudgetSlider(self.gpu[0] / 1024 if self.gpu else 24)
        self.widgets["ram_budget_gb"] = BudgetSlider(ram[1] if ram else 64)
        self._row(form, "vram_budget_gb", tr("Limit VRAM dla modelu"), self.widgets["vram_budget_gb"])
        self._row(form, "ram_budget_gb", tr("Limit RAM (ostrzeżenie)"), self.widgets["ram_budget_gb"])
        step = self.budget_step = Combo()
        for label, val in ((tr("0,5 GB"), 0.5), ("1 GB", 1.0), (tr("Dowolny (0,1 GB)"), 0.1)):
            step.addItem(label, val)
        step.currentIndexChanged.connect(lambda _: [self.widgets[k].set_step(step.currentData())
                                                    for k in ("vram_budget_gb", "ram_budget_gb")])
        self._row(form, "budget_step", tr("Krok suwaka limitów"), step)

    def _make(self, spec):
        key, _label, kind, extra = spec
        if kind == "text":
            w = QLineEdit()
            container = w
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
            w = Combo()
            for label, value in extra:
                w.addItem(label, value)
            container = w
        elif kind == "multi":
            w = QPlainTextEdit()
            w.setFixedHeight(80)
            container = w
        elif kind == "choice":
            w = Combo()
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
            for key, row in self.rows.items():
                value = p.get(key, "")
                row.reset.setVisible(value != DEFAULT_PROFILE[key])
            self.memory_panel.update_for(p, self.gpu, self.measured)
            if p["vision"]:
                p["mmproj_path"] = p["mmproj"] or discovery.find_mmproj(p["model_path"])
            if p["chat_template"]:
                p["chat_template_file"] = tr("<własny szablon>")
            if p["memory_mode"] == "budget":
                p, _notes = budget.effective_profile(p, self.gpu, 0)
            self.preview.setPlainText(command_text(p, self.cfg.data["server_binary"]))
        except Exception as e:  # noqa: BLE001
            self.preview.setPlainText(tr("(błąd w argumentach: %s)") % e)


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
