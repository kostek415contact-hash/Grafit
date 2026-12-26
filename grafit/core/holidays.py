"""Which day is celebrated, and with what: dates only, no drawing (ui/festive.py draws it)."""
import datetime
from dataclasses import dataclass

from .i18n import tr

FLAG = ("#f4f4f4", "#dc143c")


@dataclass(frozen=True)
class Holiday:
    key: str
    name: str
    greeting: str
    shapes: tuple               # what moves over the window
    colours: tuple
    motion: str = "fall"        # fall | rise | burst | still
    garland: str = "flags"      # flags | lights | none
    flyer: str = ""             # sleigh | bunny | ghost


def _h(key, name, greeting, shapes, colours, **more):
    return Holiday(key, name, greeting, tuple(shapes.split()), tuple(colours.split()), **more)


ALL = {h.key: h for h in (
    _h("new_year", tr("Sylwester i Nowy Rok"), tr("Szczęśliwego Nowego Roku!"), "spark",
       "#f2b632 #e0313f #3fb56b #3f8fe0 #d96fd0 #f4f4f4", motion="burst", garland="lights"),
    _h("grandparents", tr("Dzień Babci i Dzień Dziadka"), tr("Zadzwoń dziś do Babci i Dziadka."), "heart flower",
       "#ff6f91 #f2b632 #d96fd0", motion="rise"),
    _h("pizza", tr("Dzień Pizzy"), tr("Międzynarodowy Dzień Pizzy. Smacznego!"), "pizza", "#f2c14e #e9a93f"),
    _h("cat", tr("Dzień Kota"), tr("Dzień Kota. Miau!"), "paw", "#c9b29a #9aa4b0 #e8892b", motion="rise"),
    _h("ostatki", tr("Ostatki"), tr("Ostatki: ostatni dzień karnawału."), "confetti balloon",
       "#e0313f #f2b632 #3fb56b #3f8fe0 #d96fd0"),
    _h("ash", tr("Środa Popielcowa"), tr("Środa Popielcowa."), "flake", "#8d8d8d", garland="none"),
    _h("mother_in_law", tr("Dzień Teściowej"), tr("Dzień Teściowej. Powodzenia!"), "flower", "#ff6f91 #c9a0f0"),
    _h("men", tr("Dzień Mężczyzn"), tr("Wszystkiego najlepszego z okazji Dnia Mężczyzn!"), "star", "#3f8fe0 #9aa4b0 #f2b632"),
    _h("pi", tr("Dzień liczby π"), tr("Dzień π: 3,14159…"), "pi", "#7fc4f0 #8fd17a #c9a0f0"),
    _h("chocolate", tr("Dzień Czekolady"), tr("Dzień Czekolady. Należy Ci się kostka."), "block", "#8a5a3b #a9713f #6b4226"),
    _h("palm", tr("Niedziela Palmowa"), tr("Niedziela Palmowa."), "leaf petal", "#5fae5a #8fd17a #f6e27a"),
    _h("earth", tr("Dzień Ziemi"), tr("Dzień Ziemi: wyłącz, czego nie używasz."), "leaf drop", "#5fae5a #8fd17a #4f97d8"),
    _h("flag_day", tr("Dzień Flagi"), tr("Dzień Flagi Rzeczypospolitej."), "confetti", " ".join(FLAG)),
    _h("firefighters", tr("Dzień Strażaka"), tr("Dzień Strażaka: szacunek dla strażaków."), "drop spark",
       "#e0313f #f2b632 #4f97d8"),
    _h("electrician", tr("Dzień Elektryka"), tr("Międzynarodowy Dzień Elektryka. Bez napięcia przy robocie!"), "bolt",
       "#f6d32d #ffe66d #7fc4f0"),
    _h("power", tr("Dzień Energetyka"), tr("Dzień Energetyka. Spokojnej sieci!"), "bolt", "#f6d32d #3fb56b"),
    _h("coffee", tr("Dzień Kawy"), tr("Dzień Kawy. Zrób sobie przerwę."), "cup", "#d9b38c #f4f4f4 #a9713f", motion="rise"),
    _h("teacher", tr("Dzień Nauczyciela"), tr("Dzień Nauczyciela."), "apple star", "#e0313f #f2b632 #8fd17a"),
    _h("dogs", tr("Dzień Kundelka"), tr("Dzień Kundelka. Hau!"), "paw", "#c98a45 #e9dcc3 #8a6b52", motion="rise"),
    _h("rail", tr("Dzień Kolejarza"), tr("Dzień Kolejarza. Szerokiej drogi!"), "spark block", "#9aa4b0 #e0313f #f2b632"),
    _h("miners", tr("Barbórka"), tr("Barbórka. Szczęść Boże górnikom!"), "star spark", "#f2b632 #f4f4f4 #9aa4b0"),
    _h("hugs", tr("Dzień Przytulania"), tr("Dzień Przytulania. Przytul kogoś bliskiego."), "heart",
       "#ff6f91 #d96fd0 #f2b632", motion="rise"),
    _h("water", tr("Dzień Wody"), tr("Dzień Wody. Zakręć kran."), "drop",
       "#4f97d8 #7fc4f0"),
    _h("backup", tr("Dzień Backupu"), tr("Dzień Backupu. Masz kopię swoich plików?"), "block spark",
       "#7fc4f0 #9aa4b0 #3fb56b"),
    _h("ham", tr("Dzień Krótkofalowca"), tr("Dzień Krótkofalowca. 73!"), "bolt spark",
       "#7fc4f0 #f2b632", motion="rise"),
    _h("book", tr("Dzień Książki"), tr("Dzień Książki. Poczytaj coś dziś."), "book leaf",
       "#c98a45 #3f8fe0 #e0313f"),
    _h("europe", tr("Dzień Europy"), tr("Dzień Europy."), "star",
       "#f6d32d #ffe66d"),
    _h("bees", tr("Dzień Pszczół"), tr("Dzień Pszczół. Posadź coś kwitnącego."), "bee flower",
       "#f6d32d #ff9ec1 #f4f4f4"),
    _h("towel", tr("Dzień Ręcznika"), tr("Dzień Ręcznika. Nie panikuj!"), "question star",
       "#7fc4f0 #c9a0f0 #f2b632"),
    _h("friend", tr("Dzień Przyjaciela"), tr("Dzień Przyjaciela. Odezwij się do kogoś."), "heart star",
       "#f2b632 #ff6f91 #3f8fe0"),
    _h("summer", tr("Pierwszy dzień lata"), tr("Witaj, lato!"), "sun",
       "#f6d32d #f2b632"),
    _h("dog_day", tr("Dzień Psa"), tr("Dzień Psa. Czas na spacer!"), "paw",
       "#c98a45 #f4f4f4 #8a6b52", motion="rise"),
    _h("emoji", tr("Dzień Emoji"), tr("Światowy Dzień Emoji :)"), "smile",
       "#f6d32d #ffe66d"),
    _h("uprising", tr("Rocznica Powstania Warszawskiego"), tr("Pamiętamy o Powstaniu Warszawskim."), "candle",
       "#dc143c #f4f4f4", motion="still", garland="none"),
    _h("autumn", tr("Pierwszy dzień jesieni"), tr("Witaj, jesieni!"), "leaf",
       "#e8892b #c0392b #d9b32c #a9713f"),
    _h("animals", tr("Dzień Zwierząt"), tr("Światowy Dzień Zwierząt."), "paw leaf",
       "#c9b29a #8fd17a #c98a45"),
    _h("post", tr("Dzień Łącznościowca"), tr("Dzień Łącznościowca i Pocztowca."), "envelope",
       "#f4f4f4 #f2e2b0"),
    _h("sysadmin", tr("Dzień Administratora"), tr("Dzień Administratora. Działa? Nie ruszaj!"), "bit",
       "#7fc4f0 #f2b632"),
    _h("three_kings", tr("Trzech Króli"), tr("Dziś Trzech Króli."), "star crown", "#f2c744 #e9d27a", garland="none"),
    _h("fat_thursday", tr("Tłusty czwartek"), tr("Tłusty czwartek: ile pączków?"), "donut", "#c98a45 #d99a55"),
    _h("valentines", tr("Walentynki"), tr("Miłych Walentynek!"), "heart", "#e0313f #ff6f91 #d96fd0", motion="rise"),
    _h("women", tr("Dzień Kobiet"), tr("Wszystkiego najlepszego z okazji Dnia Kobiet!"), "flower",
       "#ff6f91 #e0313f #f2b632 #d96fd0"),
    _h("spring", tr("Pierwszy dzień wiosny"), tr("Witaj, wiosno!"), "flower petal", "#ffb7d0 #f4f4f4 #8fd17a"),
    _h("april", tr("Prima aprilis"), tr("Prima aprilis. Dziś nic nie jest pewne."), "question star",
       "#f2b632 #3f8fe0 #d96fd0"),
    _h("easter", tr("Wielkanoc"), tr("Wesołego Alleluja!"), "egg petal", "#f2b632 #8fd17a #ff9ec1 #7fc4f0 #c9a0f0",
       flyer="bunny"),
    _h("dyngus", tr("Śmigus-dyngus"), tr("Mokrego dyngusa!"), "drop", "#4f97d8 #7fc4f0"),
    _h("may", tr("Majówka"), tr("Udanej majówki!"), "confetti", " ".join(FLAG)),
    _h("mother", tr("Dzień Matki"), tr("Pamiętaj o Mamie: dziś Dzień Matki."), "flower heart", "#ff6f91 #f2b632 #e0313f"),
    _h("child", tr("Dzień Dziecka"), tr("Wszystkiego najlepszego z okazji Dnia Dziecka!"), "balloon",
       "#e0313f #f2b632 #3fb56b #3f8fe0 #d96fd0", motion="rise"),
    _h("pentecost", tr("Zielone Świątki"), tr("Spokojnych Zielonych Świątek."), "leaf", "#5fae5a #8fd17a", garland="none"),
    _h("corpus", tr("Boże Ciało"), tr("Spokojnego Bożego Ciała."), "petal", "#f4f4f4 #ffb7d0 #f6e27a", garland="none"),
    _h("father", tr("Dzień Ojca"), tr("Pamiętaj o Tacie: dziś Dzień Ojca."), "star", "#3f8fe0 #7fc4f0 #f2b632"),
    _h("assumption", tr("15 sierpnia"), tr("Święto Wojska Polskiego."), "confetti", " ".join(FLAG)),
    _h("programmer", tr("Dzień Programisty"), tr("256. dzień roku: wszystkiego najlepszego, programisto!"), "bit",
       "#3fb56b #8fd17a #7fc4f0"),
    _h("boys", tr("Dzień Chłopaka"), tr("Wszystkiego najlepszego z okazji Dnia Chłopaka!"), "star balloon",
       "#3f8fe0 #3fb56b #f2b632", motion="rise"),
    _h("halloween", tr("Halloween"), tr("Cukierek albo psikus?"), "bat pumpkin", "#e8892b #8a63b8", flyer="ghost",
       garland="lights"),
    _h("all_saints", tr("Wszystkich Świętych i Zaduszki"), tr("Pamiętamy."), "candle", "#f2b632 #e8892b",
       motion="still", garland="none"),
    _h("independence", tr("11 listopada"), tr("Narodowe Święto Niepodległości."), "confetti", " ".join(FLAG)),
    _h("andrew", tr("Andrzejki"), tr("Andrzejki: czas na wróżby."), "moon star", "#f6e27a #c9a0f0"),
    _h("nicholas", tr("Mikołajki"), tr("Wesołych Mikołajek!"), "gift flake", "#e0313f #3fb56b #3f8fe0 #f4f4f4",
       garland="lights", flyer="sleigh"),
    _h("christmas", tr("Boże Narodzenie"), tr("Wesołych Świąt!"), "flake", "#ffffff", garland="lights",
       flyer="sleigh"),
)}


