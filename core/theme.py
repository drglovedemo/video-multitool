"""The look of the app, "Monochrome": the one file with its colours, sizes, corners, fonts, style sheet and app icon.

Black, white and grey, in light and in dark, and every control a soft, filled key with round corners and a thin rim (``edge``: it
is what makes a key's edge visible, 3:1 on the window in both modes). Pictures are the only colour, with one exception: **amber**
(``warning``) marks what needs attention, always with a sign or a word. What is being worked on or played right now (``live``) has
a frame, a percentage or a playhead in the colour of the words. Figures are set in Spline Sans Mono, words in Spline Sans. The
rules: DESIGN.md. Icons: core/icons.py; fonts: core/fonts.py; frame strips: core/strip.py; the bar at the top: app/bars.py.
"""
from __future__ import annotations

from functools import cache
from pathlib import Path

from PySide6.QtCore import QObject, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QGuiApplication, QIcon, QImage, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from . import fonts, hidden, system


# ---------- colours ----------

def mix(a: str, b: str, amount: float) -> str:
    """Colour a moved ``amount`` (0-1) of the way towards colour b."""
    ca, cb = QColor(a), QColor(b)
    return QColor(round(ca.red() + (cb.red() - ca.red()) * amount),
                  round(ca.green() + (cb.green() - ca.green()) * amount),
                  round(ca.blue() + (cb.blue() - ca.blue()) * amount)).name()


# Every colour of the app. Widgets ask for these names, never for a literal.
DARK = {
    'ground': '#000000',        # the window
    'raised': '#111111',        # the bar at the top, the bar at the bottom, an area to drop files on, menus
    'field': '#0a0a0a',         # lists
    'line': '#2c2c2c',          # thin lines between rows, the rim of what is switched off
    'edge': '#666666',          # the rim of keys, boxes and trays: 3:1 on the ground
    'text': '#f5f5f5',
    'muted': '#a3a3a3',         # secondary words, words of what is switched off
    'inverse': '#f5f5f5',       # the chosen part, the page's one action
    'on_inverse': '#000000',    # words on it
    'hover': '#1c1c1c',         # the face of a key and a text box; a quiet button under the mouse
    'pressed': '#333333',
    'selection': '#2a2a2a',     # chosen rows
    'live': '#f5f5f5',          # working or playing right now, nothing else
    'warning': '#f2b84a',       # needs attention, always with a sign or a word
    'veil': '#000000',          # laid half see-through over frames that are not done
    'stage': '#000000',         # behind a playing picture
}
LIGHT = {
    'ground': '#ffffff', 'raised': '#f3f3f3', 'field': '#ffffff', 'line': '#dcdcdc', 'edge': '#878787',
    'text': '#000000', 'muted': '#555555', 'inverse': '#000000', 'on_inverse': '#ffffff',
    'hover': '#ececec', 'pressed': '#d6d6d6', 'selection': '#e2e2e2',
    'live': '#000000', 'warning': '#754a00', 'veil': '#ffffff', 'stage': '#7c7c7c',
}
SHEET = {'ground': '#121212', 'text': '#f2f2f2', 'muted': '#a2a2a2'}       # a saved picture sheet: a file, so nothing on the screen changes it
SUBTITLE, SUBTITLE_RIM = '#f2f2f2', '#000000'      # the letters over a playing video and their outline, in light and dark alike
VEIL = 0.5                      # how strongly the veil covers a frame that is not done

PALETTES = {'light': LIGHT, 'dark': DARK}
MODES = ('system', 'light', 'dark')

# The ONE palette the app reads: a dict that ``apply`` refills in place, so every module that holds PALETTE sees the new
# colours at once. Never copy a value at import time: read PALETTE[...] when you draw or build a sheet.
PALETTE = dict(LIGHT)
_forced = [False]       # whether the platform was told an explicit scheme (and must be released for 'system')
_state = {'mode': 'light',      # the palette now in use ('light' or 'dark')
          'font': False}        # whether apply has made the body font the application's font (hold_font)


# ---------- sizes (px; the same on Windows and macOS) ----------

SIDE = 20               # a page's margin left and right
GAP = 6                 # between two frames, and between things that belong together
BAR = 48                # the bar at the top: pages and window buttons (its other measures: app/bars.py)
FOOTER = 34             # the bar at the bottom
SMALL_KEY = 28          # ordinary buttons and text boxes
KEY = 38                # the buttons and boxes of a page's command line
MAIN_KEY = 40           # the page's one action
ICON = 18               # icons on buttons; 11 for the small arrow of a menu
ARROW = 11
ARROW_GAP = 4           # between a menu key's words and its small arrow
MENU_GAP = 6            # between a button and the menu under it, in the bar at the top
TIP_PAD = '1px 3px'       # a tooltip's: Qt adds the larger one again on every side and 1 px, so its words stand 5 px from the top, 8 from the side
LINE = 1                # every outline; the frame of what is worked on, the amber one and a kept part's frame are 2
FRAME = 2

