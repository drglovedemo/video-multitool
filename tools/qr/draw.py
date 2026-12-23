"""From a text to the squares of a QR code (segno), and from those to a picture (Pillow) or a drawing (SVG). No Qt.

Every code is a full QR code (never a Micro QR, which many phones cannot read) with a quiet edge of four squares. Text that
is not plain ASCII is stored as UTF-8 and says so inside the code, so a phone does not have to guess. With a logo the
strongest error correction is used and the logo's plate takes at most a quarter of the width.
"""
from __future__ import annotations

import base64
import io
import math
from dataclasses import dataclass

import segno
from PIL import Image, ImageOps

from core.errors import MultitoolError

from . import texts

SIZES = (512, 1024, 2048, 4096)         # px, of the PNG
QUIET = 4                               # squares of empty edge round the code
LOGO_SHARE = 0.25                       # of the code's width, for the logo's plate
LOGO_STORED = 512                       # px: the logo inside an SVG is made no larger than this
DENSE_VERSION = 25                      # from here on the squares are very small for a phone camera
MIN_CONTRAST, GOOD_CONTRAST = 2.0, 4.5  # under the first a camera cannot tell the colours apart
BYTES_M, BYTES_H = 2331, 1273           # the most a code holds: without and with a logo


class QrError(MultitoolError):
    """A code that cannot be made or saved. The log gets only the kind of problem: the words may quote what was typed."""
    names_files = True


class TooMuch(QrError):
    """More than one code can hold."""


@dataclass(frozen=True)
class Code:
    """The squares of a code. ``rows``: one bytes per row, 1 = dark."""
    rows: tuple[bytes, ...]
    version: int

    @property
    def width(self) -> int:
        return len(self.rows)

    @property
    def dense(self) -> bool:
        return self.version >= DENSE_VERSION


def make(payload: str, *, logo: bool = False) -> Code:
    try:
        made = segno.make(payload, micro=False, error='h' if logo else 'm', encoding='utf-8', eci=not payload.isascii())
    except segno.DataOverflowError:
        room = BYTES_H if logo else BYTES_M
        raise TooMuch((texts.TOO_MUCH_LOGO if logo else texts.TOO_MUCH).format(count=room)) from None
    return Code(rows=tuple(bytes(1 if value else 0 for value in row) for row in made.matrix), version=made.version)


# ---------- colours ----------

def _luminance(colour: str) -> float:
    def linear(value: int) -> float:
        part = value / 255
        return part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4
    red, green, blue = (linear(int(colour[start:start + 2], 16)) for start in (1, 3, 5))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(dark: str, light: str) -> float:
    first, second = sorted((_luminance(dark), _luminance(light)), reverse=True)
    return (first + 0.05) / (second + 0.05)


def colour_problem(dark: str, light: str) -> str:
    """Why these colours give a code that cannot be read at all, or ''."""
    return texts.SAME_COLOURS if contrast(dark, light) < MIN_CONTRAST else ''


def colour_warnings(dark: str, light: str) -> list[str]:
    """What could keep a phone camera from reading it: our own reader is more forgiving than a phone."""
    found = []
    if _luminance(dark) > _luminance(light):
        found.append(texts.LIGHT_ON_DARK)
    if contrast(dark, light) < GOOD_CONTRAST:
        found.append(texts.WEAK_CONTRAST)
    return found


# ---------- the logo ----------

def load_logo(path) -> Image.Image:
    """A picture to stand in the middle, turned as the camera held it, at most ``LOGO_STORED`` px."""
    try:
        with Image.open(path) as opened:
            opened.draft('RGB', (LOGO_STORED * 2, LOGO_STORED * 2))         # a huge JPEG is read small
            picture = ImageOps.exif_transpose(opened).convert('RGBA')
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise QrError(texts.BAD_LOGO) from None
    picture.thumbnail((LOGO_STORED, LOGO_STORED), Image.Resampling.LANCZOS)
    return picture


def plate_width(width: int) -> int:
    """The side of the logo's plate in squares, at most ``LOGO_SHARE`` of the code; odd, so it sits on the squares."""
    side = math.floor(width * LOGO_SHARE)
    return side if side % 2 else side - 1


def _logo_box(picture: Image.Image, plate: float) -> tuple[float, float]:
    """The logo's width and height inside a plate of ``plate`` squares, with half a square of room round it."""
    room = plate - 1
    scale = room / max(picture.size)
    return picture.width * scale, picture.height * scale


# ---------- the picture ----------

def png(code: Code, dark: str, light: str, size: int, logo: Image.Image | None = None) -> Image.Image:
    """``size`` × ``size`` px. Every square is a whole number of pixels; what is left over widens the edge."""
    across = code.width + 2 * QUIET
    scale = size // across
    if scale < 1:
        raise TooMuch(texts.TOO_MUCH.format(count=BYTES_M))
    start = (size - scale * code.width) // 2
    mask = Image.frombytes('L', (code.width, code.width), b''.join(code.rows))
    mask = mask.point(lambda value: 255 if value else 0).resize((code.width * scale,) * 2, Image.Resampling.NEAREST)
    picture = Image.new('RGB', (size, size), light)
    picture.paste(Image.new('RGB', mask.size, dark), (start, start), mask)
    if logo is not None:
        plate = plate_width(code.width)
        corner = start + (code.width - plate) // 2 * scale
        picture.paste(light, (corner, corner, corner + plate * scale, corner + plate * scale))
        wide, high = (max(1, round(side * scale)) for side in _logo_box(logo, plate))
        small = logo.resize((wide, high), Image.Resampling.LANCZOS)
        middle = corner + plate * scale / 2
        picture.paste(small, (round(middle - wide / 2), round(middle - high / 2)), small)
    return picture


def svg(code: Code, dark: str, light: str, logo: Image.Image | None = None) -> str:
    """One square of the code is one unit; runs of dark squares are one rectangle each."""
    across = code.width + 2 * QUIET
    paths = []                      # one per row: Qt (and others) cut off a single very long path
    for y, row in enumerate(code.rows):
        runs, x = [], 0
        while (x := row.find(1, x)) >= 0:
            end = row.find(0, x)
            end = len(row) if end < 0 else end
            runs.append(f'M{x + QUIET} {y + QUIET}h{end - x}v1h{x - end}z')
            x = end
        if runs:
            paths.append(f'<path d="{"".join(runs)}"/>')
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.1" '
             f'width="{across * 10}" height="{across * 10}" viewBox="0 0 {across} {across}">',
             f'<rect width="{across}" height="{across}" fill="{light}"/>',
             f'<g fill="{dark}" shape-rendering="crispEdges">', *paths, '</g>']
    if logo is not None:
        plate = plate_width(code.width)
        corner = QUIET + (code.width - plate) // 2
        wide, high = _logo_box(logo, plate)
        data = io.BytesIO()
        logo.save(data, 'PNG')
        lines.append(f'<rect x="{corner}" y="{corner}" width="{plate}" height="{plate}" fill="{light}"/>')
        lines.append(f'<image x="{corner + (plate - wide) / 2:.4f}" y="{corner + (plate - high) / 2:.4f}" '
                     f'width="{wide:.4f}" height="{high:.4f}" preserveAspectRatio="none" '
                     f'xlink:href="data:image/png;base64,{base64.b64encode(data.getvalue()).decode("ascii")}"/>')
    return '\n'.join(lines + ['</svg>', ''])