def easter(year: int) -> datetime.date:
    """Easter Sunday of the Gregorian calendar (the anonymous algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l) // 433
    month = (h + l - 7 * m + 90) // 25
    return datetime.date(year, month, (h + l - 7 * m + 33 * month + 19) % 32)


FIXED = {(1, 31): "hugs", (3, 22): "water", (3, 31): "backup", (4, 18): "ham", (4, 23): "book", (5, 9): "europe",
         (5, 20): "bees", (5, 25): "towel", (6, 9): "friend", (6, 21): "summer", (7, 1): "dog_day", (7, 17): "emoji",
         (8, 1): "uprising", (9, 23): "autumn", (10, 4): "animals", (10, 18): "post",
         (1, 6): "three_kings", (2, 14): "valentines", (3, 8): "women", (1, 21): "grandparents", (1, 22): "grandparents", (2, 9): "pizza", (2, 17): "cat",
         (3, 5): "mother_in_law", (3, 10): "men", (3, 14): "pi", (4, 12): "chocolate", (4, 22): "earth", (5, 4): "firefighters",
         (6, 10): "electrician", (8, 14): "power", (10, 1): "coffee", (10, 14): "teacher", (10, 25): "dogs",
         (11, 25): "rail", (12, 4): "miners", (3, 21): "spring", (4, 1): "april",
         (5, 1): "may", (5, 2): "flag_day", (5, 3): "may", (5, 26): "mother", (6, 1): "child", (6, 23): "father",
         (8, 15): "assumption", (9, 30): "boys", (10, 31): "halloween", (11, 1): "all_saints",
         (11, 2): "all_saints", (11, 11): "independence", (11, 29): "andrew", (12, 6): "nicholas",
         (12, 31): "new_year", (1, 1): "new_year"}
# days counted from Easter Sunday
MOVABLE = {-52: "fat_thursday", -47: "ostatki", -46: "ash", -7: "palm", 1: "dyngus", 49: "pentecost", 60: "corpus", **{d: "easter" for d in range(-3, 1)}}


def on(day: datetime.date) -> Holiday | None:
    """The holiday of the day, or None. A feast that moves with Easter comes before a fixed one."""
    key = MOVABLE.get((day - easter(day.year)).days) or FIXED.get((day.month, day.day))
    if not key and day.month == 7 and day.weekday() == 4 and day.day >= 25:      # the last Friday of July
        key = "sysadmin"
    if not key and day.timetuple().tm_yday == 256:
        key = "programmer"
    if not key and (day.month == 12 or (day.month == 1 and day.day <= 5)):
        key = "christmas"
    return ALL.get(key)
