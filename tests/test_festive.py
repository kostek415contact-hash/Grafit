"""Holiday decorations: which day gets which, that clicks go through them, and that they can be switched off."""
import datetime

from PyQt6.QtCore import Qt

from grafit.core import holidays
from grafit.ui import festive, festive_art
from grafit.ui.pages.appearance import AppearancePanel

from .test_agent import app, env, wait  # noqa: F401

day = datetime.date


def key(y, m, d):
    found = holidays.on(day(y, m, d))
    return found.key if found else None


def test_easter_and_the_days_that_move_with_it():
    assert [holidays.easter(y) for y in (2024, 2025, 2026, 2027, 2038)] == \
        [day(2024, 3, 31), day(2025, 4, 20), day(2026, 4, 5), day(2027, 3, 28), day(2038, 4, 25)]
    assert key(2026, 4, 5) == "easter" and key(2026, 4, 6) == "dyngus" and key(2026, 6, 4) == "corpus"
    assert key(2026, 2, 12) == "fat_thursday" and key(2026, 5, 24) == "pentecost"


def test_every_holiday_has_its_day_and_ordinary_days_have_none():
    # two years: a day that moves with Easter may hide a fixed one in one of them
    year = [day(2026, 1, 1) + datetime.timedelta(n) for n in range(730)]
    seen = {holidays.on(d).key for d in year if holidays.on(d)}
    assert seen == set(holidays.ALL)
    assert key(2026, 7, 15) is None and key(2026, 1, 7) is None
    assert key(2026, 12, 26) == "christmas" and key(2026, 12, 31) == "new_year" and key(2027, 1, 6) == "three_kings"
    assert key(2026, 9, 13) == "programmer" and key(2028, 9, 12) == "programmer"
    assert key(2027, 6, 10) == "electrician" and key(2027, 1, 21) == "grandparents" and key(2027, 5, 2) == "flag_day"


def test_the_choice():
    assert festive.chosen("off", day(2026, 12, 24)) is None
    assert festive.chosen("auto", day(2026, 12, 24)).key == "christmas"
    assert festive.chosen("easter", day(2026, 7, 15)).key == "easter"
    assert festive.chosen("on", day(2026, 7, 15)).key == "christmas"          # the setting of 0.25.0


def test_every_holiday_moves_and_is_drawn(env):
    win, proj, H = env
    layer = win.ui.festive
    win.resize(1100, 700)
    win.show()
    for name, holiday in holidays.ALL.items():
        layer.set_choice(name)
        for _ in range(12):
            layer.tick()
        assert layer.items, name
        if holiday.flyer:
            layer.flyer = 100.0
            assert holiday.flyer in festive_art.FLYERS
        assert not layer.grab().isNull()
    assert layer.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    assert layer.size() == win.size() and win.childAt(550, 350) is not layer


def test_it_can_be_switched_off(env):
    win, proj, H = env
    win.cfg.data["festive"] = "auto"
    win.composer.toggle_festive()
    assert win.cfg.data["festive"] == "off" and not win.ui.festive.enabled
    win.composer.toggle_festive()
    assert win.cfg.data["festive"] == "auto"
    panel = AppearancePanel(win.cfg, win.view.apply_theme)
    panel.decorations.setCurrentIndex(panel.decorations.findData("halloween"))
    assert win.ui.festive.holiday.key == "halloween" and win.ui.festive.timer.isActive()
    panel.decorations.setCurrentIndex(panel.decorations.findData("off"))
    assert not win.ui.festive.enabled and not win.ui.festive.timer.isActive()
    panel.revert()