# Corners. Pictures and frames keep square ones: they are the video, not a control.
CORNER = 9              # a key, a box, a chosen row, a swatch
BIG_CORNER = 11         # the page's one action, a dialog's button, the tray round a choice
AREA_CORNER = 16        # an area to drop files on
LIST_CORNER = 12        # lists
MENU_CORNER, ITEM_CORNER = 11, 7        # a menu and what is chosen in it
CHECK_CORNER = 5        # a check box
SWITCH_CORNER = 9       # an on/off switch
RING, RING_LOW, RING_CORNER = 4, 3, 6   # the keyboard's ring inside a filled button: px from its edge, in a low button, its corner

BODY = 13               # text sizes: body
SMALL = 12              # data in lines of figures, notes
TINY = 11               # times on a ruler
NAME = 14               # a file's name
STRONG = 15             # the page's one action, the name of the open file
HEADING = 15            # a heading on Settings
PERCENT = 19            # how far a file is
DROP = 26               # "Drop videos here"
CLOCK = 34              # the player's time

SANS, MONO = fonts.SANS, fonts.MONO
ICON_FOLDER = (Path(__file__).resolve().parent.parent / 'assets' / 'icons').as_posix()


def font(px: int = BODY, weight: int = 400, *, mono: bool = False) -> QFont:
    """A font of the app for painting or for one widget. Weights: 400, 500 and 600 for words, 400 and 500 for figures."""
    made = QFont(fonts.families(MONO if mono else SANS))
    made.setPixelSize(px)
    made.setWeight(QFont.Weight(weight))
    # hinted, letters sit on whole pixels at 100% scaling and the space between words all but disappears
    made.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return made


def app_font() -> QFont:
    """The body font of every widget. It is the application's font, not a rule of the style sheet: a font in the sheet's
    ``*`` rule makes Qt set and announce the font of every widget again at each restyle."""
    return font()


def hold_font() -> None:
    """Make the body font the application's font again, once ``apply`` has put the app's look on. Called by core.style
    each time Qt installs the app's style, which happens inside every change of the style sheet: Qt then hands menus,
    lists, tooltips... the platform's own fonts again and would give them to those widgets right after."""
    app = QApplication.instance()
    if _state.get('font') and app is not None:
        app.setFont(app_font())


def __getattr__(name: str):
    if name == 'QSS':
        return current_qss()
    raise AttributeError(name)


# ---------- the style sheet ----------

