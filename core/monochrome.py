"""The look "Monochrome": black, white and grey, and every control a soft, filled key with round corners (DESIGN.md). All of
its values stand here: colours, corners, and the rules that go after the app's own style sheet.

The same roles as in Monitors, with two differences: ``live`` is the colour of the words, not red (what is worked on has a
frame, a percentage or a playhead instead), and ``edge``, a thin rim, goes round every key: it is what makes a key's edge
visible, 3:1 on the window in both modes.
"""
from __future__ import annotations

from . import looks

DARK = {
    'ground': '#000000', 'raised': '#111111', 'field': '#0a0a0a', 'line': '#2c2c2c', 'edge': '#666666',
    'text': '#f5f5f5', 'muted': '#a3a3a3', 'inverse': '#f5f5f5', 'on_inverse': '#000000',
    'hover': '#1c1c1c', 'pressed': '#333333', 'selection': '#2a2a2a',
    'live': '#f5f5f5', 'warning': '#f2b84a', 'veil': '#000000', 'stage': '#000000',
}
LIGHT = {
    'ground': '#ffffff', 'raised': '#f3f3f3', 'field': '#ffffff', 'line': '#dcdcdc', 'edge': '#878787',
    'text': '#000000', 'muted': '#555555', 'inverse': '#000000', 'on_inverse': '#ffffff',
    'hover': '#ececec', 'pressed': '#d6d6d6', 'selection': '#e2e2e2',
    'live': '#000000', 'warning': '#754a00', 'veil': '#ffffff', 'stage': '#7c7c7c',
}

KEY = 9                 # px: the corner of a key, a box, a chosen part
BIG = 11                # the page's one action, a dialog's button, the tray round a choice
AREA = 16               # an area to drop files on
LIST = 12               # lists
MENU, ITEM = 11, 7      # a menu and what is chosen in it


def _fades(p: dict) -> str:
    """The keys' colours while the mouse comes and goes (as ``theme.hover_steps`` does for the app's own buttons)."""
    from . import theme
    over = theme.mix(p['hover'], p['pressed'], 0.55)
    keys = [(f'QPushButton[role="{role}"]', {'background': (p['hover'], over)}) for role in ('line', 'outlined', 'menu')]
    return theme.fade_rules(keys)


