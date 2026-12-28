"""What a look of the app is made of (``Look``), and the list of looks. "Monitors" is the app's own: its colours and rules
stand in ``core/theme.py``. A second look brings its values in one file (``core/monochrome.py``); nothing else in the app
holds a value of its own for it. Which look is in use: ``theme.look()``.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Look:
    key: str                    # saved in the settings
    light: dict                 # palette role -> colour; the roles are explained in core/theme.py (DARK)
    dark: dict
    corner: float = 0           # px, painted by the app itself: chosen rows, swatches, focus lines
    corner_big: float = 0       # the page's one action, the tray round a choice
    corner_check: float = 0     # a check box
    corner_switch: float = 0    # an on/off switch and its thumb
    rims: bool = False          # every key and tray is filled and has a rim
    ring: tuple = (4, 3, 0)     # the keyboard's ring inside a filled button: px from its edge, in a low button, its corner
    playhead: bool = False      # where a strip plays: with a head and dark sides (a look whose ``live`` is not a colour)
    arrow_gap: int = 0          # px more between a menu key's words and its small arrow
    menu_gap: int = 0           # px between a button and the menu under it, in the bar at the top
    bar: str = 'monitors'       # how the bar at the top is built (app/bars.py)
    sheet: Callable[[dict], str] | None = None      # palette -> rules after the app's own style sheet

    def palette(self, mode: str) -> dict:
        return self.dark if mode == 'dark' else self.light


MONITORS, MONOCHROME = 'monitors', 'monochrome'
KEYS = (MONOCHROME, MONITORS)          # in the order they are offered
DEFAULT = MONITORS              # for settings that name no look: whoever has them used the app when Monitors was the only one
FOR_NEW = MONOCHROME            # where the app was never used before (core.settings)
SETTING = 'look'


def usable(key) -> str:
    """A saved choice, or the default for one that does not exist."""
    return key if key in KEYS else DEFAULT