def build_qss(p: dict) -> str:
    sans, mono = fonts.css(SANS), fonts.css(MONO) + ', monospace'
    arrow = 'light' if QColor(p['ground']).lightness() < 128 else 'dark'
    face, over = p['hover'], mix(p['hover'], p['pressed'], 0.55)        # a key, and under the mouse
    bright = mix(p['inverse'], p['ground'], 0.18)                       # a filled key under the mouse
    keys = ', '.join(f'QPushButton[role="{role}"]{{}}' for role in ('line', 'outlined', 'menu'))
    boxes = 'QLineEdit{}, QPlainTextEdit{}, QTextEdit{}, QSpinBox{}, QDoubleSpinBox{}, QComboBox{}'

    def every(what: str, state: str = '') -> str:
        return what.replace('{}', state)
    return f"""
* {{ color: {p['text']}; }}   /* the body font is the application's font (app_font), not a rule here */
QWidget {{ background: transparent; }}
QMainWindow, QDialog, QWidget#Page, QStackedWidget#Pages {{ background: {p['ground']}; }}
QToolTip {{ font-family: {sans}; font-size: {BODY}px; background: {p['inverse']}; color: {p['on_inverse']};
    border: 0; border-radius: {ITEM_CORNER}px; padding: {TIP_PAD}; }}

/* words */
QLabel[role="window_title"] {{ font-weight: 600; }}       /* app/dialogbar.py */
QLabel[role="big_title"] {{ font-size: {DROP}px; font-weight: 500; }}
QLabel[role="title"], QLabel[role="name"] {{ font-size: {STRONG}px; font-weight: 500; }}
QLabel[role="heading"], QLabel[role="section"] {{ font-size: {HEADING}px; font-weight: 500; }}
QLabel[role="strong"], QLabel[role="problem"] {{ font-weight: 500; }}
QLabel[role="dim"], QLabel[role="empty"] {{ color: {p['muted']}; }}
QLabel[role="small"] {{ color: {p['muted']}; font-size: {SMALL}px; }}
QLabel[role="data"] {{ color: {p['muted']}; font-family: {mono}; font-size: {SMALL}px; }}
QLabel[role="figures"] {{ font-family: {mono}; font-size: {SMALL}px; }}
QLabel[role="clock"] {{ font-family: {mono}; font-size: {CLOCK}px; }}
QLabel[kind="percent"] {{ font-size: {PERCENT}px; font-weight: 600; }}
QLabel[kind="row"] {{ font-size: {NAME}px; font-weight: 500; }}
QLabel[kind="strong"] {{ font-weight: 500; }}
QLabel[role="error"], QLabel[role="warning"] {{ color: {p['warning']}; }}

/* the two bars, areas and lines */
QWidget#TitleBar, QFrame#BottomBar, QFrame[role="drop"], QFrame#Problem {{ background: {p['raised']}; }}
QFrame[role="drop"] {{ border-radius: {AREA_CORNER}px; }}
QFrame#Problem {{ border-radius: {LIST_CORNER}px; }}
QFrame[role="divider"] {{ background: {p['line']}; border: none; }}
QFrame#Drawer {{ background: {p['ground']}; border-top: 1px solid {p['line']}; }}

/* buttons: soft keys with a thin rim. No role: quiet, words only. "line": a page's lesser actions. "main": the page's one
   action. "primary": the same in an ordinary button's size (dialogs, Settings). "menu": opens a list, in a command line.
   "segment": one part of a choice. "outlined": an ordinary button. "page", "caption": painted by app/bars.py. */
QPushButton {{ background: transparent; border: 1px solid transparent; border-radius: {CORNER}px; outline: 0; padding: 0 8px;
    min-height: {SMALL_KEY - 2}px; }}
QPushButton:hover {{ background: {p['hover']}; }}
QPushButton:pressed {{ background: {p['pressed']}; }}
QPushButton:checked {{ background: {p['hover']}; }}
QPushButton[role="outlined"] {{ padding: 0 11px; }}
QPushButton[role="line"] {{ padding: 0 16px; min-height: {KEY - 2}px; }}
QPushButton[role="menu"] {{ padding: 0 11px; min-height: {KEY - 2}px; }}
QPushButton[role="primary"] {{ background: {p['inverse']}; color: {p['on_inverse']}; padding: 0 13px; font-weight: 500;
    border-radius: {BIG_CORNER}px; }}
QPushButton[role="main"] {{ background: {p['inverse']}; color: {p['on_inverse']}; padding: 0 25px;
    min-height: {MAIN_KEY - 2}px; font-size: {STRONG}px; font-weight: 600; border-radius: {BIG_CORNER}px; }}
QPushButton[strong="true"] {{ font-size: {STRONG}px; font-weight: 600; }}     /* "Stop" in the place of the main action, */
QPushButton[strong="true"][role="line"] {{ min-height: {MAIN_KEY - 2}px; }}      /* and as high: nothing under it moves */
QPushButton[role="primary"]:hover, QPushButton[role="main"]:hover {{ background: {bright}; }}
QPushButton[role="primary"]:pressed, QPushButton[role="main"]:pressed {{ background: {p['muted']}; }}
QPushButton[role="icon"] {{ padding: 0; min-width: 28px; }}
QPushButton[low="true"] {{ min-height: 20px; font-weight: 500; }}   /* in a line of words */
QPushButton[role="words"], QPushButton[role="words"]:hover {{ background: transparent; border-radius: 4px; padding: 0;
    text-align: left; }}
QPushButton[role="words"]:hover {{ text-decoration: underline; }}
QPushButton:disabled {{ color: {p['muted']}; }}
{every(keys)} {{ background: {face}; border: 1px solid {p['edge']}; font-weight: 500; }}
{every(keys, ':hover')} {{ background: {over}; }}
{every(keys, ':pressed')} {{ background: {p['pressed']}; }}
QPushButton[open="true"] {{ background: {p['pressed']}; }}      /* a key that stays in: what it opens is open */
{every(keys, ':checked')} {{ background: {p['pressed']}; border-color: {p['text']}; }}
{every(keys, ':disabled')} {{ background: transparent; border-color: {p['line']}; }}
QPushButton[role="primary"]:disabled, QPushButton[role="main"]:disabled {{ background: {face}; color: {p['muted']}; }}
QPushButton[role="page"] {{ min-height: 0; padding: 0; border: 0; }}
QPushButton[role="caption"], QPushButton[role="caption_close"] {{ min-height: 0; padding: 0; border: 0; }}
QToolButton[fieldbutton="true"] {{ background: transparent; border: none; border-radius: 5px; padding: 2px; }}
QToolButton[fieldbutton="true"]:hover {{ background: {p['hover']}; }}

/* a choice: one tray, the chosen part a filled key in it. (A part's margin comes off its padding: the Spanish rows have no
   room to spare.) */
QFrame[role="choice"] {{ background: {face}; border: 1px solid {p['edge']}; border-radius: {BIG_CORNER}px; }}
QFrame[role="choice"]:disabled {{ background: transparent; border-color: {p['line']}; }}
QPushButton[role="segment"] {{ border-radius: {CORNER - 1}px; margin: 2px; padding: 0 9px; min-height: {SMALL_KEY - 8}px; }}
QPushButton[role="segment"][big="true"] {{ padding: 0 11px; min-height: {KEY - 6}px; }}
QPushButton[role="segment"]:hover {{ background: {p['pressed']}; }}
QPushButton[role="segment"]:checked, QPushButton[role="segment"]:checked:hover {{ background: {p['inverse']};
    color: {p['on_inverse']}; font-weight: 500; }}
QPushButton[role="segment"]:checked:disabled {{ background: {p['pressed']}; color: {p['text']}; }}

/* the keyboard: a 2 px line in the colour of the words, in the rim's place, so nothing changes its size; a filled key has its
   ring inside (core.widgets). Buttons only take the focus with the Tab key (core.widgets.tab_focus), so it never lingers
   after a mouse click. */
QPushButton:focus {{ border: 2px solid {p['text']}; padding: 0 7px; min-height: {SMALL_KEY - 4}px; }}
QPushButton[role="icon"]:focus {{ padding: 0; min-width: 26px; }}
QPushButton[role="words"]:focus {{ border: 1px solid {p['text']}; padding: 0; min-height: {SMALL_KEY - 2}px; }}    /* 2 px would touch its letters */
QPushButton[low="true"]:focus {{ min-height: 18px; }}
QPushButton[role="outlined"]:focus {{ padding: 0 10px; }}
QPushButton[role="line"]:focus {{ padding: 0 15px; min-height: {KEY - 4}px; }}
QPushButton[strong="true"][role="line"]:focus {{ min-height: {MAIN_KEY - 4}px; }}
QPushButton[role="menu"]:focus {{ padding: 0 10px; min-height: {KEY - 4}px; }}
QPushButton[role="page"]:focus {{ min-height: 0; padding: 0; border: 0; }}
QPushButton[role="segment"]:focus {{ padding: 0 8px; min-height: {SMALL_KEY - 10}px; }}
QPushButton[role="segment"][big="true"]:focus {{ padding: 0 10px; min-height: {KEY - 8}px; }}
QPushButton[role="primary"]:focus, QPushButton[role="main"]:focus, QPushButton[role="segment"]:checked:focus {{
    border: 1px solid {p['inverse']}; }}
QPushButton[role="primary"]:focus {{ padding: 0 13px; min-height: {SMALL_KEY - 2}px; }}
QPushButton[role="main"]:focus {{ padding: 0 25px; min-height: {MAIN_KEY - 2}px; }}
QPushButton[role="segment"]:checked:focus {{ padding: 0 9px; min-height: {SMALL_KEY - 8}px; }}
QPushButton[role="segment"][big="true"]:checked:focus {{ padding: 0 11px; min-height: {KEY - 6}px; }}

/* boxes */
{every(boxes)} {{ background: {face}; border: 1px solid {p['edge']}; border-radius: {CORNER}px; padding: 0 8px;
    min-height: {SMALL_KEY - 2}px; selection-background-color: {p['inverse']}; selection-color: {p['on_inverse']}; }}
QComboBox, QSpinBox, QDoubleSpinBox {{ font-family: {sans}; }}
QPlainTextEdit, QTextEdit {{ padding: 6px 8px; }}
QLineEdit, QPlainTextEdit, QTextEdit {{ placeholder-text-color: {p['muted']}; }}
QLineEdit[role="figures"] {{ font-family: {mono}; }}
QLineEdit[big="true"] {{ min-height: {KEY - 2}px; padding: 0 11px; font-family: {mono}; }}
QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{ border-color: {p['text']}; }}
{every(boxes, ':focus')}, QComboBox:on {{ border: 2px solid {p['text']}; padding: 0 7px; min-height: {SMALL_KEY - 4}px; }}
QPlainTextEdit:focus, QTextEdit:focus {{ padding: 5px 7px; min-height: {SMALL_KEY - 2}px; }}
QLineEdit[big="true"]:focus {{ padding: 0 10px; min-height: {KEY - 4}px; }}
QLineEdit[error="true"] {{ border-color: {p['warning']}; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{ background: transparent; color: {p['muted']};
    border-color: {p['line']}; }}
QComboBox {{ outline: 0; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox::down-arrow {{ image: url("{ICON_FOLDER}/caret-{arrow}.svg"); width: {ARROW}px; height: {ARROW}px; }}
QComboBox::down-arrow:disabled {{ image: url("{ICON_FOLDER}/caret-{arrow}-off.svg"); }}
QComboBoxPrivateContainer {{ background: transparent; border: none; }}
QComboBox QAbstractItemView {{ background: {p['raised']}; border: 1px solid {p['edge']}; border-radius: {MENU_CORNER}px;
    padding: 4px; outline: 0; }}
QComboBox QAbstractItemView::item {{ padding: 6px 10px 6px 28px; border: none; border-radius: {ITEM_CORNER}px; }}
QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected {{ background: {p['pressed']};
    color: {p['text']}; }}
/* check boxes: the box and its check mark are painted by core.style; the ::indicator rules give only the size */
QCheckBox {{ spacing: 8px; border: 2px solid transparent; border-radius: {ITEM_CORNER}px; padding: 0 2px; outline: 0; }}
QCheckBox::indicator, QAbstractItemView::indicator {{ width: 16px; height: 16px; }}
QCheckBox:focus {{ border-color: {p['text']}; }}
QCheckBox:disabled {{ color: {p['muted']}; }}
QSlider {{ border: 2px solid transparent; border-radius: {CORNER}px; min-height: 18px; outline: 0; }}
QSlider:focus {{ border: 2px solid {p['text']}; }}
QSlider::groove:horizontal {{ background: {p['edge']}; height: 4px; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {p['text']}; height: 4px; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {p['text']}; width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; }}
QSlider::groove:horizontal:disabled, QSlider::sub-page:horizontal:disabled, QSlider::handle:horizontal:disabled {{
    background: {p['line']}; }}

/* lists: thin lines, no stripes */
QTableView, QTreeView, QListView {{ background: {p['field']}; border: 1px solid {p['line']}; border-radius: {LIST_CORNER}px;
    gridline-color: {p['line']}; selection-background-color: {p['selection']}; selection-color: {p['text']}; outline: 0; }}
QTableView:focus, QTreeView:focus, QListView:focus {{ border-color: {p['text']}; }}
QHeaderView, QTableCornerButton::section {{ background: transparent; border: none; }}
QHeaderView::section {{ background: transparent; color: {p['muted']}; border: none; border-bottom: 1px solid {p['line']};
    padding: 5px 8px; font-weight: 400; }}
QHeaderView::section:hover {{ color: {p['text']}; }}
QProgressBar {{ background: {p['line']}; border: none; border-radius: 2px; min-height: 4px; max-height: 4px; }}
QProgressBar::chunk {{ background: {p['text']}; border-radius: 2px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle {{ background: {p['edge']}; border-radius: 3px; }}
QScrollBar::handle:hover {{ background: {p['text']}; }}
QScrollBar::handle:vertical {{ min-height: 28px; }}
QScrollBar::handle:horizontal {{ min-width: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ width: 0; height: 0;
    background: none; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; color: {p['muted']}; padding: 5px 10px; border: 1px solid transparent;
    border-radius: {CORNER}px; }}
QTabBar::tab:selected {{ background: {p['pressed']}; color: {p['text']}; }}
QTabBar::tab:hover {{ color: {p['text']}; }}
QTabBar::tab:selected:focus {{ border-color: {p['text']}; }}
QPlainTextEdit#Log, QPlainTextEdit#Details {{ font-family: {mono}; font-size: {SMALL}px; }}

/* Settings and setup: rows on the ground with a thin line between them */
QFrame#SettingGroup, QFrame#SetupGroup {{ border-top: 1px solid {p['line']}; }}
QFrame#SettingRow, QFrame#SetupRow {{ border-bottom: 1px solid {p['line']}; }}
QFrame#SettingRow[fold="true"]:hover, QFrame#SettingRow[problem="true"], QFrame#SetupRow[problem="true"] {{
    background: {p['raised']}; border-radius: {CORNER}px; }}

QMenu {{ background: {p['raised']}; border: 1px solid {p['edge']}; border-radius: {MENU_CORNER}px; padding: 4px; }}
QMenu::item {{ padding: 7px 18px 7px 14px; border: none; border-radius: {ITEM_CORNER}px; background: transparent; }}
QMenu::item:selected {{ background: {p['inverse']}; color: {p['on_inverse']}; }}
QMenu::item:disabled {{ color: {p['muted']}; background: transparent; }}
QMenu[pictures="true"]::item {{ padding-left: 8px; }}      /* the pages' menus: a picture, then the name */
QMenu[pictures="true"]::icon {{ padding-left: 10px; }}
QMenu::separator {{ height: 1px; margin: 4px 8px; background: {p['line']}; }}
QSplitter::handle {{ background: transparent; }}
QSplitter::handle:vertical {{ height: 6px; }}
QSplitter::handle:vertical:hover {{ background: {p['edge']}; }}   /* Activity's height can be dragged */
QMessageBox QLabel {{ min-width: 320px; }}
QMessageBox QPushButton {{ border-color: {p['edge']}; padding: 0 11px; }}     /* else a question ends in bare words */
QMessageBox QLabel#qt_msgboxex_icon_label, QMessageBox QLabel#qt_msgbox_label {{ min-width: 0px; }}
"""


