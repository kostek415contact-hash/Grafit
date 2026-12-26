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


FIXED = {(1, 6): "three_kings", (2, 14): "valentines", (3, 8): "women", (3, 21): "spring", (4, 1): "april",
         (5, 1): "may", (5, 2): "may", (5, 3): "may", (5, 26): "mother", (6, 1): "child", (6, 23): "father",
         (8, 15): "assumption", (9, 30): "boys", (10, 31): "halloween", (11, 1): "all_saints",
         (11, 2): "all_saints", (11, 11): "independence", (11, 29): "andrew", (12, 6): "nicholas",
         (12, 31): "new_year", (1, 1): "new_year"}
# days counted from Easter Sunday
MOVABLE = {-52: "fat_thursday", 1: "dyngus", 49: "pentecost", 60: "corpus", **{d: "easter" for d in range(-3, 1)}}


def on(day: datetime.date) -> Holiday | None:
    """The holiday of the day, or None. A feast that moves with Easter comes before a fixed one."""
    key = MOVABLE.get((day - easter(day.year)).days) or FIXED.get((day.month, day.day))
    if not key and day.timetuple().tm_yday == 256:
        key = "programmer"
    if not key and (day.month == 12 or (day.month == 1 and day.day <= 5)):
        key = "christmas"
    return ALL.get(key)
