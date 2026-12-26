"""Christmas decorations: when they show, that clicks go through them, and that they can be switched off."""
import datetime

from PyQt6.QtCore import Qt

from grafit.ui import festive
from grafit.ui.pages.appearance import AppearancePanel

from .test_agent import app, env, wait  # noqa: F401


def test_automatic_means_december_and_the_first_days_of_january():
    day = datetime.date
    assert festive.wanted("auto", day(2026, 12, 1)) and festive.wanted("auto", day(2027, 1, 6))
    assert not festive.wanted("auto", day(2027, 1, 7)) and not festive.wanted("auto", day(2026, 11, 30))
    assert festive.wanted("on", day(2026, 7, 1)) and not festive.wanted("off", day(2026, 12, 24))


def test_the_layer_lets_clicks_through_and_moves(env):
    win, proj, H = env
    layer = win.ui.festive
    layer.set_choice("on")
    win.resize(1100, 700)
    win.show()
    assert wait(lambda: len(layer.flakes) == festive.FLAKES)
    assert layer.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    assert layer.size() == win.size() and win.childAt(550, 350) is not layer
    height = [f[1] for f in layer.flakes]
    layer.tick()
    assert [f[1] for f in layer.flakes] != height
    layer.sleigh = 100.0
    layer.grab()                                    # everything is drawn without an error


def test_it_can_be_switched_off(env):
    win, proj, H = env
    win.composer.toggle_festive()
    first = win.ui.festive.enabled
    win.composer.toggle_festive()
    assert win.ui.festive.enabled is not first and win.cfg.data["festive"] in ("on", "off")
    panel = AppearancePanel(win.cfg, win.view.apply_theme)
    panel.decorations.setCurrentIndex(panel.decorations.findData("off"))
    assert not win.ui.festive.enabled and not win.ui.festive.timer.isActive()
    panel.decorations.setCurrentIndex(panel.decorations.findData("on"))
    assert win.ui.festive.enabled
    panel.revert()