def current_qss() -> str:
    return build_qss(PALETTE)


# ---------- switching ----------

class _Signals(QObject):
    changed = Signal(str)       # the palette now in use: 'light' or 'dark'


signals = _Signals()


def resolve(mode: str) -> str:
    """'light' or 'dark' for a saved choice; 'system' asks the operating system (via Qt's colour scheme)."""
    if mode in PALETTES:
        return mode
    return 'dark' if _system_scheme() == Qt.ColorScheme.Dark else 'light'


def _system_scheme():
    """The computer's colour scheme as Qt reports it (Unknown where Qt cannot tell: then the light look)."""
    app = QGuiApplication.instance()
    return app.styleHints().colorScheme() if app is not None else Qt.ColorScheme.Unknown


def current() -> str:
    return _state['mode']


def is_dark() -> bool:
    return _state['mode'] == 'dark'


def apply(mode: str = 'system', *, restyle: bool = True) -> str:
    """Use the palette for ``mode`` ('system', 'light' or 'dark'): refill PALETTE in place, set the app's style sheet and tell every
    widget that has a ``retheme()`` method (icons made from the old colours). Returns the one now in use."""
    guard = QGuiApplication.instance()
    if guard is not None and hasattr(guard.styleHints(), 'setColorScheme'):
        # Qt 6.8+: an explicit choice also tells the platform (title bar, native dialogs); 'system' lets go again
        if mode in PALETTES:
            _forced[0] = True
            guard.styleHints().setColorScheme(Qt.ColorScheme.Dark if mode == 'dark' else Qt.ColorScheme.Light)
        elif _forced[0]:
            _forced[0] = False
            guard.styleHints().setColorScheme(Qt.ColorScheme.Unknown)
    name = resolve(mode)
    before = dict(PALETTE)
    PALETTE.update(PALETTES[name])
    _state['mode'] = name
    if restyle:
        app = QApplication.instance()
        if app is not None:
            _restyle(app, before)
        signals.changed.emit(name)
    return name


