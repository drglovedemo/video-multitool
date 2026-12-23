"""Test clips that say which frame they are, and reading results back with something other than the app's own reader."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRect
from PySide6.QtGui import QImage, QImageReader

from conftest import ffmpeg
from core import media
from core.proc import CancelToken

BARS = r"geq=lum='if(mod(floor(N/pow(2,floor(X/20))),2),235,16)':cb=128:cr=128"
X264 = ('-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p')
NAMED = {'red': (255, 0, 0), 'lime': (0, 255, 0), 'blue': (0, 0, 255), 'yellow': (255, 255, 0), 'magenta': (255, 0, 255),
         'cyan': (0, 255, 255), 'white': (255, 255, 255), 'gray': (128, 128, 128), 'black': (0, 0, 0)}


class Job:
    """What the work needs of a job."""

    def __init__(self):
        self.token, self.lines, self.percents = CancelToken(), [], []

    def log(self, line):
        self.lines.append(line)

    def report(self, percent):
        self.percents.append(percent)


def numbered(path: Path, *, rate='30', seconds=4, filters='', extra=()) -> media.Clip:
    """A 160×90 clip whose picture says which frame it is: eight black or white bars, the bits of the number."""
    ffmpeg('-f', 'lavfi', '-i', f'color=black:s=160x90:r={rate}:d={seconds},format=yuv420p,{BARS}{filters}',
           *X264, '-g', '40', *extra, path)
    return media.read(path)


def busy(path: Path, *, seconds=2, size='320x180', rate=25, noise=0) -> media.Clip:
    """A clip where everything moves all the time (with ``noise``: and that cannot be packed small)."""
    grain = f',noise=alls={noise}:allf=t' if noise else ''
    ffmpeg('-f', 'lavfi', '-i', f'testsrc2=s={size}:r={rate}:d={seconds}{grain}', *X264, path)
    return media.read(path)


def number(image: QImage) -> int:
    """The frame's number from its bars, whatever size the picture has now."""
    middle = image.height() // 2
    return sum(1 << bit for bit in range(8) if image.pixelColor(int(image.width() / 8 * (bit + 0.5)), middle).green() > 128)


def pixel(image: QImage, x: int, y: int) -> tuple[int, int, int]:
    colour = image.pixelColor(x, y)
    return colour.red(), colour.green(), colour.blue()


def colour(image: QImage, x: int | None = None, y: int | None = None) -> str:
    """The nearest of the clips' plain colours at a point (the middle)."""
    found = pixel(image, image.width() // 2 if x is None else x, image.height() // 2 if y is None else y)
    return min(NAMED, key=lambda name: sum((a - b) ** 2 for a, b in zip(NAMED[name], found)))


def played(path: Path) -> tuple[list[tuple[QImage, int]], int]:
    """(Every picture of a GIF or WebP with how long it stays in ms, how often it repeats: -1 for ever), read with Qt's
    own reader."""
    reader = QImageReader(str(path))
    loops = reader.loopCount()
    found = []
    while True:
        image = reader.read()
        if image.isNull():
            break
        found.append((image.convertToFormat(QImage.Format.Format_RGB32).copy(QRect()), reader.nextImageDelay()))
        if not reader.supportsAnimation():
            break
    return found, loops


def files_in(folder: Path) -> list[str]:
    """Every file under a folder, hidden ones too, as paths from it; the guard's own list of what it made left out."""
    return sorted(str(path.relative_to(folder)).replace('\\', '/') for path in folder.rglob('*')
                  if path.is_file() and not path.name.startswith('.videomultitool-manifest'))
