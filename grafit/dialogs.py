"""Settings and log dialogs."""
import copy
import os

from PyQt6.QtCore import QThread, Qt, pyqtSignal
from PyQt6.QtWidgets import (QApplication, QComboBox, QDialog, QDialogButtonBox, 
                             QFrame, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QPlainTextEdit, QSlider, QPushButton, QScrollArea, QSpinBox, QStackedWidget,
                             QVBoxLayout, QWidget)

from . import budget, discovery, estimate, gguf
from .appearance import AppearancePanel
from .config import DEFAULT_PROFILE
from .discovery import SPLIT_RE
from .icons import icon
from .modelhub import NameLabel, quant_of
from .modelpage import MemoryPanel, SliderField
from .rows import Combo, Form, Info, SettingRow, SettingsNav, Switch
from .updater import UpdatePanel
from .widgets import ContextPanel, InternetPanel, PathField, RemotePanel, ToolsPanel
from .sysinfo import ram_gb
from .server import command_text
from .i18n import tr

# key, label, kind, extra ("slider": low, high, step, special text, decimals, highest typed value)
SAMPLING_FIELDS = [
    ("temperature", tr("Temperatura"), "slider", (0.0, 2.0, 0.05, "", 2, 5.0)),
    ("top_p", "Top P", "slider", (0.0, 1.0, 0.01, "", 2)),
    ("top_k", "Top K", "slider", (0, 100, 1, tr("Wyłączone"), 0, 1000)),
    ("min_p", "Min P", "slider", (0.0, 1.0, 0.01, "Auto", 2)),
    ("repeat_penalty", tr("Kara za powtórzenia"), "slider", (1.0, 2.0, 0.01, tr("Wyłączone"), 2)),
    ("presence_penalty", tr("Kara za obecność"), "slider", (0.0, 2.0, 0.05, tr("Wyłączone"), 2)),
    ("max_tokens", tr("Maks. liczba tokenów"), "slider", (0, 32768, 256, tr("Maks."), 0, 1048576)),
    ("seed", tr("Ziarno"), "int", (-1, 2147483647, 1, tr("Losowe"))),
]
CONTEXT_FIELD = ("ctx", tr("Kontekst"), "slider", (0, 262144, 1024, "Auto", 0, 1048576))
LOAD_GROUPS = [
    (tr("PAMIĘĆ"), [
        ("cache_k", tr("Typ cache KV: K"), "choice", ["f16", "q8_0", "q4_0"]),
        ("cache_v", tr("Typ cache KV: V"), "choice", ["f16", "q8_0", "q4_0"]),
        ("memory_mode", tr("Pamięć GPU"), "data", [(tr("Ręcznie"), "manual"),
                                              (tr("Automatycznie (limit VRAM)"), "budget")]),
        ("ngl", tr("Warstwy GPU"), "slider", (-1, 99, 1, "Auto", 0, 999)),
        ("n_cpu_moe", tr("Warstwy MoE na CPU"), "slider", (0, 99, 1, tr("Wyłączone"), 0, 999)),
        ("vision", tr("Wizja"), "bool", None),
        ("mmproj", tr("Plik projektora wizji"), "text", None),
    ]),
    (tr("SZYBKOŚĆ"), [
        ("spec", tr("Dekodowanie spekulatywne"), "data", [(tr("Wyłączone"), "off"), (tr("Z n-gramów (bez drugiego modelu)"), "ngram")]),
        ("parallel", tr("Sloty równoległe"), "int", (0, 64, 1, tr("automatycznie"))),
        ("batch", tr("Rozmiar partii"), "int", (0, 65536, 128, tr("automatycznie"))),
        ("ubatch", tr("Rozmiar mikropartii"), "int", (0, 65536, 64, tr("automatycznie"))),
        ("tensor_split", tr("Równoległość tensorowa"), "bool", None),
        ("flash_attn", "Flash-attn", "choice", ["on", "off", "auto"]),
        ("threads", tr("Wątki CPU"), "int", (0, 256, 1, tr("automatycznie"))),
    ]),
    (tr("WYJŚCIE"), [
        ("reasoning_budget", tr("Budżet rozumowania"), "int", (-1, 1048576, 256, tr("bez limitu"))),
        ("reasoning_message", tr("Komunikat budżetu"), "text", None),
        ("jinja", tr("Szablon z modelu (--jinja)"), "bool", None),
        ("chat_template", tr("Własny szablon czatu"), "multi", None),
    ]),
    ("SERWER", [
        ("load_mode", "Mmap / Mlock", "data", [(tr("Automatycznie"), "auto"), ("Mmap", "mmap"), ("Mlock", "mlock"),
                                              ("Mmap + Mlock", "mmap+mlock"), (tr("Bez mmap"), "none")]),
        ("ctx_checkpoints", tr("Punkty kontrolne kontekstu"), "int", (-1, 1024, 1, tr("automatycznie"))),
        ("cache_ram", tr("RAM na cache, MiB"), "int", (-1, 1048576, 512, tr("automatycznie"))),
        ("fit", tr("Auto-dopasowanie (--fit)"), "choice", ["default", "on", "off"]),
        ("fit_target", tr("Zapas VRAM, MiB"), "text", None),
        ("fit_ctx", tr("Minimalny kontekst dla --fit"), "int", (0, 1048576, 1024, tr("domyślny"))),
        ("host", "Host", "text", None),
        ("port", "Port", "int", (1, 65535, 1, "")),
        ("extra_args", tr("Dodatkowe argumenty"), "multi", None),
        ("lora", tr("Adapter LoRA"), "text", None),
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
        self.label.setText(tr("%.1f z %.1f GB") % (self.value(), self.maximum_gb))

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
        bits.append(tr("%d warstw") % i["layers"])
    if i.get("experts"):
        bits.append("MoE %d/%d" % (i.get("experts_used", 0), i["experts"]))
    if i.get("ctx_max"):
        bits.append(tr("maks. kontekst %dk") % (i["ctx_max"] // 1024))
    if i.get("tools") is not None:
        bits.append(tr("narzędzia: tak") if i["tools"] else tr("narzędzia: NIE"))
    mem = m.get("memory")
    if mem and mem.get("tps"):
        bits.append(tr("ostatnio %.1f tok/s (%s)") % (mem["tps"], mem["date"]))
    return " · ".join(bits)


HELP = {
    # generation
    "system_prompt": tr("Stała instrukcja dla modelu, wysyłana przed każdą rozmową. Im krótsza, tym więcej "
                     "miejsca zostaje na kod."),
    "temperature": tr("Jak bardzo losowe są odpowiedzi. 0,1–0,4 daje przewidywalny kod, około 1 bardziej "
                   "pomysłowe, ale częściej błędne teksty."),
    "top_p": tr("Model losuje tylko spośród słów, które razem mają tyle prawdopodobieństwa. 0,95 odcina "
             "najdziwniejsze, 1 niczego nie odcina."),
    "top_k": tr("Model wybiera tylko spośród tylu najbardziej prawdopodobnych słów. Mniej znaczy ostrożniej."),
    "min_p": tr("Odrzuca słowa dużo mniej prawdopodobne od najlepszego. Pomaga przy wyższej temperaturze."),
    "repeat_penalty": tr("Zniechęca do powtarzania tych samych słów. W kodzie zostaw wyłączone, bo kod się "
                      "naturalnie powtarza."),
    "presence_penalty": tr("Zniechęca do wracania do słów, które już padły. Przydaje się, gdy model się zapętla."),
    "max_tokens": tr("Najdłuższa pojedyncza odpowiedź. „Maks.” nie ogranicza. Uciętą odpowiedź dokończysz "
                  "przyciskiem „Kontynuuj”."),
    "seed": tr("Ta sama liczba przy tych samych ustawieniach daje powtarzalne odpowiedzi. „Losowe” za każdym "
            "razem inne."),
    # memory
    "ctx": tr("Ile tekstu (rozmowy i plików) model widzi naraz, w tokenach. Większy kontekst zajmuje więcej "
           "pamięci. „Auto” bierze wartość z modelu."),
    "cache_k": tr("Dokładność pamięci podręcznej rozmowy (klucze). q8_0 zajmuje mniej więcej połowę f16, q4_0 "
               "około ćwierć, ale może lekko pogorszyć odpowiedzi."),
    "cache_v": tr("Dokładność pamięci podręcznej rozmowy (wartości). Działa jak typ K; zwykle ustawia się oba "
               "tak samo."),
    "memory_mode": tr("Ręcznie: sam ustawiasz warstwy na karcie. Automatycznie: podajesz limit VRAM, a "
                   "llama-server sam dzieli model między kartę i RAM."),
    "vram_budget_gb": tr("Ile pamięci karty może zająć model. Resztę zostawiasz dla innych programów, np. Unity."),
    "ram_budget_gb": tr("Tylko ostrzeżenie: Grafit uprzedzi, gdy model może potrzebować więcej RAM. Nie da się "
                     "tego wymusić."),
    "budget_step": tr("O ile przeskakują suwaki limitów."),
    "ngl": tr("Ile warstw modelu liczy karta graficzna. Więcej znaczy szybciej, dopóki mieści się w VRAM. "
           "„Auto” zostawia decyzję llama-server."),
    "n_cpu_moe": tr("Dla modeli MoE (np. A3B): tyle warstw ma „ekspertów” liczonych na procesorze i w RAM. "
                 "Zwiększ, gdy brakuje VRAM."),
    "vision": tr("Pozwala wysłać modelowi obraz (przeciągnij go na czat). Wymaga pliku mmproj i zajmuje dodatkowo VRAM."),
    "mmproj": tr("Plik „oczu” modelu. Puste pole: Grafit szuka go obok modelu."),
    # speed
    "spec": tr("Zgaduje kolejne tokeny z tekstu, który już był. Przyspiesza przepisywanie kodu i nie wymaga "
            "drugiego modelu."),
    "parallel": tr("Ile rozmów serwer obsłuży naraz. Kontekst dzieli się między sloty, więc dla jednej osoby "
                "zostaw automatycznie."),
    "batch": tr("Ile tokenów promptu serwer przyjmuje w jednej porcji. Większa porcja czyta szybciej, ale "
             "potrzebuje więcej pamięci."),
    "ubatch": tr("Mniejsza porcja liczona naraz na karcie. Zmniejsz, gdy brakuje VRAM przy starcie."),
    "tensor_split": tr("Dzieli obliczenia między dwie lub więcej kart. Przy jednej karcie nie ma znaczenia."),
    "flash_attn": tr("Szybsza i oszczędniejsza metoda uwagi. Zwykle zostaw „on”."),
    "threads": tr("Ile wątków procesora liczy model. Zwykle najlepsza jest liczba rdzeni."),
    # output
    "reasoning_budget": tr("Ile tokenów model może poświęcić na myślenie przed odpowiedzią. 0 wyłącza myślenie."),
    "reasoning_message": tr("Tekst wstawiany, gdy skończy się budżet myślenia, żeby model przeszedł do odpowiedzi."),
    "jinja": tr("Używa szablonu rozmowy zapisanego w modelu. Potrzebne, żeby działały narzędzia (czytanie i "
             "zmiana plików)."),
    "chat_template": tr("Własny szablon rozmowy. Zmieniaj tylko, gdy szablon z modelu jest wadliwy."),
    # server
    "load_mode": tr("Jak wczytać plik modelu. Mmap startuje szybciej, Mlock trzyma model w RAM i nie pozwala "
                 "go zrzucić na dysk."),
    "ctx_checkpoints": tr("Ile punktów zapisu rozmowy serwer trzyma, żeby nie liczyć jej od początku."),
    "cache_ram": tr("Ile RAM (MiB) serwer może przeznaczyć na zapamiętane prompty. 0 wyłącza."),
    "fit": tr("llama-server sam dobiera ustawienia tak, żeby model zmieścił się w pamięci."),
    "fit_target": tr("Ile MiB VRAM zostawić wolne przy auto-dopasowaniu."),
    "fit_ctx": tr("Poniżej tego kontekstu auto-dopasowanie nie zejdzie."),
    "host": tr("Adres, na którym nasłuchuje serwer. 127.0.0.1 oznacza tylko ten komputer."),
    "port": tr("Numer portu serwera. Zmień, gdy inny program go zajmuje."),
    "extra_args": tr("Dopisywane na końcu komendy llama-server, dla opcji, których tu nie ma."),
    "lora": tr("Mała nakładka douczająca model. Puste pole: bez niej."),
}

GENERATION_GROUPS = [
    (tr("LOSOWOŚĆ"), ("temperature", "top_p", "top_k", "min_p")),
    (tr("POWTÓRZENIA I DŁUGOŚĆ"), ("repeat_penalty", "presence_penalty", "max_tokens", "seed")),
]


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
        for w in (self.btn_new, self.btn_rename, self.btn_delete):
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


class SettingsDialog(QDialog):
    """Settings of the application itself; those of a model live in ModelSettingsDialog."""

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Ustawienia"))
        self.cfg = cfg
        self.mode = None            # "save"
        tabs = self.sections = SettingsNav()
        tabs.addGroup(tr("Aplikacja"))

        app_tab = QWidget()
        f0 = Form(app_tab)
        f0.setContentsMargins(0, 0, 0, 0)
        self.binary = QLineEdit(cfg.data["server_binary"])
        f0.addRow(tr("Plik llama-server"), self._with_browse(self.binary),
                  tr("Pełna ścieżka albo nazwa z PATH."))
        self.btn_detect = QPushButton(tr("Wykryj automatycznie"))
        self.btn_detect.clicked.connect(self._detect_binaries)
        self.detect_status = QLabel("")
        self.found = QListWidget()
        self.found.setMaximumHeight(150)
        self.found.itemClicked.connect(lambda it: self.binary.setText(it.data(Qt.ItemDataRole.UserRole)))
        f0.addRow(self.btn_detect, self.detect_status)
        f0.addRow(self.found)
        self.found.hide()
        f0.addRow(QLabel(tr("Działanie"), objectName="group"))
        self.notify = self._app_switch("notify", True)
        f0.addRow(tr("Powiadomienia systemowe"), self.notify, tr("Długa odpowiedź, czekająca zgoda, gotowy obraz."))
        self.tray = self._app_switch("close_to_tray", False)
        f0.addRow(tr("Zamykaj do zasobnika"), self.tray,
                  tr("Zamknięcie okna chowa Grafit, a model zostaje w pamięci."))
        self.git_auto = self._app_switch("git_auto_message", True)
        f0.addRow(tr("Sam opisuj commity"), self.git_auto,
                  tr("Gdy opis na stronie Git jest pusty, Grafit wpisze nazwy zmienionych plików."))
        tabs.addTab(app_tab, tr("Ogólne"), "settings", tr("Preferencje całej aplikacji."))
        tabs.addTab(ContextPanel(cfg), tr("Kontekst"), "logs", tr("Co dzieje się, gdy czat robi się długi."))
        self.appearance = AppearancePanel(cfg, getattr(parent, "apply_theme", None))
        tabs.addTab(self.appearance, tr("Wygląd"), "image", tr("Motyw, kolory i widok czatu."))
        tabs.addGroup(tr("Agent i połączenia"))
        tabs.addTab(ToolsPanel(cfg), tr("Narzędzia"), "folder", tr("Programy, z których korzysta Grafit."))
        tabs.addTab(InternetPanel(cfg), "Internet", "search", tr("Dostęp modelu do sieci."))
        tabs.addTab(RemotePanel(cfg), tr("Model sieciowy"), "panel", tr("Opcjonalny model zgodny z API OpenAI."))

        tabs.addGroup(tr("Pomoc i programy"))
        tabs.addTab(UpdatePanel(cfg), tr("Aktualizacje"), "new", tr("Nowe wersje Grafit."))
        for name, icon_name, factory in getattr(parent, "tool_pages", lambda: [])():
            tabs.addPage(name, factory, icon_name)

        btns = QDialogButtonBox()
        b_save = btns.addButton(tr("Zapisz"), QDialogButtonBox.ButtonRole.AcceptRole)
        b_cancel = btns.addButton(tr("Anuluj"), QDialogButtonBox.ButtonRole.RejectRole)
        b_save.clicked.connect(lambda: self._finish("save"))
        b_cancel.clicked.connect(self.reject)

        card = QFrame(objectName="setcard")
        card.setMaximumWidth(1120)
        cv = QVBoxLayout(card)
        cv.setContentsMargins(1, 1, 1, 1)
        cv.setSpacing(0)
        self.btn_close = QPushButton("✕", objectName="iconbtn")
        self.btn_close.setToolTip(tr("Zamknij (Esc)"))
        self.btn_close.clicked.connect(self.reject)
        cv.addWidget(tabs, 1)
        foot = QHBoxLayout()
        foot.setContentsMargins(16, 8, 16, 12)
        foot.addStretch(1)
        foot.addWidget(btns)
        cv.addLayout(foot)
        tabs.shown.connect(lambda whole: btns.setVisible(not whole))
        # the close button floats over the top right corner of the card
        self.btn_close.setParent(card)
        self.btn_close.resize(34, 32)
        self.card = card

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addStretch(1)
        lay.addWidget(card, 100)
        lay.addStretch(1)

    def stop(self):
        self.sections.stop()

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

    def _with_browse(self, edit):
        return PathField(edit, start="/usr/local/bin")

    def _finish(self, mode):
        self.mode = mode
        self.accept()

    def _detect_binaries(self):
        paths = discovery.find_binaries([self.binary.text().strip()])
        self.found.clear()
        self.found.setVisible(bool(paths))
        if not paths:
            self.detect_status.setText(tr("Nie znaleziono llama-server. Zbuduj go albo wskaż plik ręcznie."))
            return
        self.detect_status.setText(tr("Sprawdzam %d plików…") % len(paths))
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
            txt = tr("%s\n%s · BRAK GPU (tylko CPU)") % (info["path"], info["version"] or "?")
        else:
            txt = tr("%s\nnie uruchamia się") % info["path"]
        it = QListWidgetItem(txt)
        it.setData(Qt.ItemDataRole.UserRole, info["path"])
        self.found.addItem(it)
        if info["gpu"] and not self.found.currentItem():
            self.found.setCurrentItem(it)
            self.binary.setText(info["path"])

    def _probe_done(self):
        self.btn_detect.setEnabled(True)
        self.detect_status.setText(tr("Gotowe. Kliknij wpis, żeby go wybrać (zaznaczono pierwszy z GPU)."))

    def binary_path(self) -> str:
        return self.binary.text().strip()


class LogsDialog(QDialog):
    def __init__(self, server, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Logi llama-server"))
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