def shown() -> bool:
    """Does the open app really have its style sheet on? For its start check."""
    app = QApplication.instance()
    return app is not None and app.styleSheet() == current_qss()


def box(painter, place, corner: float = CORNER) -> None:
    """A box with round corners, with the painter's own pen and brush."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.drawRoundedRect(place, corner, corner)
    painter.restore()


def fill(painter, place, colour: str, corner: float = CORNER) -> None:
    """A filled area with round corners: a chosen row, a swatch, a handle."""
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(colour))
    box(painter, place, corner)
    painter.restore()


def _restyle(app, before: dict) -> None:
    """Put the new palette on screen: font, Qt palette, style sheet, list items' colours, every ``retheme()``.

    Fast on purpose (a switch took 2.2 s on Windows before). Changing the sheet of a running app makes Qt
    restyle every widget once for each level of windows and boxes above it (about ten times each here). Taking the sheet
    off first and then setting the new one restyles each widget twice instead (``_Aside`` keeps the first of the two short); the end
    result is the same as a fresh start (tests/test_dark_mode.py checks). The visible windows stop drawing meanwhile, so they repaint once at the end
    instead of showing the in-between plain look.

    The body font is set before and after the sheet, and in between by core.style (``hold_font``): a sheet change gives
    menus, lists and tooltips the platform's own fonts again, which the old ``*`` font rule used to hide."""
    _state.setdefault('qt_font', app.font())     # Qt's own font, for plain()
    from . import moves
    _state['font'] = True        # from now on the app's style keeps the body font (hold_font)
    windows = [window for window in app.topLevelWidgets() if window.isVisible() and window.updatesEnabled()]
    with moves.recoloured(windows):         # what is seen stays meanwhile, and goes over into the new colours
        _put_on(app, before, windows)


