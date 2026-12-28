"""Pictures put into the shape of the video. The page shows and the video gets the very same picture from ``compose``.

Uses only Qt's picture classes, which need no window and work on any thread.
"""
from __future__ import annotations

import io
import threading
from collections import OrderedDict

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRect, QSize, Qt
from PySide6.QtGui import QColor, QColorSpace, QImage, QImageReader, QPainter

from core.errors import MediaError, any_file_problem

from . import texts
from .logic import BLUR, FILL, Look, Source
from .sound import cover_bytes

KINDS = frozenset(('.png', '.jpg', '.jpeg', '.webp', '.heic', '.heif', '.avif'))
_ENOUGH = 1920                  # the shorter side of a picture never needs more
_MOST_MEMORY = 1024             # MB one picture may take while it is read
_KEPT = 4                       # pictures remembered as they were read
_BLUR = 40                      # the copy behind is made this many times smaller, then large again in soft steps
_SMOOTH = Qt.TransformationMode.SmoothTransformation


class Shelf:
    """Pictures as they were read, the newest few, so that another shape or colour does not read them again."""

    def __init__(self):
        self._lock = threading.Lock()
        self._read: OrderedDict = OrderedDict()

    def get(self, picture: Source, cancel=None) -> QImage:
        try:
            stat = picture.path.stat()
        except OSError as error:
            raise any_file_problem(error) from error
        key = picture, stat.st_mtime_ns, stat.st_size
        with self._lock:
            if key in self._read:
                self._read.move_to_end(key)
                return self._read[key]
        image = load(picture, cancel)
        with self._lock:
            self._read[key] = image
            while len(self._read) > _KEPT:
                self._read.popitem(last=False)
        return image


def load(picture: Source, cancel=None) -> QImage:
    """The picture upright and in the usual colours (sRGB). MediaError in plain words when it cannot be read."""
    if picture.cover is not None:
        image = _decode(cover_bytes(picture, cancel=cancel))
        if image is None:
            image = _decode(cover_bytes(picture, as_png=True, cancel=cancel))
        if image is None:
            raise MediaError(texts.COVER_BROKEN)
        return image
    try:
        data = picture.path.read_bytes()
    except OSError as error:
        raise any_file_problem(error) from error
    image = _photo(data) if data[4:8] == b'ftyp' else None if _cut_off(data) else _decode(data)
    if image is None:
        raise MediaError(texts.PICTURE_BROKEN.format(name=picture.path.name))
    return image


def _cut_off(data: bytes) -> bool:
    """A JPEG that ends before its picture does. Qt would fill the rest with grey and say nothing."""
    return data[:2] == b'\xff\xd8' and data.rfind(b'\xff\xd9') < data.rfind(b'\xff\xda')


def _decode(data: bytes) -> QImage | None:
    QImageReader.setAllocationLimit(_MOST_MEMORY)
    store = QByteArray(data)
    buffer = QBuffer(store)
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer)
    reader.setDecideFormatFromContent(True)
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and min(size.width(), size.height()) > _ENOUGH:
        reader.setScaledSize(size.scaled(_ENOUGH, _ENOUGH, Qt.AspectRatioMode.KeepAspectRatioByExpanding))
    image = reader.read()
    return None if image.isNull() else _usual(image)


def _photo(data: bytes) -> QImage | None:
    """An HEIC or AVIF, as phones take them: Qt reads neither."""
    from PIL import Image, ImageOps
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except ImportError:             # HEIC photos are then refused in words like any unreadable file
        pass
    try:
        with Image.open(io.BytesIO(data)) as opened:
            picture = ImageOps.exif_transpose(opened)
            picture.load()
        profile = picture.info.get('icc_profile')
        shorter = min(picture.size)
        if shorter > _ENOUGH:
            picture = picture.resize([max(1, round(side * _ENOUGH / shorter)) for side in picture.size], Image.Resampling.LANCZOS)
        picture = picture.convert('RGBA')
    except (OSError, ValueError, SyntaxError, RuntimeError, EOFError, MemoryError, Image.DecompressionBombError):
        return None
    image = QImage(picture.tobytes(), *picture.size, 4 * picture.width, QImage.Format.Format_RGBA8888).copy()
    if profile:
        image.setColorSpace(QColorSpace.fromIccProfile(profile))
    return _usual(image)


def _usual(image: QImage) -> QImage:
    """In the usual colours and the form everything here works with."""
    space = image.colorSpace()
    usual = QColorSpace(QColorSpace.NamedColorSpace.SRgb)
    if space.isValid() and space != usual:
        changed = image.convertedToColorSpace(usual, QImage.Format.Format_ARGB32)
        image = image if changed.isNull() else changed
    image = image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    image.setColorSpace(QColorSpace())
    return image


def compose(image: QImage, look: Look) -> QImage:
    """One picture of the video, in its full size."""
    size = QSize(*look.size)
    frame = QImage(size, QImage.Format.Format_RGB32)
    frame.fill(QColor(look.colour) if look.fit not in (BLUR, FILL) else QColor('black'))
    painter = QPainter(frame)
    fitted = image.size().scaled(size, Qt.AspectRatioMode.KeepAspectRatio)
    fitted = QSize(max(1, fitted.width()), max(1, fitted.height()))
    covers = size.width() - fitted.width() < 2 and size.height() - fitted.height() < 2
    if look.fit == FILL or covers:
        painter.drawImage(0, 0, _filled(image, size))
    else:
        if look.fit == BLUR:
            painter.drawImage(0, 0, _blurred(image, size))
        painter.drawImage((size.width() - fitted.width()) // 2, (size.height() - fitted.height()) // 2,
                          image.scaled(fitted, Qt.AspectRatioMode.IgnoreAspectRatio, _SMOOTH))
    painter.end()
    return frame


def _filled(image: QImage, size: QSize) -> QImage:
    """The middle of the picture, as large as the shape."""
    part = size.scaled(image.size(), Qt.AspectRatioMode.KeepAspectRatio)
    part = QSize(max(1, part.width()), max(1, part.height()))
    middle = QRect((image.width() - part.width()) // 2, (image.height() - part.height()) // 2, part.width(), part.height())
    return image.copy(middle).scaled(size, Qt.AspectRatioMode.IgnoreAspectRatio, _SMOOTH)


def _blurred(image: QImage, size: QSize) -> QImage:
    small = QSize(max(2, size.width() // _BLUR), max(2, size.height() // _BLUR))
    copy = _filled(image, small).convertToFormat(QImage.Format.Format_RGBA64_Premultiplied)     # finer steps: no bands
    while copy.width() * 2 < size.width():
        copy = copy.scaled(copy.size() * 2, Qt.AspectRatioMode.IgnoreAspectRatio, _SMOOTH)
    return copy.scaled(size, Qt.AspectRatioMode.IgnoreAspectRatio, _SMOOTH)


def png(frame: QImage) -> bytes:
    """Without loss, packed lightly: it lives only until the video is made."""
    store = QByteArray()
    buffer = QBuffer(store)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    frame.save(buffer, 'PNG', 80)
    return bytes(store.data())
