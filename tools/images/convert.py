"""Converting one picture. No Qt. The original is only read; the new file is read back before it is saved.

The picture is always turned as its camera says, and its camera details (EXIF) and colour profile are handed to the new
file explicitly.
"""
from __future__ import annotations

import io
import math
import re
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageCms, ImageOps

from core import heic, media
from core.errors import MultitoolError, any_file_problem

from . import colours, shapes, texts

FOLDER = 'Images'               # the page's folder in the output folder (tool.py says the same)
FORMATS = {'jpg': ('.jpg', 'JPEG'), 'png': ('.png', 'PNG'), 'webp': ('.webp', 'WEBP'), 'avif': ('.avif', 'AVIF'),
           'heic': ('.heic', 'HEIF')}
LEVELS = ('small', 'good', 'high')
QUALITY = {'jpg': {'small': 60, 'good': 80, 'high': 92}, 'webp': {'small': 60, 'good': 80, 'high': 92},
           'avif': {'small': 45, 'good': 65, 'high': 85}, 'heic': {'small': 45, 'good': 65, 'high': 85}}
ALPHA_FORMATS = ('png', 'webp', 'avif', 'heic')
LOWEST = 20                     # quality: under this the picture is made smaller instead
SHRUNK_QUALITY = 60
SMALLEST_SIDE = 16              # px
EXIF_HEAD = b'Exif\x00\x00'
MADE_FOR_HDR = 'made for HDR'   # among what is known about a loaded picture
# TIFF tags that describe how the old file stores its pixels, and the turn that is already applied
STRUCTURE = (254, 255, 256, 257, 258, 259, 262, 266, 273, 274, 277, 278, 279, 284, 317, 320, 322, 323, 324, 325, 330,
             338, 339, 347, 512, 513, 514, 529, 530, 531, 532, 700, 34675)


class ImageError(MultitoolError):
    names_files = True


@dataclass(frozen=True)
class Options:
    format: str
    level: str = 'good'
    side: int = 0               # px: the longest side at most; 0 keeps it
    limit: int = 0              # bytes the file may have; 0 for no limit
    shape: str = ''             # a key of shapes.SHAPES the picture is cut to; '' keeps its own
    place: float = shapes.MIDDLE     # which part stays (shapes.part)


@dataclass(frozen=True)
class Info:
    width: int                  # as shown, so after the camera's turn
    height: int
    size: int                   # bytes
    see_through: bool           # it has a channel that can be see-through


@dataclass(frozen=True)
class Result:
    path: Path
    width: int
    height: int
    size: int
    notes: tuple = ()           # keys of texts.NOTES


def register_heif():
    try:
        import pillow_heif
    except ImportError:         # HEIC files are then refused in words
        return
    pillow_heif.register_heif_opener()


def _opening_problem(path: Path, error: BaseException) -> MultitoolError:
    if missing := media.gone(path):
        return missing
    big = isinstance(error, (MemoryError, Image.DecompressionBombError))
    return ImageError((texts.TOO_BIG if big else texts.NOT_READABLE).format(name=path.name))


_OPENING = (OSError, ValueError, SyntaxError, RuntimeError, EOFError, MemoryError, Image.DecompressionBombError)


def info(path: Path) -> Info:
    """What the list shows; only the file's head is read."""
    register_heif()
    try:
        size = path.stat().st_size
        with Image.open(path) as opened:
            width, height = opened.size
            if opened.getexif().get(274) in (5, 6, 7, 8):
                width, height = height, width
            see_through = 'A' in opened.getbands() or 'transparency' in opened.info
    except _OPENING as error:
        raise _opening_problem(path, error) from None
    return Info(width, height, size, see_through)


def _details(picture: Image.Image, opened: Image.Image) -> tuple[bytes | None, bool]:
    """(the camera details to hand over, whether some were there but cannot be carried). ``picture`` is the turned one;
    ``opened`` the file, still open: a TIFF keeps its details among its own tags, which only it can read."""
    data = picture.info.get('exif')
    try:
        if not data:
            exif = opened.getexif()
            for tag in STRUCTURE:
                if tag in exif:
                    del exif[tag]
            if not len(exif):
                return None, False
            data = exif.tobytes()
    except Exception:                       # Pillow raises many kinds for odd camera data
        return None, True
    if data[:2] in (b'II', b'MM'):
        data = EXIF_HEAD + data
    return data, False


