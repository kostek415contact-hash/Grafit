"""Colours of the application. The style below is written in the graphite theme; every other theme is
derived from it, from three colours (background, text, accent) and a contrast value."""
import re

BASE = {"bg": "#1a1a1a", "fg": "#e4e4e4", "accent": "#6f8fb0"}
PRESETS = {
    "Grafit": BASE,
    "Grafit jasny": {"bg": "#f7f7f5", "fg": "#1e2022", "accent": "#3f6690"},
    "Święta": {"bg": "#0c1a12", "fg": "#f5efe2", "accent": "#e0313f"},
    "Las": {"bg": "#111610", "fg": "#e2e8de", "accent": "#7fa86b"},
    "Ocean": {"bg": "#0e141d", "fg": "#e1e8f0", "accent": "#4f97d8"},
    "Śliwka": {"bg": "#18121d", "fg": "#ede7f1", "accent": "#a583c6"},
    "Czarny": {"bg": "#000000", "fg": "#dedede", "accent": "#8f9bab"},
}
CUSTOM = "Własny"
DEFAULTS = {"name": "Grafit", "contrast": 50, "font": 14}
SEMANTIC = ("#8fb89a", "#a6cdb0", "#e3c58a", "#c9ab72", "#d4a5a5", "#a9737a")
TINTS = {"#26372d": ("#8fb89a", .18), "#3a2a2e": ("#d4a5a5", .18), "#2b2922": ("#e3c58a", .09),
         "#5a5030": ("#e3c58a", .35), "#252a30": (None, .09), "#2f3a46": (None, .25), "#3a4654": (None, .35),
         "#3d5873": (None, .55), "#4a6d94": (None, .8)}
ACCENT_TEXT = ("#9db6d0", "#8fb0d4", "#b8c7d8")

_current = dict(BASE, **DEFAULTS)


def palette(settings: dict) -> dict:
    """The full theme described by the stored settings."""
    out = dict(DEFAULTS, **(settings or {}))
    colors = PRESETS.get(out["name"])
    if colors is None:
        colors = {k: out[k] if re.fullmatch(r"#[0-9a-fA-F]{6}", str(out.get(k, ""))) else BASE[k] for k in BASE}
    out.update(colors)
    return out


def use(settings: dict) -> dict:
    _current.clear()
    _current.update(palette(settings))
    return _current


def _rgb(color: str) -> tuple:
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def mix(a: str, b: str, t: float) -> str:
    t = min(1.0, max(0.0, t))
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(_rgb(a), _rgb(b)))


def _lum(color: str) -> float:
    r, g, b = _rgb(color)
    return .299 * r + .587 * g + .114 * b


def c(color: str) -> str:
    """A colour of the graphite design as it looks in the current theme."""
    color = color.lower()
    bg, fg, accent = _current["bg"], _current["fg"], _current["accent"]
    contrast = _current["contrast"]
    if (bg, fg, accent, contrast) == (BASE["bg"], BASE["fg"], BASE["accent"], 50) or color == "#ffffff":
        return color
    dark = _lum(bg) < 128
    if color == BASE["accent"]:
        return accent
    if color == "#111418":                                   # text on the accent colour
        return "#111418" if _lum(accent) > 135 else "#ffffff"
    if color in ACCENT_TEXT:
        return mix(accent, fg, .4)
    if color in SEMANTIC:
        return color if dark else mix(color, "#000000", .38)
    if color in TINTS:
        source, amount = TINTS[color]
        return mix(bg, source or accent, amount * (.5 + contrast / 100))
    r, g, b = _rgb(color)
    if max(r, g, b) - min(r, g, b) > 30:
        return color
    t = (_lum(color) - 26) / 202                             # 0 = background, 1 = text
    if t < 0:
        return mix(bg, "#000000", -t * 3) if dark else mix(bg, fg, -t * .6)
    if t < .35:                                              # surfaces and borders follow the contrast
        t *= .4 + contrast * .012
    elif t < .9:
        t += (contrast - 50) / 250
    return mix(bg, fg, t)


