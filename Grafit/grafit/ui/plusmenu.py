"""The menu under the "+" next to the message box: what you can add to a message or switch on for it."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QMenu

from . import theme
from .icons import icon
from ..core.i18n import tr
from ..extensions import plugins
from ..system import screenshot

MAX_ITEMS = 25          # of commands or skills; the rest is on the plugins page


def _menu(parent) -> QMenu:
    menu = QMenu(parent, objectName="plusmenu")
    menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.FramelessWindowHint
                        | Qt.WindowType.NoDropShadowWindowHint)
    menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    menu.setToolTipsVisible(True)
    return menu


def _add(menu: QMenu, name: str, text: str, slot, keys: str = ""):
    action = menu.addAction(icon(name), text + ("\t" + keys if keys else ""))
    action.triggered.connect(lambda _=False: slot())
    return action


def _submenu(menu: QMenu, name: str, text: str) -> QMenu:
    sub = _menu(menu)
    sub.setTitle(text)
    sub.setIcon(icon(name))
    menu.addMenu(sub)
    return sub


def _short(text: str) -> str:
    return text if len(text) <= 120 else text[:119] + "…"


def build(app) -> QMenu:
    """Made anew on every click, so plugins, themes and switches are as they are now."""
    menu = _menu(app)
    _add(menu, "upload", tr("Dodaj plik z komputera"), app.composer.open_files, "Ctrl+U")
    shot = _submenu(menu, "image", tr("Zrzut ekranu"))
    shot.addAction(tr("Zaznacz obszar"), lambda: app.composer.screenshot(screenshot.REGION))
    shot.addAction(tr("Cały ekran"), lambda: app.composer.screenshot(screenshot.SCREEN))
    _add(menu, "at", tr("Dodaj plik z projektu"), app.composer.add_file, "@")
    _add(menu, "eye", tr("Pliki stworzone w projekcie"), app.pages.open_preview)
    menu.addSeparator()

    themes = _submenu(menu, "palette", tr("Motyw"))
    now = theme.palette(app.cfg.data.get("theme"))["name"]
    for name in theme.PRESETS:
        action = themes.addAction(tr(name), lambda n=name: app.composer.pick_theme(n))
        action.setCheckable(True)
        action.setChecked(name == now)
    themes.addSeparator()
    snow = themes.addAction(tr("Dekoracje świąteczne"), lambda: app.composer.toggle_festive())
    snow.setCheckable(True)
    snow.setChecked(app.cfg.data.get("festive") != "off")
    rest = themes.addAction(tr("Stój, gdy model pracuje"), lambda: app.composer.toggle_festive_pause())
    rest.setCheckable(True)
    rest.setChecked(bool(app.cfg.data.get("festive_pause", False)))
    rest.setEnabled(app.cfg.data.get("festive") != "off")
    themes.addAction(tr("Więcej w ustawieniach…"), lambda: app.pages.open_settings(tr("Wygląd")))

    extra = _submenu(menu, "plugin", tr("Pluginy"))
    key = app.switches._proj_key() or None
    for heading, found, prefix in ((tr("Komendy"), plugins.commands(key), "/"),
                                   (tr("Umiejętności"), plugins.skills(key), "")):
        if not found:
            continue
        extra.addSection(heading)
        for name in sorted(found)[:MAX_ITEMS]:
            text = "/%s " % name if prefix else tr("Użyj umiejętności %s: ") % name
            action = extra.addAction((prefix + name).replace("&", "&&"), lambda t=text: app.composer.put(t))
            action.setToolTip(_short(found[name].get("description", "")))
    extra.addSeparator()
    extra.addAction(tr("Zarządzaj pluginami…"), app.pages.open_plugins)
    menu.addSeparator()

    _add(menu, "chart", tr("Porównaj dwa modele…"), app.pages.open_compare)
    search = _add(menu, "search", tr("Szukaj w internecie"), app.composer.toggle_search)
    search.setCheckable(True)
    search.setChecked(app.cfg.data["web"].get("mode", "off") != "off")
    return menu
