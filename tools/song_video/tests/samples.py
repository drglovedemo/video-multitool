"""Made-up songs and pictures for the tests and the pictures of the page. Nothing here comes from a real recording."""
from __future__ import annotations

from pathlib import Path

from conftest import ffmpeg

COLOURS = {'red': (255, 0, 0), 'lime': (0, 255, 0), 'blue': (0, 0, 255), 'yellow': (255, 255, 0)}


def picture(path: Path, colour='red', size=(400, 400), *more) -> Path:
    ffmpeg('-f', 'lavfi', '-i', f'color=c={colour}:s={size[0]}x{size[1]}', '-frames:v', 1, *more, path)
    return path


def song(path: Path, seconds: float = 3, *, rate=44100, channels=2, cover: Path | None = None, more=()) -> Path:
    """A steady tone. ``cover``: put into the file as its front cover."""
    inputs = ['-f', 'lavfi', '-i', f'sine=frequency=440:sample_rate={rate}:duration={seconds}']
    if cover is not None:
        inputs += ['-i', cover]
        more = ['-map', '0:a', '-map', '1:v', '-c:v', 'copy', '-disposition:v', 'attached_pic',
                '-metadata:s:v', 'comment=Cover (front)', *more]
    ffmpeg(*inputs, '-ac', channels, *more, path)
    return path


def beat(path: Path, seconds: float, seed: int = 1, cover: Path | None = None) -> Path:
    """Sound whose loudness goes up and down like music's, so that the strip looks like a song's."""
    shape = (f'(0.35+0.3*sin(2*PI*t/{17 + seed}))*(0.55+0.45*exp(-5*mod(t,0.5)))*'
             f'(sin(2*PI*{55 * (seed + 1)}*t)+0.5*sin(2*PI*{110 * (seed + 1)}*t*(1+0.1*floor(mod(t,4)))))')
    inputs = ['-f', 'lavfi', '-i', f"aevalsrc=exprs='{shape}':s=22050:d={seconds}"]
    more = []
    if cover is not None:
        inputs += ['-i', cover]
        more = ['-map', '0:a', '-map', '1:v', '-c:v', 'copy', '-disposition:v', 'attached_pic']
    ffmpeg(*inputs, *more, path)
    return path


def painting(path: Path, seed: int, size=(1200, 1200)) -> Path:
    """A cover-like picture: a horizon, a low sun and hills in a few flat colours."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QImage, QPainter, QPolygonF
    sky, sun, far, near = (('#d9a066', '#f4e3c1', '#8a5a44', '#3b2a2a'), ('#27455c', '#e9d8a6', '#1b3142', '#0f1c26'),
                           ('#b7c4b1', '#fbf6e9', '#6f8a78', '#33473d'), ('#7d3c4a', '#f0b67f', '#55273a', '#2a1420'))[seed % 4]
    wide, high = size
    image = QImage(wide, high, QImage.Format.Format_RGB32)
    image.fill(QColor(sky))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QColor(sun))
    painter.setBrush(QColor(sun))
    painter.drawEllipse(QPointF(wide * (0.3 + 0.13 * seed), high * 0.42), high * 0.16, high * 0.16)
    for colour, level, tall in ((far, 0.62, 0.17), (near, 0.78, 0.12)):
        painter.setPen(QColor(colour))
        painter.setBrush(QColor(colour))
        tops = [QPointF(wide * step / 6, high * (level - tall * ((step * (seed + 2) + step * step) % 4) / 4)) for step in range(7)]
        painter.drawPolygon(QPolygonF([QPointF(0, high), *tops, QPointF(wide, high)]))
    painter.end()
    image.save(str(path))
    return path