def load(path: Path) -> tuple[Image.Image, int, bytes | None, bool]:
    """The picture turned upright, how many frames the file has, its camera details, and whether some were lost."""
    register_heif()
    try:
        with Image.open(path) as opened:
            # a JPG with several pictures is a phone's photo with extra data behind it, not one that moves
            frames = 1 if opened.format == 'MPO' else getattr(opened, 'n_frames', 1)
            picture = ImageOps.exif_transpose(opened)
            picture.load()
            if not picture.info.get('icc_profile'):
                picture.info['icc_profile'], picture.info[MADE_FOR_HDR] = colours.stated(path)
            details, lost = _details(picture, opened)
    except _OPENING as error:
        raise _opening_problem(path, error) from None
    return picture, frames, details, lost


_FOR_HDR = re.compile(rb'hdrgm|hdrgainmap|urn:iso:std:iso:ts:21496', re.IGNORECASE)


def has_extra_brightness(path: Path) -> bool:
    """A JPG, HEIC or AVIF with the second picture that makes it brighter on HDR screens. The converted one looks as on any other
    screen."""
    try:
        data = path.read_bytes()
    except OSError:
        return False
    if data[4:8] == b'ftyp':
        return _FOR_HDR.search(data) is not None or b'tmap' in _lists(data)
    return data[:2] == b'\xff\xd8' and _FOR_HDR.search(data) is not None


def _lists(data: bytes) -> bytes:
    """The parts of an HEIC or AVIF that say what is in it (not the pictures, where any four letters can come up)."""
    found, at = b'', 0
    while at + 8 <= len(data):
        size, kind = int.from_bytes(data[at:at + 4], 'big'), data[at + 4:at + 8]
        if size == 1:                           # a long one: its length follows
            size = int.from_bytes(data[at + 8:at + 16], 'big')
        size = size if size >= 8 else len(data) - at
        if kind in (b'ftyp', b'meta'):
            found += data[at:at + size]
        at += size
    return found


def _to_srgb(picture: Image.Image, profile: bytes | None, mode: str) -> Image.Image:
    if profile:
        try:
            return ImageCms.profileToProfile(picture, ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                                             ImageCms.createProfile('sRGB'), outputMode=mode)
        except (ImageCms.PyCMSError, OSError, ValueError):
            pass
    return picture.convert(mode)


def prepare(picture: Image.Image, format_: str) -> tuple[Image.Image, bytes | None, list]:
    """(the pixels in a mode the format takes, the colour profile that still fits them, notes)."""
    profile = picture.info.get('icc_profile')
    notes: list = ['hdr_colours'] if picture.info.get(MADE_FOR_HDR) else []
    if picture.mode.startswith(('I', 'F')):                     # deep greys
        deep = picture.convert('F')
        if picture.mode.startswith('I;16') or deep.getextrema()[1] > 255:
            deep = deep.point(lambda value: value * (1 / 256))
        picture = deep.convert('L')
    see_through = 'A' in picture.getbands() or 'transparency' in picture.info
    if picture.mode == 'CMYK':
        picture, profile = _to_srgb(picture, profile, 'RGB'), None
    elif see_through:
        picture = picture.convert('LA' if picture.mode in ('1', 'L', 'LA') else 'RGBA')
        if picture.getchannel('A').getextrema()[0] == 255:      # nothing is see-through after all
            picture = picture.convert(picture.mode[:-1])
    elif picture.mode == '1':
        picture = picture.convert('L')
    elif picture.mode not in ('L', 'RGB'):
        picture = picture.convert('RGB')
    alpha = 'A' in picture.getbands()
    if alpha and format_ not in ALPHA_FORMATS:
        flat = Image.new(picture.mode[:-1], picture.size, 'white')
        flat.paste(picture.convert(picture.mode[:-1]), mask=picture.getchannel('A'))
        picture, alpha = flat, False
        notes.append('flattened')
    if picture.mode in ('L', 'LA') and format_ not in ('jpg', 'png'):       # these formats store colour only
        see = picture.getchannel('A') if alpha else None
        picture = _to_srgb(picture.convert('L'), profile, 'RGB')
        profile = None
        if see is not None:
            picture.putalpha(see)
    return picture, profile, notes


def preview(path: Path, side: int) -> Image.Image:
    """A small copy for the screen, upright and in the usual colours."""
    picture = load(path)[0]
    try:
        if picture.mode in ('RGB', 'RGBA', 'L'):            # the others are made plain first
            picture = _shrink(picture, side)
        picture, still, _notes = prepare(picture, 'png')
        picture = _shrink(picture, side)
        if not still:
            return picture
        see = picture.getchannel('A') if 'A' in picture.getbands() else None
        shown = _to_srgb(picture.convert('L' if picture.mode in ('L', 'LA') else 'RGB'), still, 'RGB')
    except MemoryError:
        raise ImageError(texts.TOO_BIG.format(name=path.name)) from None
    except (OSError, ValueError, RuntimeError):
        raise ImageError(texts.NOT_READABLE.format(name=path.name)) from None
    if see is not None:
        shown.putalpha(see)
    return shown


