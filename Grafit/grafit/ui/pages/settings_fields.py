"""The model settings themselves: names, ranges, explanations and the memory slider."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QSlider, QWidget

from ...llm import discovery, gguf
from ...core.i18n import tr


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
THINK_FIELD = ("think_limit", tr("Limit myślenia (tokeny)"), "int", (0, 100000, 1000, tr("bez limitu")))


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
    "think_limit": tr("Gdy model myśli dłużej nad jednym krokiem, Grafit przerywa i pyta jeszcze raz bez myślenia. "
                      "Chroni przed kręceniem się w kółko."),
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
