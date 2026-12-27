import pytest

from grafit.modes import workkind as w


@pytest.mark.parametrize("text,kind", [
    ("Napisz kod dla ESP32, który miga diodą LED", w.CODE),
    ("Napraw błąd w NetworkPlayer.cs", w.CODE),
    ("Popraw skrypt menu głównego gry", w.CODE),
    ("Zrób makietę menu głównego gry", w.UI),
    ("Zaprojektuj ekran ustawień", w.UI),
    ("Zrób prop: drewniana skrzynia", w.PROP),
    ("Wymodeluj beczkę", w.PROP),
    ("model 3D szafy rack w Blenderze", w.PROP),
    ("Dzielnik napięcia z dwóch rezystorów 10k z 5 V na 2,5 V", w.PCB),
    ("Biegnące światło: układ NE555 taktuje CD4017, 10 diod LED", w.PCB),
    ("Zaprojektuj płytkę z ATmega328 i napisz, które piny gdzie", w.PCB),
])
def test_detect(text, kind):
    assert w.detect(text) == kind


def test_follow_up_keeps_the_kind():
    assert w.detect("daj większe przyciski", w.UI) == w.UI
    assert w.detect("dodaj jeszcze jedną diodę", w.PCB) == w.PCB
    assert w.detect("a teraz napraw kod", w.PCB) == w.CODE


def test_a_flat_plate_on_a_model_is_not_a_circuit_board():
    for text in ("Wymodeluj szafę low-poly i wyeksportuj do FBX, z przodu płaska płytka wyświetlacza i dioda LED",
                 "model 3D tabliczki: płytka z dwiema śrubami"):
        assert w.detect(text) == w.PROP, text
    for text in ("zaprojektuj płytkę z NE555", "model 3D płytki PCB", "płytka drukowana w 3D, podaj model"):
        assert w.detect(text) == w.PCB, text
