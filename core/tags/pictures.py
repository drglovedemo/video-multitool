"""A picture from anywhere as a cover. JPG and PNG go into the file as they are, byte for byte; every other kind Pillow can read (WebP, HEIC,
AVIF, BMP, TIFF, GIF) becomes one of the two, and one that is too large is made smaller. The picture itself is only read. No Qt."""
from __future__ import annotations

import io
import os
from contextlib import suppress

from .. import words
from . import model, texts
from .model import BadDetail, Cover

MOST_FILE = 400_000_000         # bytes: more than this is not read at all
SIDE = 3000                     # px: the longest side of a cover that has to be made anew
LEAST_SIDE = 300                # px: smaller than this it is no use any more
_QUALITY = 92


def read_cover(path) -> Cover:
    """A picture file chosen as cover."""
    if (size := os.path.getsize(path)) > MOST_FILE:
        raise _too_big(size)
    with open(path, 'rb') as file:
        return cover_of(file.read())


def cover_of(data: bytes) -> Cover:
    """These bytes, whatever kind of picture they are, as a cover a video file can hold. BadDetail when they are none."""
    cover = Cover.of(data)
    if cover is not None and len(data) <= model.MOST_COVER:
        if not cover.size or not all(cover.size):
            raise BadDetail(texts.COVER_NOT_PICTURE, 'cover')
        return cover
    return _made(data)


def _too_big(size: int) -> BadDetail:
    return BadDetail(texts.COVER_TOO_BIG.format(size=words.size(size)), 'cover')


def _made(data: bytes) -> Cover:
    from PIL import Image                       # only now: the app starts without it
    with suppress(ImportError):                 # then only HEIC is not read
        import pillow_heif
        pillow_heif.register_heif_opener()
    try:
        return _written(_opened(data), len(data))
    except BadDetail:
        raise
    except (MemoryError, Image.DecompressionBombError):
        raise _too_big(len(data)) from None
    except Exception:                           # Pillow raises many kinds for damaged pictures
        raise BadDetail(texts.COVER_NOT_PICTURE, 'cover') from None


def _opened(data: bytes):
    from PIL import Image, ImageOps
    with Image.open(io.BytesIO(data)) as opened:
        if opened.format == 'JPEG':
            opened.draft('RGB', (SIDE, SIDE))   # a very large photo is read at half or a quarter of its size at once
        picture = ImageOps.exif_transpose(opened)
        picture.load()
    profile = picture.info.get('icc_profile') if picture.mode in ('RGB', 'RGBA') else None
    if 'A' in picture.getbands() or 'transparency' in picture.info:
        picture = picture.convert('RGBA')
        if picture.getchannel('A').getextrema()[0] == 255:      # nothing is see-through after all
            picture = picture.convert('RGB')
    elif picture.mode != 'RGB':
        picture = picture.convert('RGB')
    picture.info = {'icc_profile': profile} if profile else {}
    return picture


def _written(picture, was: int) -> Cover:
    """The largest that fits: as a JPG, or as a PNG where parts are see-through."""
    side = min(SIDE, max(picture.size))
    kind = {'format': 'PNG', 'optimize': True} if picture.mode == 'RGBA' else {'format': 'JPEG', 'quality': _QUALITY, 'optimize': True}
    while True:
        smaller = picture.copy()
        smaller.thumbnail((side, side))
        out = io.BytesIO()
        smaller.save(out, **kind, **({'icc_profile': picture.info['icc_profile']} if picture.info else {}))
        if out.tell() <= model.MOST_COVER:
            return Cover.of(out.getvalue())
        side = side * 2 // 3
        if side < LEAST_SIDE:
            raise _too_big(was)
