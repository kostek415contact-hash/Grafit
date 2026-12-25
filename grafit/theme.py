QSS = """
* { font-size: 14px; }
QWidget { background: #1a1a1a; color: #e4e4e4; }
QLabel { background: transparent; }
#side, #side QWidget { background: #212121; }
#side QPushButton#primary { background: #6f8fb0; }
#card, #card QWidget { background: #272727; }
#card { border: 1px solid #333333; border-radius: 22px; }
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
QComboBox#chip { border: none; background: transparent; border-radius: 10px; padding: 4px 8px; color: #b8c7d8; }
QComboBox#chip::drop-down { border: none; width: 14px; }
QPushButton#chip { border: none; border-radius: 12px; padding: 5px 10px; color: #c4c4c4; }
QPushButton#chip:hover { background: #333333; }
QPushButton#chip:disabled { color: #5f5f5f; }
QPushButton#iconbtn { border: none; border-radius: 10px; padding: 6px; }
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
QPushButton#toggle { border: none; border-radius: 12px; padding: 5px 9px; color: #8f8f8f; }
QPushButton#toggle:checked { color: #8fb0d4; }
QPushButton#toggle:hover { background: #333333; }
QLabel#user { background: #4a6d94; border-radius: 15px; font-weight: 700; color: #ffffff; }
QMenu { background: #262626; border: 1px solid #353535; border-radius: 10px; padding: 4px; }
QMenu::item { padding: 6px 18px 6px 24px; border-radius: 7px; }
QMenu::item:selected { background: #333333; }
#group { color: #8a8a8a; font-size: 11px; padding-top: 14px; }
#ask, #ask QWidget { background: #2b2922; }
#ask { border: 1px solid #5a5030; border-radius: 14px; }
#ask QPushButton#primary { background: #6f8fb0; }
#tasks, #tasks QWidget { background: #222222; }
#tasks { border: 1px solid #303030; border-radius: 14px; }
QListWidget#sections { background: #212121; border-radius: 12px; padding: 6px; }
QScrollArea { border: none; }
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
QListWidget::item:selected { background: #2f2f2f; color: #ffffff; }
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
QScrollBar:vertical { background: transparent; width: 10px; }
QScrollBar::handle:vertical { background: #3a3a3a; border-radius: 5px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""

CHAT_CSS = """
body { color: #e4e4e4; }
.who { color: #8f8f8f; font-size: 12px; }
.u { margin: 8px 0 8px 80px; padding: 10px 14px; background-color: #2a2a2a; }
.a { margin: 4px 40px 6px 0; }
.think { color: #8f8f8f; font-style: italic; margin-bottom: 6px; }
.tool { color: #8f8f8f; font-size: 12px; margin: 2px 0; }
.note { color: #e3c58a; font-size: 12px; }
a { color: #9db6d0; }
pre.code { background-color: #111111; color: #e4e4e4; padding: 8px; font-family: monospace; }
code { background-color: #111111; color: #9db6d0; font-family: monospace; }
"""