def sheet(p: dict) -> str:
    from . import fonts, theme
    sans = fonts.css(fonts.SANS)
    small, key, main = theme.SMALL_KEY, theme.KEY, theme.MAIN_KEY
    face, over = p['hover'], theme.mix(p['hover'], p['pressed'], 0.55)
    keys = ', '.join(f'QPushButton[role="{role}"]{{}}' for role in ('line', 'outlined', 'menu'))

    def every(state: str = '') -> str:
        return keys.replace('{}', state)
    return f"""
/* ---------- Monochrome ---------- */
QPushButton {{ border-radius: {KEY}px; }}
{every()} {{ background: {face}; border: 1px solid {p['edge']}; font-weight: 500; }}
{every(':hover')} {{ background: {over}; }}
{_fades(p)}
{every(':pressed')} {{ background: {p['pressed']}; }}
/* a key that stays in: what it opens is open */
QPushButton[open="true"] {{ background: {p['pressed']}; }}
{every(':checked')} {{ background: {p['pressed']}; border-color: {p['text']}; }}
{every(':disabled')} {{ background: transparent; border-color: {p['line']}; }}
QPushButton[role="menu"] {{ font-family: {sans}; }}
QPushButton[role="main"], QPushButton[role="primary"] {{ border-radius: {BIG}px; }}
QPushButton[role="primary"]:disabled, QPushButton[role="main"]:disabled {{ background: {face}; }}
QPushButton[role="words"] {{ border-radius: 4px; }}

QFrame[role="choice"] {{ background: {face}; border: 1px solid {p['edge']}; border-radius: {BIG}px; }}
QFrame[role="choice"]:disabled {{ background: transparent; border-color: {p['line']}; }}
/* (a part's margin comes off its padding: a tray is as wide as in Monitors, the Spanish rows have no room to spare) */
QPushButton[role="segment"] {{ border-radius: {KEY - 1}px; margin: 2px; padding: 0 9px; min-height: {small - 8}px; }}
QPushButton[role="segment"][big="true"] {{ padding: 0 11px; min-height: {key - 6}px; }}
QPushButton[role="segment"]:hover {{ background: {p['pressed']}; }}

/* the keyboard: a 2 px line in the colour of the words; a filled key has its ring inside (core.widgets) */
QPushButton, QCheckBox, QComboBox, QSlider {{ outline: 0; }}
QPushButton:focus {{ border: 2px solid {p['text']}; padding: 0 7px; min-height: {small - 4}px; }}
QPushButton[role="icon"]:focus {{ padding: 0; min-width: 26px; }}
QPushButton[role="words"]:focus {{ padding: 0; }}
QPushButton[low="true"]:focus {{ min-height: 18px; }}
QPushButton[role="outlined"]:focus {{ padding: 0 10px; min-height: {small - 4}px; }}
QPushButton[role="line"]:focus {{ padding: 0 15px; min-height: {key - 4}px; }}
QPushButton[role="menu"]:focus {{ padding: 0 10px; min-height: {key - 4}px; }}
QPushButton[role="segment"]:focus {{ padding: 0 8px; min-height: {small - 10}px; }}
QPushButton[role="segment"][big="true"]:focus {{ padding: 0 10px; min-height: {key - 8}px; }}
QPushButton[role="primary"]:focus, QPushButton[role="main"]:focus, QPushButton[role="segment"]:checked:focus {{
    border: 1px solid {p['inverse']}; }}
QPushButton[role="primary"]:focus {{ padding: 0 13px; min-height: {small - 2}px; }}
QPushButton[role="main"]:focus {{ padding: 0 25px; min-height: {main - 2}px; }}
QPushButton[role="segment"]:checked:focus {{ padding: 0 9px; min-height: {small - 8}px; }}
QPushButton[role="segment"][big="true"]:checked:focus {{ padding: 0 11px; min-height: {key - 6}px; }}

QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ background: {face};
    border-color: {p['edge']}; border-radius: {KEY}px; }}
QLineEdit[big="true"] {{ background: {face}; border-color: {p['edge']}; }}
QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{ border-color: {p['text']}; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus,
QComboBox:on {{ border: 2px solid {p['text']}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QComboBox:on {{ padding: 0 7px;
    min-height: {small - 4}px; }}
QLineEdit[big="true"]:focus {{ padding: 0 10px; min-height: {key - 4}px; }}
QPlainTextEdit:focus, QTextEdit:focus {{ padding: 5px 7px; }}
QLineEdit[error="true"] {{ border-color: {p['warning']}; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{ background: transparent; border-color: {p['line']}; }}
QComboBox, QSpinBox, QDoubleSpinBox {{ font-family: {sans}; }}
QToolButton[fieldbutton="true"] {{ border-radius: 5px; }}
QComboBox QAbstractItemView {{ border: 1px solid {p['edge']}; border-radius: {MENU}px; padding: 4px; }}
QComboBox QAbstractItemView::item {{ border-radius: {ITEM}px; }}
QCheckBox {{ border: 2px solid transparent; border-radius: {ITEM}px; padding: 0 2px; }}
QCheckBox:focus {{ border-color: {p['text']}; }}
QCheckBox:disabled {{ color: {p['muted']}; }}

QFrame[role="drop"] {{ border-radius: {AREA}px; }}
QFrame#Problem {{ border-radius: {LIST}px; }}
QTableView, QTreeView, QListView {{ border: 1px solid {p['line']}; border-radius: {LIST}px; }}
QTableView:focus, QTreeView:focus, QListView:focus {{ border-color: {p['text']}; }}
QHeaderView, QHeaderView::section, QTableCornerButton::section {{ background: transparent; }}
QTabBar::tab {{ border-radius: {KEY}px; }}
QTabBar::tab:selected {{ background: {p['pressed']}; }}
QMenu {{ border: 1px solid {p['edge']}; border-radius: {MENU}px; padding: 4px; }}
QMenu::item {{ border-radius: {ITEM}px; }}
QMenu::separator {{ margin: 4px 8px; }}
QToolTip {{ border-radius: {ITEM}px; }}
QSlider::groove:horizontal, QSlider::sub-page:horizontal {{ height: 4px; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; }}
QSlider {{ border: 2px solid transparent; border-radius: {KEY}px; min-height: 18px; }}
QSlider:focus {{ border: 2px solid {p['text']}; }}
QProgressBar, QProgressBar::chunk {{ border-radius: 2px; }}
QScrollBar::handle {{ border-radius: 3px; }}
QFrame#SettingRow[fold="true"]:hover, QFrame#SettingRow[problem="true"], QFrame#SetupRow[problem="true"] {{
    border-radius: {KEY}px; }}

/* the bar at the top: app/bars.py paints its pages; the window's own buttons are keys like the others */
QPushButton[role="caption"], QPushButton[role="caption_close"] {{ min-height: 0; border-radius: {KEY}px; }}
QPushButton[role="page"] {{ min-height: 0; padding: 0; border: 0; }}
QLabel[role="brand"] {{ font-size: {theme.BODY}px; }}
"""


LOOK = looks.Look(looks.MONOCHROME, LIGHT, DARK, corner=KEY, corner_check=5, corner_switch=9, ring=(4, 3, 6), playhead=True,
                  arrow_gap=4, menu_gap=6, bar='tabs', sheet=sheet)
