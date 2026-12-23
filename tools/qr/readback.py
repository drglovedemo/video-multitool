"""Reads a code back (zxing-cpp), from the pixels of a picture or from a saved file.

An SVG file is drawn by Qt's own SVG renderer, as other programs would draw it, and what comes out is read. Qt is loaded
only then: nothing here needs a window, and it may run on a job's thread.
"""
from __future__ import annotations

from pathlib import Path

import zxingcpp
from PIL import Image

SVG_PIXELS_PER_SQUARE = 6       # how large an SVG is drawn for reading: a phone sees at least this much of a print


def holds(picture: Image.Image, payload: str) -> bool:
    """True when a QR code is found in the picture and every code in it says exactly ``payload``."""
    found = zxingcpp.read_barcodes(picture, formats=zxingcpp.BarcodeFormat.QRCode, text_mode=zxingcpp.TextMode.Plain)
    wanted = payload.encode('utf-8')
    return bool(found) and all(one.bytes == wanted and one.text == payload for one in found)


def render_svg(path: Path, side: int) -> Image.Image | None:
    """The SVG file as Qt draws it, ``side`` px wide and high. None when Qt cannot read the file."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    renderer = QSvgRenderer(str(path))
    if not renderer.isValid():
        return None
    image = QImage(side, side, QImage.Format.Format_RGB888)
    image.fill(Qt.GlobalColor.magenta)          # anything the drawing leaves out shows up
    painter = QPainter(image)
    renderer.render(painter, QRectF(0, 0, side, side))
    painter.end()
    return Image.frombuffer('RGB', (side, side), bytes(image.constBits()), 'raw', 'RGB', image.bytesPerLine(), 1)


def saved_file_holds(path: Path, payload: str, *, squares: int) -> bool:
    """Reads the file as it is on the drive. ``squares``: the code's width with its edge (only used for an SVG)."""
    path = Path(path)
    if path.suffix.lower() == '.svg':
        picture = render_svg(path, squares * SVG_PIXELS_PER_SQUARE)
        return picture is not None and holds(picture, payload)
    with Image.open(path) as opened:
        return holds(opened.convert('RGB'), payload)
