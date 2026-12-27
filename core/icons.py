"""Every icon of the app: Phosphor icons, weight regular (MIT; ``assets/icons/regular``), drawn in one colour. The same
pictures filled (``assets/icons/fill``) mark the open page in a look whose bar shows icons.

``line_icon(key, colour, size)`` and ``icon`` (which adds the look of a switched-off button) are the only calls the rest of
the app needs. A key is a word of ours from ``NAMES`` or an icon's own name. To add one, put its file in the folder.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap

FOLDER = Path(__file__).resolve().parent.parent / 'assets' / 'icons' / 'regular'
FILLED = FOLDER.parent / 'fill'
# what it means here -> the file: a meaning keeps one icon everywhere
NAMES = {'close': 'x', 'remove': 'x', 'less': 'minus', 'clear': 'trash', 'error': 'warning-circle',
         'folder_open': 'folder-open', 'open_window': 'arrow-square-out', 'external': 'arrow-square-out',
         'refresh': 'arrows-clockwise', 'install': 'download-simple', 'undo': 'arrow-counter-clockwise',
         'chevron_down': 'caret-down', 'chevron_right': 'caret-right', 'minimize': 'minus', 'maximize': 'square',
         'restore': 'copy', 'settings': 'gear', 'video': 'film-strip', 'search': 'magnifying-glass'}


@lru_cache(maxsize=None)
def _source(key: str, filled: bool = False) -> bytes | None:
    try:
        return ((FILLED if filled else FOLDER) / f'{NAMES.get(key, key)}.svg').read_bytes()
    except OSError:
        return None


@lru_cache(maxsize=512)
def _render(key: str, colour: str, size: int, ratio: int, gap: int, filled: bool = False) -> QPixmap | None:
    source = _source(key, filled)
    if source is None:
        return None
    from PySide6.QtSvg import QSvgRenderer          # only when the first icon is drawn
    pixmap = QPixmap((size + gap) * ratio, size * ratio)
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(source.replace(b'currentColor', colour.encode()))).render(painter, QRectF(0, 0, size, size))
    painter.end()
    return pixmap


def line_icon(key: str, colour: str, size: int = 18, gap: int = 0, filled: bool = False) -> QPixmap | None:
    """The icon for ``key`` in one colour, sharp on high-resolution screens (None if there is no such icon). ``gap``:
    empty px added on its right."""
    return _render(key, QColor(colour).name(), size, 2, gap, filled)


def icon(key: str, colour: str, size: int = 16, disabled: str | None = None, checked: str | None = None,
         gap: int = 0) -> QIcon:
    """A QIcon for a button: ``colour`` normally, ``disabled`` (default: the muted colour) when the button is switched off,
    ``checked`` when a checkable button is on. ``gap``: empty px between the icon and the button's words (Qt itself
    leaves only 2); the button's icon size is then ``size + gap`` by ``size``."""
    from . import theme
    result = QIcon()
    normal = line_icon(key, colour, size, gap)
    if normal is None:
        return result
    result.addPixmap(normal, QIcon.Mode.Normal, QIcon.State.Off)
    result.addPixmap(line_icon(key, disabled or theme.PALETTE['muted'], size, gap), QIcon.Mode.Disabled)
    result.addPixmap(line_icon(key, checked or colour, size, gap), QIcon.Mode.Normal, QIcon.State.On)
    return result