def _put_on(app, before: dict, windows: list) -> None:
    for window in windows:
        window.setUpdatesEnabled(False)
    try:
        app.setFont(app_font())
        app.setPalette(native_palette())      # before the sheet, so each widget's colours are worked out only once
        aside = _Aside(app)
        try:
            if app.styleSheet():
                app.setStyleSheet('')
            aside.back(own_sheets=False)
            app.setStyleSheet(current_qss())
        finally:
            aside.back()
        app.setFont(app_font())     # for widgets made from now on, also where core.style is not in use (tests)
        _remap_items(app, before, PALETTE)
        for widget in app.allWidgets():
            retheme = getattr(widget, 'retheme', None)
            if callable(retheme):
                try:
                    retheme()
                except Exception:       # one widget must not stop the others from restyling
                    pass
            widget.update()
        aside.restyle_own_sheets()
        _lay_out(app)
    finally:
        for window in windows:
            window.setUpdatesEnabled(True)      # and repaint, once


class _Aside:
    """While the app's sheet is changed, two kinds of work that Qt would do for nothing are left out:

    - between the old sheet and the new one no widget is told of a new style (Qt tells those without WA_SetStyle): each
      would work out its size and place in the plain look. Qt still takes the old sheet off every widget;
    - a widget with a sheet of its own and all inside it are passed over by both changes (Qt restyles those with
      WA_WState_Polished): Qt would restyle them again for each level of boxes. Setting their own sheet again once the new
      app sheet is on restyles them, once."""

    def __init__(self, app):
        every = app.allWidgets()
        polished, own_style = Qt.WidgetAttribute.WA_WState_Polished, Qt.WidgetAttribute.WA_SetStyle
        self.own_sheets = [(widget, widget.styleSheet()) for widget in every if widget.styleSheet()]
        self.inside = {part for widget, _ in self.own_sheets for part in (widget, *widget.findChildren(QWidget))}
        self.marks = [(widget, own_style, False) for widget in every if not widget.testAttribute(own_style)]
        self.marks += [(widget, polished, True) for widget in self.inside if widget.testAttribute(polished)]
        for widget, mark, usual in self.marks:
            widget.setAttribute(mark, not usual)

    def back(self, own_sheets: bool = True) -> None:
        """Put the marks back; ``own_sheets=False``: not yet those of the widgets with their own sheet."""
        for widget, mark, usual in self.marks:
            if own_sheets or widget not in self.inside:
                try:
                    widget.setAttribute(mark, usual)
                except RuntimeError:        # deleted meanwhile
                    pass

    def restyle_own_sheets(self) -> None:
        for widget, before in self.own_sheets:
            try:
                if widget.styleSheet() == before:       # else ``retheme()`` has just given it a new one
                    widget.setStyleSheet(before)
            except RuntimeError:        # deleted meanwhile
                pass


