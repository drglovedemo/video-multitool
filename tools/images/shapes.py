"""The shapes a picture can be cut to, and which part of it stays. No Qt."""
from __future__ import annotations

from PIL import Image

SHAPES = {'1:1': (1, 1), '4:3': (4, 3), '3:2': (3, 2), '16:9': (16, 9), '21:9': (21, 9),
          '4:5': (4, 5), '3:4': (3, 4), '2:3': (2, 3), '9:16': (9, 16)}
MIDDLE = 0.5


def part(size: tuple[int, int], shape: str, place: float = MIDDLE) -> tuple[int, int, int, int] | None:
    """(left, top, right, bottom) of the largest part with this shape. ``place``: where it lies along the side that is cut,
    from 0 (left or top) to 1. None: nothing has to be cut off."""
    if not shape:
        return None
    (width, height), (across, down) = size, SHAPES[shape]
    wide = min(width, max(1, round(height * across / down)))
    high = min(height, max(1, round(width * down / across))) if wide == width else height
    if (wide, high) == (width, height):
        return None
    place = min(1.0, max(0.0, place))
    left, top = round((width - wide) * place), round((height - high) * place)
    return left, top, left + wide, top + high


def without_preview(details: bytes | None) -> bytes | None:
    """The camera details without the small picture cameras put among them: it would still show what was cut off."""
    if not details:
        return details
    exif = Image.Exif()
    exif.load(details)
    return exif.tobytes()               # writes the details only, never the small picture
