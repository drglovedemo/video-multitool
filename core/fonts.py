"""The app's own fonts, shipped in ``assets/fonts`` so Windows and macOS look the same.

- **Spline Sans** 400/500/600: every word.
- **Spline Sans Mono** 400/500: figures: times, sizes, percentages in lines of data, the log.

Both are OFL (licences beside the files, listed in THIRD-PARTY-NOTICES.md). Loading takes a few milliseconds; it runs once,
before the style sheet is set. A font that fails to load is logged and Qt falls back to the system font: the app still works.

Neither has Japanese, Chinese, Korean, Arabic, Hebrew, Thai, Greek or Cyrillic letters, nor emoji. Those come from the
computer's own fonts (``FALLBACKS``); left to itself, Qt picks very old ones on Windows. Qt opens a fallback font only when a
text needs it, so the list costs nothing at start-up.
"""
from __future__ import annotations

import logging
from pathlib import Path

from . import system

FOLDER = Path(__file__).resolve().parent.parent / 'assets' / 'fonts'   # also right inside the packaged app
SANS, MONO = 'Spline Sans', 'Spline Sans Mono'
# In this order: the first font that has a letter draws it. The one with the Western alphabets comes first, since the
# Japanese fonts also hold Greek and Cyrillic letters, but as wide as a Japanese one.
FALLBACKS = (
    ('Helvetica Neue', 'Hiragino Sans', 'PingFang SC', 'Apple SD Gothic Neo', 'Geeza Pro', 'Arial Hebrew', 'Thonburi',
     'Kohinoor Devanagari', 'Apple Color Emoji') if system.IS_MAC else
    ('Segoe UI', 'Yu Gothic UI', 'Microsoft YaHei UI', 'Malgun Gothic', 'Leelawadee UI', 'Nirmala UI', 'Segoe UI Symbol',
     'Segoe UI Emoji') if system.IS_WINDOWS else ())
_loaded: list[str] | None = None


def families(*own: str) -> list[str]:
    """A font (or several, first choice first) and, behind it, the system's fonts for the letters it lacks."""
    return [*own, *FALLBACKS]


def css(*own: str) -> str:
    """``families`` as the value of a style sheet's ``font-family``."""
    return ', '.join(f"'{name}'" for name in families(*own))


def load() -> list[str]:
    """Register the fonts with Qt (once; needs a QGuiApplication). Returns the families that loaded."""
    global _loaded
    if _loaded is not None:
        return _loaded
    from PySide6.QtGui import QFontDatabase
    families: set[str] = set()
    for file in sorted(FOLDER.glob('*.ttf')):
        font_id = QFontDatabase.addApplicationFont(str(file))
        if font_id < 0:
            logging.getLogger(__name__).warning('Font not loaded: %s', file.name)
            continue
        families.update(QFontDatabase.applicationFontFamilies(font_id))
    _loaded = sorted(families)
    return _loaded