def _shrink(picture: Image.Image, side: int) -> Image.Image:
    longest = max(picture.size)
    if not side or longest <= side:
        return picture
    size = tuple(max(1, round(value * side / longest)) for value in picture.size)
    return picture.resize(size, Image.Resampling.LANCZOS)


def encode(picture: Image.Image, format_: str, quality: int, profile, details, check=lambda: None) -> bytes:
    picture = picture.copy()
    picture.info = {}                   # nothing travels but what is handed over here
    if format_ == 'heic':
        return heic.save(picture, quality, profile, details, check)
    extra = {}
    if profile:
        extra['icc_profile'] = profile
    if details:
        extra['exif'] = details
    if format_ == 'jpg':
        extra.update(quality=quality, optimize=True, subsampling=0 if quality >= 90 else 2)
    elif format_ == 'webp':
        extra.update(quality=quality, method=4)
    elif format_ == 'avif':
        extra.update(quality=quality, speed=6)
    out = io.BytesIO()
    picture.save(out, FORMATS[format_][1], **extra)
    return out.getvalue()


def _fitted(picture, options: Options, profile, details, notes: list, check, name: str) -> tuple[bytes, Image.Image]:
    lossy = options.format != 'png'
    quality = QUALITY[options.format][options.level] if lossy else 0
    data = encode(picture, options.format, quality, profile, details, check)
    if not options.limit or len(data) <= options.limit:
        return data, picture
    if lossy:
        check()
        low = encode(picture, options.format, LOWEST, profile, details, check)
        if len(low) <= options.limit:                       # the best quality that fits
            least, most, best = LOWEST, quality, low
            while most - least > 3:
                check()
                middle = (least + most) // 2
                tried = encode(picture, options.format, middle, profile, details, check)
                if len(tried) <= options.limit:
                    least, best = middle, tried
                else:
                    most = middle
            notes.append('lower_quality')
            return best, picture
        quality = min(quality, SHRUNK_QUALITY)
        data = encode(picture, options.format, quality, profile, details, check)
    small = picture
    while len(data) > options.limit:
        check()
        if max(small.size) <= SMALLEST_SIDE:
            raise ImageError(texts.CANNOT_FIT.format(name=name))
        side = int(max(small.size) * min(0.9, math.sqrt(options.limit / len(data)) * 0.95))
        small = _shrink(picture, max(SMALLEST_SIDE, side))
        data = encode(small, options.format, quality, profile, details, check)
    notes.append('shrunk')
    return data, small


def name_of(source: Path, options: Options) -> str:
    return f'{source.stem}{FORMATS[options.format][0]}'


def convert(guard, source: Path, options: Options, check=lambda: None, turn=nullcontext()) -> Result:
    """``turn``: held while the file gets its name, so equal names are given in the order of the list."""
    picture, frames, details, lost = load(source)
    check()
    try:
        kept = shapes.part(picture.size, options.shape, options.place)
        if kept is not None:
            picture = picture.crop(kept)
            try:
                details = shapes.without_preview(details)
            except Exception:               # Pillow raises many kinds for odd camera data
                details, lost = None, True
        picture, profile, notes = prepare(picture, options.format)
        picture = _shrink(picture, options.side)
        if frames > 1:
            notes.append('first_frame')
        elif has_extra_brightness(source):
            notes.append('no_hdr')
        try:
            data, made = _fitted(picture, options, profile, details, notes, check, source.name)
        except ValueError:                  # camera details too large for the format, or broken
            if not details:
                raise
            data, made = _fitted(picture, options, profile, None, notes, check, source.name)
            lost = True
        with Image.open(io.BytesIO(data)) as back:          # read back before it is saved
            back.load()
            if back.size != made.size:
                raise ImageError(texts.NOT_WRITTEN.format(name=source.name))
    except MemoryError:
        raise ImageError(texts.TOO_BIG.format(name=source.name)) from None
    except (OSError, ValueError, RuntimeError, KeyError):
        raise ImageError(texts.NOT_WRITTEN.format(name=source.name)) from None
    if lost:
        notes.append('no_details')
    if kept is not None and 'shrunk' not in notes:      # (that one says the size already)
        notes.insert(0, 'cut')
    check()
    try:
        guard.check_room(len(data))
        with guard.workspace(FOLDER) as temp:
            made_file = temp / f'picture{FORMATS[options.format][0]}'
            made_file.write_bytes(data)
            with turn:
                path = guard.finalize(made_file, guard.folder(FOLDER), name_of(source, options), source=source, kind='image')
    except OSError as error:
        raise any_file_problem(error) from None
    return Result(path, made.width, made.height, len(data), tuple(notes))
