"""Holiday decorations: which day gets which, that clicks go through them, and that they can be switched off."""
import datetime

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtWidgets import QApplication

from grafit.core import holidays
from grafit.ui import festive, festive_art, theme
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
    assert key(2027, 7, 30) == "sysadmin" and key(2026, 7, 31) == "sysadmin" and key(2027, 3, 31) == "backup"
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
    QApplication.processEvents()                             # until then the program counts as inactive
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
    assert layer.size() == win.centralWidget().size() and win.childAt(550, 350) is not layer
    assert win.centralWidget().children().index(layer) == 0               # behind everything else


def test_it_can_be_switched_off(env):
    win, proj, H = env
    win.cfg.data["festive"] = "auto"
    win.composer.toggle_festive()
    assert win.cfg.data["festive"] == "off" and not win.ui.festive.enabled
    win.composer.toggle_festive()
    assert win.cfg.data["festive"] == "auto"
    panel = AppearancePanel(win.cfg, win.view.apply_theme)
    assert [panel.decorations.itemData(i) for i in range(panel.decorations.count())] == ["auto", "off"]
    panel.decorations.setCurrentIndex(panel.decorations.findData("off"))
    assert not win.ui.festive.enabled and not win.ui.festive.timer.isActive()
    panel.revert()


def test_snow_stays_sparse_and_each_flake_keeps_falling(env):
    win, proj, H = env
    layer = win.ui.festive
    win.show()
    QApplication.processEvents()                             # until then the program counts as inactive
    layer.set_choice("christmas")
    layer.tick()
    first = list(layer.items)
    for _ in range(5):
        layer.tick()
    assert len(layer.items) == layer.wanted() <= festive.FLAKES
    assert sum(a is b for a, b in zip(first, layer.items)) >= layer.wanted() - 3   # not drawn anew each time


def test_flakes_show_in_the_empty_parts_of_the_chat_area(env):
    win, proj, H = env
    layer = win.ui.festive
    QApplication.instance().setStyleSheet(theme.stylesheet())
    try:
        win.resize(1200, 760)
        win.show()
        QApplication.processEvents()
        layer.set_choice("christmas")
        layer.timer.stop()
        layer.items = [{"x": 700.0, "y": 100.0, "vx": 0, "vy": 0, "size": 40, "phase": 0, "shape": "flake",
                        "colour": "#ff0000", "life": None}]
        layer.update()
        QApplication.processEvents()
        seen = win.grab().toImage().pixelColor(layer.mapTo(win, QPoint(700, 100)))
        assert seen.red() > 150 and seen.green() < 80       # nothing above the layer paints over it here
    finally:
        QApplication.instance().setStyleSheet("")


def test_speed_does_not_depend_on_the_frame_rate(env):
    win, proj, H = env
    layer = win.ui.festive
    win.show()
    QApplication.processEvents()
    layer.set_choice("nicholas")
    assert layer.timer.interval() <= 34
    moved = []
    for passed, frames in ((.033, 20), (.066, 10)):
        layer.flyer = 0.0
        for _ in range(frames):
            layer.tick(passed)
        moved.append(layer.flyer)
    assert abs(moved[0] - moved[1]) < .01 and 75 < moved[0] < 85          # the same way in the same time


def test_thirty_or_sixty_frames_can_be_chosen(env):
    from grafit.ui import festive
    from grafit.ui.pages.appearance import AppearancePanel
    win, proj, H = env
    layer = win.ui.festive
    assert festive.saved_fps({}) == 30 and festive.saved_fps({"festive_fps": 60}) == 60
    assert festive.saved_fps({"festive_fps": 1000}) == 30
    panel = AppearancePanel(win.cfg, None)
    panel.preview = None
    panel.fps.setCurrentIndex(panel.fps.findData(60))
    assert win.cfg.data["festive_fps"] == 60
    layer.set_fps(60)
    assert layer.timer.interval() == 16
    panel.revert()
    assert win.cfg.data["festive_fps"] == 30


def test_decorations_rest_while_the_model_works(env, monkeypatch):
    win, proj, H = env
    layer = win.ui.festive
    win.show()
    QApplication.processEvents()
    layer.set_choice("christmas")
    state = [True]
    monkeypatch.setattr(type(win.switches), "busy", property(lambda _self: state[0]))
    win.view._tick()
    assert layer.timer.isActive()                        # by default they go on while the model works
    win.cfg.data["festive_rest"] = True                  # what 0.32.0 saved by itself counts for nothing
    win.view._tick()
    assert layer.timer.isActive()
    win.cfg.data["festive_pause"] = True
    win.view._tick()
    assert not layer.timer.isActive()
    state[0] = False
    win.view._tick()
    assert layer.timer.isActive()
    layer.set_choice("off")
    win.view._tick()
    assert not layer.timer.isActive()


def test_the_switch_is_in_the_menu_and_named_during_the_first_answers(env, monkeypatch):
    win, proj, H = env
    win.show()
    QApplication.processEvents()
    win.ui.festive.set_choice("christmas")
    win.composer.toggle_festive_pause()
    assert win.cfg.data["festive_pause"] is True
    win.composer.toggle_festive_pause()
    assert win.cfg.data["festive_pause"] is False
    state = [True]
    monkeypatch.setattr(type(win.switches), "busy", property(lambda _self: state[0]))
    for n in range(4):
        state[0] = True
        win.ui.lbl_stats.setText("x")
        win.view._festive_hint()
        assert ("Motyw" in win.ui.lbl_stats.text()) == (n < 3)
        state[0] = False
        win.view._tick()


def test_a_flake_redraws_only_a_small_piece_around_itself(env):
    win, proj, H = env
    flake = {"x": 100.5, "y": 100.5, "size": 6.5, "shape": "flake"}
    area = win.ui.festive._rect(flake)
    reach = flake["size"] * .45 + 1                      # its radius and the soft edge
    assert area.left() <= flake["x"] - reach and area.right() + 1 >= flake["x"] + reach
    assert area.width() <= 14


def test_the_amount_of_particles_is_a_setting(env):
    win, proj, H = env
    layer = win.ui.festive
    win.show()
    QApplication.processEvents()                             # until then the program counts as inactive
    for holiday, usual in (("christmas", festive.FLAKES), ("valentines", festive.COUNT["rise"]),
                           ("all_saints", festive.COUNT["still"])):
        layer.set_choice(holiday)
        for percent in (5, 80, 300, 25):
            layer.set_amount(percent)
            layer.tick()
            assert len(layer.items) == max(1, round(usual * festive.FULL * percent / 100)), (holiday, percent)
    layer.set_choice("christmas")
    layer.set_amount(80)
    assert layer.wanted() == festive.FLAKES * 3              # 80% is what 300% was in 0.29.0
    assert festive.amount_of("x") == 25 and festive.amount_of(9999) == 300
    assert festive.saved_amount({"festive_amount": 300}) == 80 and festive.saved_amount({}) == 25
    assert festive.saved_amount({"festive_amount": 300, "festive_level": 40}) == 40
    win.cfg.data["festive"] = "auto"
    layer.set_choice("auto")
    panel = AppearancePanel(win.cfg, win.view.apply_theme)
    panel.amount.setValue(50)
    assert win.cfg.data["festive_level"] == 50 and layer.amount == 50 and panel.amount_label.text() == "50%"
    panel.decorations.setCurrentIndex(panel.decorations.findData("off"))
    assert not panel.amount.isEnabled()
    panel.revert()
    assert layer.amount == 25 and win.cfg.data["festive_level"] == 25
