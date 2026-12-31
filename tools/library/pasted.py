"""A picture that was copied or dragged, for a cover: from a web page, a picture program or a file. Nothing is fetched from the web: an
address alone is no picture. ``take`` is quick and for the window; ``cover`` reads and is for a background thread."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QMimeData
from PySide6.QtGui import QImage, QPixmap

from core import media, tags
from core.errors import MultitoolError
from core.tags import texts as tag_texts

PHOTO_SIDE = 1400           # px: a copied picture larger than this becomes a JPG (as a PNG it would be many MB)
KINDS = ('.jpg', '.jpeg', '.png', '.webp', '.heic', '.heif', '.avif', '.bmp', '.gif', '.tif', '.tiff')


def _file(mime: QMimeData) -> Path | None:
    files = [Path(url.toLocalFile()) for url in mime.urls() if url.isLocalFile()]
    return files[0] if len(files) == 1 and (files[0].suffix.lower() in KINDS or media.kind_of(files[0]) == 'image') else None


def holds_picture(mime: QMimeData | None) -> bool:
    return mime is not None and (_file(mime) is not None or not any(url.isLocalFile() for url in mime.urls()) and mime.hasImage())


def take(mime: QMimeData | None) -> Path | bytes | QImage | None:
    """The picture as it can be had without reading a file; None when there is none."""
    if not holds_picture(mime):
        return None
    if (path := _file(mime)) is not None:
        return path
    for kind, start in (('image/jpeg', b'\xff\xd8\xff'), ('image/png', b'\x89PNG\r\n')):        # as it was, where the program gives it so
        data = mime.data(kind).data() if mime.hasFormat(kind) else b''
        if data.startswith(start):
            return bytes(data)
    image = mime.imageData()
    image = image.toImage() if isinstance(image, QPixmap) else image
    return image.copy() if isinstance(image, QImage) and not image.isNull() else None


def cover(source: Path | bytes | QImage) -> tags.Cover:
    """As a cover (``core.tags``); BadDetail or OSError when it cannot be read."""
    if isinstance(source, bytes):
        return tags.cover_of(source)
    if not isinstance(source, QImage):
        return tags.read_cover(source)
    photo = max(source.width(), source.height()) > PHOTO_SIDE and not source.hasAlphaChannel()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not (source.save(buffer, 'JPEG', 95) if photo else source.save(buffer, 'PNG')):
        raise MultitoolError(tag_texts.COVER_NOT_PICTURE)
    return tags.cover_of(bytes(buffer.data().data()))