def _recolor(text: str) -> str:
    return re.sub(r"#[0-9a-fA-F]{6}\b", lambda m: c(m.group(0)), text)


def stylesheet() -> str:
    size = int(_current.get("font", 14))
    return _recolor(QSS.replace("* { font-size: 14px; }", "* { font-size: %dpx; }" % size))


def repolish(widget) -> None:
    """Applies the stylesheet again, after a property it looks at was set."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def chat_css() -> str:
    return _recolor(CHAT_CSS)


QSS = """
* { font-size: 14px; }
QWidget { background: #1a1a1a; color: #e4e4e4; }
QLabel { background: transparent; }
#side, #side QWidget { background: #212121; }
#side QPushButton#primary { background: #6f8fb0; }
#card, #card QWidget { background: #272727; }
#card { border: 1px solid #333333; border-radius: 22px; }
QFrame#news { background: #262626; border: 1px solid #3a3a3a; border-radius: 16px; }
QFrame#news QLabel { background: transparent; }
QPlainTextEdit#term { font-family: monospace; background: #141414; }
QLabel#brand { font-size: 20px; font-weight: 600; padding: 4px 8px 12px 8px; }
QLabel#greeting { font-size: 28px; font-weight: 500; padding: 0 0 18px 0; }
QPushButton { background: transparent; border: 1px solid #353535; border-radius: 14px; padding: 6px 14px; }
QPushButton:hover { background: #2d2d2d; }
QPushButton:disabled { color: #666666; border-color: #2c2c2c; }
QPushButton#nav { border: none; border-radius: 10px; text-align: left; padding: 8px 10px; }
QPushButton#nav:hover { background: #2d2d2d; }
QPushButton#primary { background: #6f8fb0; color: #111418; border-color: #6f8fb0; font-weight: 600; }
QPushButton#primary:disabled { background: #3a4654; color: #8b95a1; border-color: #3a4654; }
QPushButton#send { background: #6f8fb0; color: #111418; border: none; border-radius: 17px;
  min-width: 34px; max-width: 34px; min-height: 34px; max-height: 34px; padding: 0; font-size: 18px; font-weight: 700; }
QPushButton#send:disabled { background: #3a4654; color: #8b95a1; }
QPlainTextEdit#prompt { border: none; font-size: 15px; }
QComboBox#chip { border: none; background: transparent; border-radius: 10px; padding: 4px 28px 4px 8px; color: #b8c7d8; }
QComboBox#chip::drop-down { border: none; width: 14px; }
QPushButton#chip { border: none; border-radius: 12px; padding: 5px 10px; color: #c4c4c4; }
QPushButton#chip:hover { background: #333333; }
QPushButton#chip:disabled { color: #5f5f5f; }
QPushButton#iconbtn { border: none; border-radius: 10px; padding: 6px; }
#overlaypage, #overlaydialog { background: transparent; }
QPushButton#danger, #modelcard QPushButton#danger { background: #8c3b3b; color: #ffffff; border: none; }
QLabel#title { font-size: 20px; font-weight: 600; }
#status, #status QWidget { background: #2a2a2a; }
#status { border-radius: 14px; }
QSlider::groove:horizontal { height: 3px; background: #333333; border-radius: 1px; }
QSlider::sub-page:horizontal { background: #6f8fb0; border-radius: 1px; }
QSlider::handle:horizontal { width: 14px; height: 14px; margin: -6px 0; border-radius: 7px; background: #e6e6e6; }
QSlider::handle:horizontal:disabled, QSlider::sub-page:horizontal:disabled { background: #555555; }
#modelcard, #modelcard QWidget { background: #242424; }
#modelcard { border: 1px solid #2c2c2c; border-radius: 18px; }
#modelcard:hover { border-color: #454545; }
#modelcard[active="true"] { border-color: #6f8fb0; }
#modelcard QLabel { background: transparent; }
#modelcard QLabel#avatar { border-radius: 9px; font-size: 16px; font-weight: 700; color: #ffffff; }
#modelcard QLabel#modelname { font-weight: 600; }
#modelcard QLabel#badge { background: #303030; border-radius: 9px; padding: 2px 8px; font-size: 11px; }
#modelcard QLabel#dot_tools { color: #6f8fb0; font-size: 9px; }
#modelcard QLabel#dot_vision { color: #8fb89a; font-size: 9px; }
#modelcard QPushButton#iconbtn { background: transparent; padding: 4px; }
QLabel#hubtitle { font-size: 16px; font-weight: 600; }
QPushButton#view { border: none; padding: 4px 10px; }
QPushButton#view:checked { background: #2f3a46; }
QPushButton#toggle { border: 1px solid #3d3d3d; border-radius: 14px; padding: 0 11px; color: #8f8f8f;
    background: transparent; min-height: 26px; max-height: 26px; }
QPushButton#toggle:checked { color: #111418; background: #6f8fb0; border-color: #6f8fb0; font-weight: 600; }
QFrame#barline { background: #3a3a3a; border: none; }
QFrame#statspop { background: #111111; border: 1px solid #3a3a3a; border-radius: 12px; }
QFrame#statspop QLabel { background: transparent; font-size: 13px; }
QFrame#statsline { background: #333333; border: none; }
QFrame#permcard { background: #262626; border: 1px solid #3a3a3a; border-radius: 14px; }
QFrame#permcard QLabel { background: transparent; }
QFrame#permcard QLabel#muted { font-size: 12px; }
QPushButton#choice { border: none; border-radius: 9px; padding: 0; text-align: left; }
QPushButton#choice:hover { background: #333333; }
QPushButton#toggle:!checked:hover { background: #333333; }
QLabel#user { background: #4a6d94; border-radius: 15px; font-weight: 700; color: #ffffff; }
QMenu { background: #262626; border: 1px solid #353535; border-radius: 10px; padding: 4px; }
QMenu::item { padding: 6px 18px 6px 24px; border-radius: 7px; }
QMenu::item:selected { background: #333333; }
QMenu#plusmenu::item { padding: 8px 30px 8px 12px; min-width: 190px; }
QMenu#plusmenu::icon { padding-left: 12px; }
QMenu#plusmenu::separator { height: 1px; background: #353535; margin: 5px 8px; }
#group { color: #8a8a8a; font-size: 11px; padding-top: 14px; }
#ask, #ask QWidget { background: #2b2922; }
#ask { border: 1px solid #5a5030; border-radius: 14px; }
#ask QPushButton#primary { background: #6f8fb0; }
#tasks, #tasks QWidget { background: #222222; }
#tasks { border: 1px solid #303030; border-radius: 14px; }
QListWidget#sections { background: #212121; border-radius: 12px; padding: 6px; }
QScrollArea { border: none; }
#hubcard, #hubcard QWidget { background: #232323; }
#hubcard { border: 1px solid #2b2b2b; border-radius: 16px; }
#hubcard:hover { border-color: #4a4a4a; }
#hubcard QLabel { background: transparent; }
#hubcard QPushButton#primary { background: #6f8fb0; }
#hubcard QPushButton#chip { background: #2d2d2d; }
#hubcard[active="true"] { border-color: #6f8fb0; }
#setcard, #setcard QWidget { background: #232323; }
#setcard { border: 1px solid #2b2b2b; border-radius: 16px; }
#setcard QLabel { background: transparent; }
#setcard QLabel#modelname { font-weight: 600; }
#setcard QLineEdit { background: #1a1a1a; }
#setcard QPlainTextEdit, #setcard QSpinBox, #setcard QDoubleSpinBox, #setcard QComboBox { background: #1a1a1a; }
QScrollBar:horizontal { background: transparent; height: 8px; }
QScrollBar::handle:horizontal { background: #3a3a3a; border-radius: 4px; min-width: 30px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }
#hubcard QLabel#modelname { font-weight: 600; }
#hubcard QLabel#tag { background: #303030; }
QLabel#tag { background: #262626; border-radius: 9px; padding: 3px 9px; font-size: 12px; }
QLabel#section { font-size: 16px; font-weight: 600; padding: 8px 0 2px 0; }
QLabel#bigname { font-size: 24px; font-weight: 600; }
#seg, #seg QWidget { background: #242424; }
#seg { border-radius: 16px; }
#seg QPushButton#seg { border: none; border-radius: 14px; padding: 6px 22px; background: transparent; }
#seg QPushButton#seg:checked { background: #2f3a46; font-weight: 600; }
QLineEdit#pill { border-radius: 17px; padding: 7px 14px; background: #242424; }
#picker, #picker QWidget { background: #242424; }
#picker { border: 1px solid #2e2e2e; border-radius: 20px; }
#picker QLabel { background: transparent; }
#picker QComboBox { background: #2b2b2b; border-radius: 12px; }
#picker QPushButton#primary { background: #6f8fb0; }
#picker QPushButton#iconbtn { background: transparent; }
QTextBrowser#about { background: #1a1a1a; border: none; }
QProgressBar { background: #333333; border: none; border-radius: 3px; }
QProgressBar::chunk { background: #6f8fb0; border-radius: 3px; }
#mpanel, #mpanel QWidget { background: #222222; }
#mpanel { border: 1px solid #3a3a3a; border-radius: 16px; }
#mpanel QLabel { background: transparent; }
#mpanel QLineEdit, #mpanel QPlainTextEdit, #mpanel QSpinBox, #mpanel QDoubleSpinBox, #mpanel QComboBox {
  background: #2b2b2b; }
#mpanel #card, #mpanel #card QWidget { background: #272727; }
#mpanel #mrow, #mpanel #mrow QWidget { background: #222222; }
#mpanel #mrow { border-radius: 9px; border: 1px solid transparent; }
#mpanel #mrow[active="true"] { border-color: #6f8fb0; }
#mpanel QLabel#avatar { color: #ffffff; }
#mpanel QLabel#quant { background: #303030; border-radius: 8px; padding: 2px 7px; font-size: 11px; }
#mpanel QPushButton#profile { border: none; border-radius: 9px; padding: 3px 8px; color: #b8c7d8;
  background: #2b2b2b; }
#mpanel QPushButton#profile:hover { background: #333333; }
#mpanel QPushButton#primary { background: #6f8fb0; }
#mpanel QPushButton#info, #mpanel QPushButton#iconbtn { background: transparent; }
#mpanel QPushButton#view:checked { background: #2f3a46; }
#mpanel QLabel#rowtitle { font-weight: 600; }
#mpanel #hline { background: #333333; }
QToolTip { background: #0e0e0e; color: #eeeeee; border: 1px solid #454545; padding: 8px 10px; }
QPushButton#info { border: none; background: transparent; color: #7f8a96; padding: 0 3px; border-radius: 9px; }
QPushButton#info:hover { color: #9db6d0; background: #2d2d2d; }
QWidget#setrow { border-bottom: 1px solid #2b2b2b; }
QComboBox { padding-right: 24px; }
QComboBox::drop-down { border: none; width: 0; }
QComboBox::down-arrow { image: none; width: 0; }
#setcard QPushButton#view:checked { background: #2f3a46; }
#setcard QPushButton#info { background: transparent; }
#setcard, #setcard QWidget { background: #202020; }
#setcard { border: 1px solid #333333; border-radius: 16px; }
#setcard QLabel { background: transparent; }
#setcard #setnav, #setcard #setnav QWidget { background: #252525; }
#setcard #setnav { border-top-left-radius: 16px; border-bottom-left-radius: 16px; }
#setcard #setnav QLineEdit { border-radius: 14px; padding: 6px 10px; background: #2f2f2f; border: none; }
#setcard QListWidget#setlist::item { padding: 6px 8px; }
#setcard QListWidget#setlist::item:selected { background: #2f3a46; }
#setcard QListWidget#setlist::item:disabled { color: #7d7d7d; }
#setcard QLabel#rowtitle { font-weight: 600; }
#setcard QLineEdit, #setcard QPlainTextEdit, #setcard QSpinBox, #setcard QDoubleSpinBox,
#setcard QComboBox { background: #2a2a2a; }
#setcard QPushButton#primary { background: #6f8fb0; }
#setcard QPushButton#iconbtn { background: transparent; }
#moncard, #moncard QWidget { background: #222222; }
#moncard { border: 1px solid #2e2e2e; border-radius: 16px; }
#moncard QLabel { background: transparent; }
#moncard QLabel#rowtitle { font-weight: 600; }
#moncard QLineEdit { background: #2a2a2a; }
#moncard QPushButton#primary { background: #6f8fb0; }
#moncard QPushButton#view:checked { background: #2f3a46; }
QLabel#bignum { font-size: 24px; font-weight: 600; }
QListWidget#mentions { background: #262626; border: 1px solid #353535; border-radius: 12px; padding: 4px; }
QTreeView { background: #222222; border: 1px solid #353535; border-radius: 8px; }
QLineEdit, QPlainTextEdit, QTextBrowser, QSpinBox, QDoubleSpinBox, QComboBox {
  background: #222222; border: 1px solid #353535; border-radius: 8px; padding: 4px 6px;
  selection-background-color: #3d5873; }
QTextBrowser#chat { background: #1a1a1a; border: none; }
QComboBox QAbstractItemView { background: #2a2a2a; selection-background-color: #353535; }
QListWidget { background: #212121; border: none; }
QListWidget::item { padding: 7px 8px; border-radius: 9px; }
QListWidget::item:selected { background: #2f2f2f; color: #e4e4e4; }
QLabel#pill { border: 1px solid #353535; border-radius: 11px; padding: 3px 10px; }
QLabel#pill[state="ready"] { color: #8fb89a; }
QLabel#pill[state="loading"], QLabel#pill[state="stopping"] { color: #e3c58a; }
QLabel#pill[state="error"] { color: #d4a5a5; }
QLabel#muted { color: #8f8f8f; font-size: 12px; }
QTabWidget::pane { border: 1px solid #353535; }
QTabBar::tab { padding: 6px 14px; background: #212121; border: 1px solid #353535; }
QTabBar::tab:selected { background: #303030; }
QCheckBox { background: transparent; }
QCheckBox::indicator, QListWidget::indicator { width: 14px; height: 14px; border: 1px solid #6b6b6b;
  border-radius: 4px; background: transparent; }
QCheckBox::indicator:checked, QListWidget::indicator:checked { background: #6f8fb0; border-color: #6f8fb0; }
#side QPushButton#primary:disabled { background: #2f3a46; color: #77828e; border-color: #2f3a46; }
#status QLabel#muted { background: transparent; }
QScrollBar:vertical { background: transparent; width: 13px; }
QScrollBar::handle:vertical { background: #4a4a4a; border-radius: 5px; min-height: 48px; margin: 0 2px; }
QScrollBar::handle:vertical:hover, QScrollBar::handle:vertical:pressed { background: #6a6a6a; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QWidget[clear="true"], QTextBrowser#chat[clear="true"] { background: transparent; }
"""

CHAT_CSS = """
body { color: #e4e4e4; }
.who { color: #8f8f8f; font-size: 12px; margin-top: 14px; }
.a { margin: 6px 40px 8px 0; }
.row { margin: 4px 0; color: #b4b4b4; }
.dim { color: #6e6e6e; }
.think { color: #9a9a9a; font-style: italic; margin: 2px 0 8px 18px; }
.note { color: #e3c58a; font-size: 12px; }
.now { color: #9db6d0; margin: 10px 0 4px 0; }
a { color: #9db6d0; }
a.title { color: #e4e4e4; text-decoration: none; font-weight: 600; }
a.head { color: #9a9a9a; text-decoration: none; }
a.step { color: #d0d0d0; text-decoration: none; }
a.path { color: #9db6d0; }                      /* a file name in the text: visibly a link */
pre.code { background-color: #111111; color: #d8d8d8; padding: 8px; font-family: monospace; margin-top: 2px; }
code { background-color: #111111; color: #9db6d0; font-family: monospace; }
"""