def _lay_out(app) -> None:
    """Lay the visible widgets out in their new fonts and margins, the innermost first. Left to itself Qt starts anywhere and lays a
    page out again each time a part of it changes its size."""
    def depth(widget) -> int:
        steps = 0
        while (widget := widget.parentWidget()) is not None:
            steps += 1
        return steps
    for widget in sorted((w for w in app.allWidgets() if w.isVisible() and w.layout() is not None), key=depth, reverse=True):
        try:
            widget.layout().activate()
        except RuntimeError:        # deleted meanwhile
            pass


def plain() -> None:
    """Take the app's look off again: no style sheet, Qt's own palette and font, the computer's colour scheme. For tests
    that put the look on and must leave the plain state the other tests run in: ``apply`` also sets the
    application's font, which outlasts the style sheet (a later test measuring sizes would get the app's font without
    its sheet, a mix the app never shows)."""
    app = QApplication.instance()
    if app is None:
        return
    _state['font'] = False
    if 'qt_font' in _state:
        app.setFont(_state['qt_font'])
    app.setStyleSheet('')       # (Qt hands the platform's own fonts back to menus, labels... as it sets its style)
    app.setPalette(QPalette())
    _forced[0] = False
    QGuiApplication.styleHints().setColorScheme(Qt.ColorScheme.Unknown)


ITEM_ROLES = ('text', 'muted', 'warning', 'live')


def _remap_items(app, old: dict, new: dict) -> None:
    """Rows and cells of the item lists that were given a palette colour (a warning's amber, a dim row's grey) take
    the same role's colour in the new palette. A colour that is not in the old palette is left alone."""
    if not old or old == new:
        return
    role_of = {}        # the roles list items really use go first: another role may have the same colour
    for role, colour in [(role, old[role]) for role in ITEM_ROLES if role in old] + list(old.items()):
        role_of.setdefault(colour.lower(), role)

    def swap(brush):
        if brush.style() == Qt.BrushStyle.NoBrush:
            return None
        role = role_of.get(brush.color().name().lower())
        return QBrush(QColor(new[role])) if role in new and role else None

    from PySide6.QtWidgets import QListWidget, QTableWidget, QTreeWidget
    for view in app.allWidgets():
        try:
            if isinstance(view, QTreeWidget):
                stack = [view.topLevelItem(i) for i in range(view.topLevelItemCount())]
                while stack:
                    item = stack.pop()
                    stack.extend(item.child(i) for i in range(item.childCount()))
                    for column in range(view.columnCount()):
                        for get, put in ((item.foreground, item.setForeground), (item.background, item.setBackground)):
                            brush = swap(get(column))
                            if brush is not None:
                                put(column, brush)
            elif isinstance(view, QTableWidget):
                for row in range(view.rowCount()):
                    for column in range(view.columnCount()):
                        item = view.item(row, column)
                        if item is not None:
                            for get, put in ((item.foreground, item.setForeground), (item.background, item.setBackground)):
                                brush = swap(get())
                                if brush is not None:
                                    put(brush)
            elif isinstance(view, QListWidget):
                for row in range(view.count()):
                    item = view.item(row)
                    for get, put in ((item.foreground, item.setForeground), (item.background, item.setBackground)):
                        brush = swap(get())
                        if brush is not None:
                            put(brush)
        except RuntimeError:        # a widget that is being deleted
            continue


def bind(widget, build) -> None:
    """Run ``build()`` now and again whenever the theme changes. For anything made from palette colours that the style
    sheet cannot reach: icons, pixmaps, a widget's own style sheet. ``build`` must only read PALETTE when it runs."""
    previous = getattr(widget, 'retheme', None)

    def run():
        if callable(previous):
            previous()
        build()
    widget.retheme = run
    build()


def native_palette() -> QPalette:
    """Qt's own palette in the app's colours, for the parts a style sheet does not reach (native dialogs' text,
    scroll corners, menus of the platform style)."""
    p = PALETTE
    palette = QPalette()
    role = QPalette.ColorRole
    for part, key in ((role.Window, 'ground'), (role.WindowText, 'text'), (role.Base, 'field'), (role.AlternateBase, 'raised'),
                      (role.Text, 'text'), (role.Button, 'raised'), (role.ButtonText, 'text'), (role.ToolTipBase, 'inverse'),
                      (role.ToolTipText, 'on_inverse'), (role.Highlight, 'selection'), (role.HighlightedText, 'text'),
                      (role.PlaceholderText, 'muted'), (role.Link, 'text')):
        palette.setColor(part, QColor(p[key]))
    for part in (role.WindowText, role.Text, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, part, QColor(p['muted']))
    return palette


def follow_system(get_mode) -> None:
    """Connect Qt's colour-scheme change signal: while ``get_mode()`` is 'system', re-apply when the OS switches."""
    app = QGuiApplication.instance()
    if app is None:
        return
    app.styleHints().colorSchemeChanged.connect(lambda *_: rescheme(get_mode))


