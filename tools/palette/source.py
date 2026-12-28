"""Opening the picture to read colours from: a picture file, or one frame of a video. No Qt. The file is only read."""
from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageCms, ImageOps

from core import frames, intake, media
from core.errors import MultitoolError

from . import texts

SHOWN = 1280                # px, the longer side of the picture that is kept
MOMENT = 0.33               # of a video's length, the frame shown first (the very start is often black)


class SourceError(MultitoolError):
    names_files = True


@dataclass(frozen=True)
class Source:
    path: Path
    picture: Image.Image                # upright, sRGB, RGBA
    clip: media.Clip | None = None      # for a video
    seconds: float = 0.0                # the moment of ``picture``
    note: str = ''                      # what is to be said about the other files


def _register_heif():
    try:
        import pillow_heif
    except ImportError:             # without it HEIC photos are refused in words like any unreadable file
        return
    pillow_heif.register_heif_opener()


def _to_srgb(picture: Image.Image) -> Image.Image:
    """Wide-colour photos keep their numbers in another space: brought to sRGB, so the codes mean what is seen."""
    profile = picture.info.get('icc_profile')
    if not profile or picture.mode not in ('RGB', 'RGBA', 'CMYK'):
        return picture
    try:
        return ImageCms.profileToProfile(picture, ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                                         ImageCms.createProfile('sRGB'),
                                         outputMode='RGB' if picture.mode == 'CMYK' else picture.mode)
    except (ImageCms.PyCMSError, OSError, ValueError):     # a broken profile: the numbers as they are
        return picture


def read_picture(path: Path) -> Image.Image:
    _register_heif()
    try:
        with Image.open(path) as opened:
            opened.draft('RGB', (SHOWN, SHOWN))         # a huge JPEG is read small
            picture = ImageOps.exif_transpose(opened)
            picture.load()
        if picture.mode.startswith('I'):                # 16-bit greys: 256 times the usual numbers
            picture = picture.convert('I').point(lambda value: value * (1 / 256)).convert('L')
        picture = _to_srgb(picture).convert('RGBA')
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise media.gone(path) or SourceError(texts.NOT_READABLE.format(name=path.name)) from None
    picture.thumbnail((SHOWN, SHOWN), Image.Resampling.LANCZOS)
    return picture


def frame(clip: media.Clip, seconds: float, *, cancel=None) -> Image.Image:
    made = frames.still(clip, seconds, max_width=SHOWN, max_height=SHOWN, cancel=cancel)
    return Image.frombytes('RGB', (made.width, made.height), made.rgb).convert('RGBA')


def open_source(paths, *, cancel=None) -> Source:
    """The first picture or video among these files and folders."""
    taken = intake.take(paths, ('image', 'video'))
    if not taken.files:
        raise SourceError(taken.nothing())
    path, note = taken.files[0], texts.ONE_AT_A_TIME if len(taken.files) > 1 else taken.note()
    if media.kind_of(path) == 'image':
        return Source(path, read_picture(path), note=note)
    clip = media.read(path, cancel=cancel)
    if clip.video is None:
        raise SourceError(texts.NO_PICTURE.format(name=path.name))
    seconds = (clip.seconds or 0.0) * MOMENT
    return Source(path, frame(clip, seconds, cancel=cancel), clip, seconds, note)