def rescheme(get_mode) -> None:
    """The computer's colour scheme changed: restyle, but only while the choice is 'system'."""
    if get_mode() == 'system':
        apply('system')


# ---------- the app icon ----------

# Four frames on a black square with round corners: two done (white), one being worked on (an outline), one still to come
# (grey). The same picture everywhere: light and dark, Windows and Mac. Measured on a 128-unit grid.
LOGO_GROUND, LOGO_WHITE, LOGO_GREY = '#000000', '#f2f2f2', '#8c8c8c'
LOGO_CORNER, FRAME_CORNER = 28, 6
MAC_ICON_MARGIN = 0.1           # macOS draws icons about 80 % of the canvas, with empty space round them


def _logo_measures(wide: int) -> tuple[int, int, int, int]:
    """In whole pixels, so that every edge is sharp: from the edge to the frames, a frame's side, the gap between two, the
    outline. Small logos get a wider gap and larger frames than the grid says, so the frames can be told apart in a taskbar."""
    gap = max(2, 2 * round(wide / 32))
    side = -(-(wide - gap) * 3 // 10)               # rounded up
    return (wide - gap - 2 * side) // 2, side, gap, max(1, round(wide * 7 / 128))


def _draw_icon(size: int, margin: float = 0.0) -> QImage:
    """The app icon. ``margin`` leaves that share of the canvas empty on every side."""
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    empty = round(size * margin)
    painter.translate(empty, empty)
    wide = size - 2 * empty
    edge, side, gap, line = _logo_measures(wide)

    def fill(place: QRectF, colour: str, corner: float):
        painter.setBrush(QColor(colour))
        painter.drawRoundedRect(place, corner, corner)
    fill(QRectF(0, 0, wide, wide), LOGO_GROUND, wide * LOGO_CORNER / 128)
    for number, colour in enumerate((LOGO_WHITE, LOGO_WHITE, LOGO_WHITE, LOGO_GREY)):
        place = QRectF(edge + (number % 2) * (side + gap), edge + (number // 2) * (side + gap), side, side)
        fill(place, colour, max(1, wide * FRAME_CORNER / 128))
        if number == 2:
            fill(place.adjusted(line, line, -line, -line), LOGO_GROUND, 0)
    painter.end()
    return image


def logo(side: int, ratio: float = 1.0) -> QPixmap:
    """The app's logo for a place in a window, ``side`` px wide, as sharp as the screen (``ratio``) allows."""
    picture = QPixmap.fromImage(_draw_icon(round(side * ratio)))
    picture.setDevicePixelRatio(ratio)
    return picture


ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)         # 20 and 40: a tray and taskbar at 125 %


@cache
def app_icon() -> QIcon:
    """Drawn once, then reused (it is asked for several times while the window starts)."""
    icon = QIcon()
    for size in ICO_SIZES:
        icon.addPixmap(QPixmap.fromImage(_draw_icon(size, MAC_ICON_MARGIN if system.IS_MAC else 0)))
    return icon


def save_ico(path) -> bool:
    """Write the .ico used by the desktop shortcut: every size Windows asks for, each stored as PNG."""
    import struct
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    images = []
    for size in ICO_SIZES:
        image = _draw_icon(size).convertToFormat(QImage.Format.Format_ARGB32)
        if size >= 256:          # big size as PNG (small and sharp)
            data = QByteArray()
            buffer = QBuffer(data)
            buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            if not image.save(buffer, 'PNG'):
                return False
            images.append((size, bytes(data)))
            continue
        # small sizes as classic bitmaps, which every part of Windows can read
        rows = [bytes(image.constScanLine(y))[:size * 4] for y in range(size - 1, -1, -1)]
        # the mask, for parts that know no half-transparent pixels: 1 where nothing is drawn (the corners)
        mask = [''.join('0' if image.pixelColor(x, y).alpha() else '1' for x in range(size)) for y in range(size - 1, -1, -1)]
        width = (size + 31) // 32 * 32
        dib = struct.pack('<IiiHHIIiiII', 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
        images.append((size, dib + b''.join(rows) + b''.join(int(row.ljust(width, '0'), 2).to_bytes(width // 8, 'big') for row in mask)))
    header = struct.pack('<HHH', 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b'', b''
    for size, png in images:
        entries += struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0, 1, 32, len(png), offset)
        blobs += png
        offset += len(png)
    try:
        with open(path, 'wb') as file:
            file.write(header + entries + blobs)
    except OSError:
        return False
    return True


def save_icns(path) -> bool:
    """Write the .icns used by the Mac app (needs the `iconutil` program that comes with macOS)."""
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as temp:
        iconset = Path(temp) / 'AppIcon.iconset'
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                name = f'icon_{size}x{size}{"@2x" if scale == 2 else ""}.png'
                if not _draw_icon(size * scale, MAC_ICON_MARGIN).save(str(iconset / name), 'PNG'):
                    return False
        result = hidden.run(['iconutil', '-c', 'icns', str(iconset), '-o', str(path)], capture_output=True)
        return result.returncode == 0
