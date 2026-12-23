"""Pictures: what they tell, and a copy without it. No Qt.

Nothing is encoded again: the blocks that hold details are cut out of the file (JPG, PNG, WebP, GIF) or blanked where
they lie (HEIC, AVIF). The camera's turn and the colour profile stay, or the picture would look different.
"""
from __future__ import annotations

import io
import re
import struct
from pathlib import Path

from PIL import Image

from . import texts
from .findings import Finding, PrivateError, add

SUFFIXES = {'.jpg': 'jpeg', '.jpeg': 'jpeg', '.png': 'png', '.webp': 'webp', '.gif': 'gif', '.heic': 'heif',
            '.heif': 'heif', '.avif': 'heif', '.bmp': 'bmp'}
ORIENTATION = 274
_OPENING = (OSError, ValueError, SyntaxError, RuntimeError, EOFError, KeyError, IndexError, struct.error, MemoryError,
            Image.DecompressionBombError)
PNG_HEAD = b'\x89PNG\r\n\x1a\n'
PNG_KEPT = {b'IHDR', b'PLTE', b'IDAT', b'IEND', b'tRNS', b'gAMA', b'cHRM', b'sRGB', b'iCCP', b'sBIT', b'bKGD', b'pHYs',
            b'cICP', b'mDCv', b'cLLi', b'acTL', b'fcTL', b'fdAT'}
WEBP_KEPT = {b'VP8 ', b'VP8L', b'VP8X', b'ALPH', b'ANIM', b'ANMF', b'ICCP'}


def _orientation_exif(turn: int) -> bytes:
    """A block with the camera's turn and nothing else (without the "Exif" head)."""
    return b'MM\x00*\x00\x00\x00\x08\x00\x01\x01\x12\x00\x03\x00\x00\x00\x01' + struct.pack('>H', turn) + b'\x00' * 6


# ----- cutting: each returns (the clean file, the names of what was cut) -----
def _jpeg(data: bytes, turn: int) -> tuple[bytes, list]:
    if data[:2] != b'\xff\xd8':
        raise ValueError('not a JPEG')
    out, cut, place = [b'\xff\xd8'], [], 2
    exif = _orientation_exif(turn)
    wanted = turn in range(2, 9)
    while True:
        if data[place] != 0xFF:
            raise ValueError('broken JPEG')
        while data[place + 1] == 0xFF:
            place += 1
        marker = data[place + 1]
        if marker == 0xD9:
            out.append(b'\xff\xd9')
            if data[place + 2:].strip(b'\x00'):
                cut.append('after')
            break
        if marker == 0x01 or 0xD0 <= marker <= 0xD7:
            out.append(data[place:place + 2])
            place += 2
            continue
        length = struct.unpack('>H', data[place + 2:place + 4])[0]
        segment, body = data[place:place + 2 + length], data[place + 4:place + 2 + length]
        if len(segment) != 2 + length:
            raise ValueError('cut off')
        place += 2 + length
        if marker == 0xE0 and body.startswith(b'JFIF\x00'):
            if len(body) > 14:
                cut.append('preview')
                segment = b'\xff\xe0\x00\x10' + body[:12] + b'\x00\x00'
            out.append(segment)
        elif marker == 0xE2 and body.startswith(b'ICC_PROFILE\x00') or marker == 0xEE and body.startswith(b'Adobe'):
            out.append(segment)
        elif 0xE0 <= marker <= 0xEF or marker == 0xFE:
            if marker == 0xE1 and body.startswith(b'Exif\x00'):
                if wanted and body[6:] == exif:
                    continue                            # our own, put back below
                cut.append('exif')
            elif marker == 0xE1:
                cut.append('xmp')
            elif marker == 0xED:
                cut.append('iptc')
            elif marker == 0xFE:
                cut.append('comment')
            elif marker == 0xE2 and body.startswith(b'MPF\x00'):
                cut.append('after')
            else:
                cut.append('unknown')
        else:
            out.append(segment)
            if marker == 0xDA:                          # the picture itself, up to the next marker
                end = place
                while True:
                    end = data.index(b'\xff', end)
                    if data[end + 1] != 0x00 and not 0xD0 <= data[end + 1] <= 0xD7 and data[end + 1] != 0xFF:
                        break
                    end += 1
                out.append(data[place:end])
                place = end
    if wanted:
        block = b'Exif\x00\x00' + exif
        at = 2 if len(out) > 1 and out[1][:2] == b'\xff\xe0' else 1
        out.insert(at, b'\xff\xe1' + struct.pack('>H', len(block) + 2) + block)
    return b''.join(out), cut


def _png(data: bytes, turn: int) -> tuple[bytes, list]:
    if data[:8] != PNG_HEAD:
        raise ValueError('not a PNG')
    out, cut, place = [PNG_HEAD], [], 8
    wanted = turn in range(2, 9)
    exif = _orientation_exif(turn)

    def chunk(kind: bytes, body: bytes) -> bytes:
        import zlib
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    while True:
        length = struct.unpack('>I', data[place:place + 4])[0]
        kind = data[place + 4:place + 8]
        whole = data[place:place + 12 + length]
        if len(whole) != 12 + length:
            raise ValueError('cut off')
        place += 12 + length
        if kind == b'IHDR':
            out.append(whole)
            if wanted:
                out.append(chunk(b'eXIf', exif))
        elif kind in PNG_KEPT:
            out.append(whole)
        elif kind == b'eXIf':
            if not (wanted and whole[8:-4] == exif):
                cut.append('exif')
        elif kind in (b'tEXt', b'zTXt', b'iTXt'):
            cut.append('xmp' if whole[8:].startswith(b'XML:com.adobe.xmp') else 'comment')
        elif kind == b'tIME':
            cut.append('time')
        else:
            cut.append('unknown')
        if kind == b'IEND':
            break
    if data[place:].strip(b'\x00'):
        cut.append('after')
    return b''.join(out), cut


def _webp(data: bytes, turn: int) -> tuple[bytes, list]:
    if data[:4] != b'RIFF' or data[8:12] != b'WEBP':
        raise ValueError('not a WebP')
    end = 8 + struct.unpack('<I', data[4:8])[0]
    chunks, cut, place = [], [], 12
    wanted = turn in range(2, 9)
    exif = _orientation_exif(turn)
    while place + 8 <= end:
        kind, length = data[place:place + 4], struct.unpack('<I', data[place + 4:place + 8])[0]
        body = data[place + 8:place + 8 + length]
        if len(body) != length:
            raise ValueError('cut off')
        place += 8 + length + (length & 1)
        if kind in WEBP_KEPT:
            chunks.append((kind, body))
        elif kind == b'EXIF':
            if not (wanted and body.removeprefix(b'Exif\x00\x00') == exif):
                cut.append('exif')
        elif kind == b'XMP ':
            cut.append('xmp')
        else:
            cut.append('unknown')
    if data[end:].strip(b'\x00'):
        cut.append('after')
    out = []
    for kind, body in chunks:
        if kind == b'VP8X':
            flags = body[0] & ~0x0C | (0x08 if wanted else 0)
            body = bytes([flags]) + body[1:]
        out.append((kind, body))
    if wanted:
        out.append((b'EXIF', exif))
    whole = b''.join(kind + struct.pack('<I', len(body)) + body + b'\x00' * (len(body) & 1) for kind, body in out)
    return b'RIFF' + struct.pack('<I', len(whole) + 4) + b'WEBP' + whole, cut


def _gif(data: bytes, _turn: int) -> tuple[bytes, list]:
    if data[:6] not in (b'GIF87a', b'GIF89a'):
        raise ValueError('not a GIF')

    def table(flags: int) -> int:
        return 3 * 2 ** ((flags & 7) + 1) if flags & 0x80 else 0

    def blocks(start: int) -> int:                      # past the chain of sub-blocks
        while data[start]:
            start += data[start] + 1
        return start + 1
    place = 13 + table(data[10])
    out, cut = [data[:place]], []
    while True:
        lead = data[place]
        if lead == 0x3B:
            out.append(b';')
            if data[place + 1:].strip(b'\x00'):
                cut.append('after')
            return b''.join(out), cut
        if lead == 0x2C:
            end = blocks(place + 11 + table(data[place + 9]))
            out.append(data[place:end])
        elif lead == 0x21:
            label, end = data[place + 1], blocks(place + 2)
            whole = data[place:end]
            if label == 0xF9 or label == 0xFF and whole[3:14] in (b'NETSCAPE2.0', b'ANIMEXTS1.0'):
                out.append(whole)
            elif label == 0xFF and whole[3:14] == b'ICCRGBG1012':
                out.append(whole)
            else:
                cut.append('comment' if label == 0xFE else 'xmp' if whole[3:14] == b'XMP DataXMP' else 'unknown')
        else:
            raise ValueError('broken GIF')
        place = end


def _boxes(data, start: int, end: int):
    """(kind, start, where its content starts, end) of the boxes of an HEIC or AVIF file."""
    while start + 8 <= end:
        size, kind = struct.unpack('>I4s', data[start:start + 8])
        content = start + 8
        if size == 1:
            size, content = struct.unpack('>Q', data[content:content + 8])[0], content + 8
        elif size == 0:
            size = end - start
        if size < content - start or start + size > end:
            raise ValueError('broken box')
        yield bytes(kind), start, content, start + size
        start += size


def _number(data, place: int, width: int) -> tuple[int, int]:
    return int.from_bytes(data[place:place + width], 'big'), place + width


def _inside(data, content: int, end: int) -> dict:
    return {kind: (start, stop) for kind, _at, start, stop in _boxes(data, content + 4, end)}


def _items(data, inside: dict):
    """(number, content) of each item's entry in the list of items."""
    if b'iinf' not in inside:
        return
    start, stop = inside[b'iinf']
    place = start + (6 if data[start] == 0 else 8)
    for kind, _at, begin, _end in _boxes(data, place, stop):
        if kind == b'infe' and data[begin] >= 2:
            yield _number(data, begin + 4, 2 if data[begin] == 2 else 4)[0], begin


def _metadata_items(data, content: int, end: int) -> list[tuple[str, list]]:
    """(its kind, [(start, length)]) of each item of details in a ``meta`` box."""
    inside = _inside(data, content, end)
    items: dict[int, str] = {}
    for number, begin in _items(data, inside):
        place = _number(data, begin + 4, 2 if data[begin] == 2 else 4)[1]
        item_type = bytes(data[place + 2:place + 6])
        if item_type in (b'Exif', b'mime', b'uri '):
            items[number] = {b'Exif': 'exif', b'mime': 'xmp'}.get(item_type, 'unknown')
    if not items:
        return []
    return [(items[number], spots) for number, spots in _spots(data, inside, set(items))]


def _spots(data, inside: dict, wanted: set) -> list[tuple[int, list]]:
    """(number, [(start, length)]) of where the wanted items lie."""
    start, _stop = inside[b'iloc']
    version = data[start]
    sizes = data[start + 4], data[start + 5]
    offset_size, length_size, base_size = sizes[0] >> 4, sizes[0] & 15, sizes[1] >> 4
    index_size = sizes[1] & 15 if version else 0
    count, place = _number(data, start + 6, 2 if version < 2 else 4)
    found = []
    for _ in range(count):
        number, place = _number(data, place, 2 if version < 2 else 4)
        method = 0
        if version:
            method, place = _number(data, place, 2)
        _reference, place = _number(data, place, 2)
        base, place = _number(data, place, base_size)
        extents, place = _number(data, place, 2)
        spots = []
        for _extent in range(extents):
            _index, place = _number(data, place, index_size)
            offset, place = _number(data, place, offset_size)
            length, place = _number(data, place, length_size)
            spots.append((base + offset, length))
        if number in wanted:
            if method == 1:
                first = inside[b'idat'][0]
                spots = [(first + offset, length) for offset, length in spots]
            elif method:
                raise ValueError('details kept in a way that cannot be blanked')
            if any(length == 0 or offset + length > len(data) for offset, length in spots):
                raise ValueError('details of unknown length')
            found.append((number, spots))
    return found


def _blank_previews(data: bytes, out: bytearray, content: int, end: int) -> bool:
    """Small pictures of the picture (they may show what was cut off since): their bytes are blanked, they are marked
    hidden, and the link that calls them previews is undone. The box keeps its size, so nothing else moves."""
    inside = _inside(data, content, end)
    if b'iref' not in inside:
        return False
    start, stop = inside[b'iref']
    width = 2 if data[start] == 0 else 4
    links = []
    for kind, at, begin, _end in _boxes(data, start + 4, stop):
        source, place = _number(data, begin, width)
        count, place = _number(data, place, 2)
        targets = {_number(data, place + n * width, width)[0] for n in range(count)}
        links.append((kind, at, source, targets))
    previews = {source for kind, _at, source, _targets in links if kind == b'thmb'}
    if not previews:
        return False
    # with them, what belongs to nothing else: their see-through parts, and their tiles if they are made of tiles
    also = {source for kind, _at, source, targets in links if kind == b'auxl' and targets <= previews}
    tiles = {one for kind, _at, source, targets in links if kind == b'dimg' and source in previews for one in targets}
    tiles -= {one for kind, _at, source, targets in links if kind == b'dimg' and source not in previews
              for one in targets}
    gone = previews | also | tiles
    for _number_of, spots in _spots(data, inside, gone):
        for offset, length in spots:
            out[offset:offset + length] = bytes(length)
    for number, begin in _items(data, inside):
        if number in gone:
            out[begin + 3] |= 1                 # hidden: not a picture of its own
    for kind, at, _source, _targets in links:
        if kind == b'thmb':
            out[at + 4:at + 8] = b'free'
    return True


def _blank_exif(length: int) -> bytes:
    empty = b'\x00\x00\x00\x00MM\x00*\x00\x00\x00\x08\x00\x00\x00\x00\x00\x00'
    return (empty + bytes(length))[:length]


def _heif(data: bytes, _turn: int) -> tuple[bytes, list]:
    out, cut = bytearray(data), []

    def free(at: int, content: int, end: int, name: str):
        if out[content:end].strip(b'\x00'):
            cut.append(name)
        out[at + 4:at + 8] = b'free'
        out[content:end] = bytes(end - content)
    seen = set()
    for kind, at, content, end in _boxes(data, 0, len(data)):
        seen.add(kind)
        if kind == b'meta':
            if _blank_previews(data, out, content, end):
                cut.append('preview')
            for name, spots in _metadata_items(data, content, end):
                for offset, length in spots:
                    blank = _blank_exif(length) if name == 'exif' else b' ' * length
                    if data[offset:offset + length] != blank:
                        cut.append(name)
                        out[offset:offset + length] = blank
            for inner, inner_at, begin, stop in _boxes(data, content + 4, end):
                if inner in (b'udta', b'uuid'):
                    free(inner_at, begin, stop, 'unknown')
        elif kind == b'moov':
            for inner, inner_at, begin, stop in _boxes(data, content, end):
                if inner in (b'udta', b'uuid', b'meta'):
                    free(inner_at, begin, stop, 'unknown')
        elif kind not in (b'ftyp', b'mdat', b'free', b'skip'):
            free(at, content, end, 'xmp' if kind == b'uuid' else 'after')
    if b'ftyp' not in seen:
        raise ValueError('not an HEIC or AVIF file')
    return bytes(out), sorted(set(cut))


def _bmp(data: bytes, _turn: int) -> tuple[bytes, list]:
    if data[:2] != b'BM':
        raise ValueError('not a BMP')
    return data, []


CUTTERS = {'jpeg': _jpeg, 'png': _png, 'webp': _webp, 'gif': _gif, 'heif': _heif, 'bmp': _bmp}


# ----- reading -----
def _register_heif():
    try:
        import pillow_heif
    except ImportError:
        return
    pillow_heif.register_heif_opener()


def _degrees(values, ref) -> float:
    degrees, minutes, seconds = (float(value) for value in values)
    return (degrees + minutes / 60 + seconds / 3600) * (-1 if str(ref).upper() in ('S', 'W') else 1)


def _words(value) -> str:
    if isinstance(value, bytes):
        for head, coding in ((b'ASCII\x00\x00\x00', 'ascii'), (b'UNICODE\x00', 'utf-16')):
            if value.startswith(head):
                return value[8:].decode(coding, 'replace').strip('\x00 ')
        return value.decode('utf-8', 'replace').strip('\x00 ')
    return str(value).strip('\x00 ')


EXIF_FIELDS = {0x010F: 'device', 0x0110: 'device', 0xA433: 'device', 0xA434: 'device', 0x013C: 'device',
               0x0132: 'date', 0x9003: 'date', 0x9004: 'date',
               0x013B: 'name', 0x8298: 'name', 0xA430: 'name', 0x9C9D: 'name',
               0xA431: 'serial', 0xA435: 'serial', 0xA420: 'serial',
               0x010E: 'text', 0x9286: 'text', 0x9C9B: 'text', 0x9C9C: 'text', 0x9C9E: 'text', 0x9C9F: 'text',
               0x0131: 'program'}
UNTOLD = {ORIENTATION, 0x8769, 0x8825, 0x011A, 0x011B, 0x0128, 0x0213, 0xA000, 0xA001, 0xA002, 0xA003, 0x9000, 0x9101}


def _camera(picture, findings: list):
    exif = picture.getexif()
    main = dict(exif)
    main.update(exif.get_ifd(0x8769))
    settings = False
    for tag, value in main.items():
        if tag in EXIF_FIELDS:
            words = _words(value.decode('utf-16-le', 'replace') if 0x9C9B <= tag <= 0x9C9F and isinstance(value, bytes)
                           else value)
            add(findings, EXIF_FIELDS[tag], words, '' if EXIF_FIELDS[tag] == 'program' else words)
        elif tag not in UNTOLD:
            settings = True
    place = exif.get_ifd(0x8825)
    if place:
        try:
            add(findings, 'place', f'{_degrees(place[2], place[1]):.5f}, {_degrees(place[4], place[3]):.5f}')
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            add(findings, 'place', texts.IN_BLOCK)
    if settings:
        add(findings, 'other', texts.BLOCK_CAMERA)


def _told_by(picture, data: bytes, cut: list) -> list[Finding]:
    findings: list = []
    if 'exif' in cut:
        try:
            _camera(picture, findings)
        except Exception:                       # Pillow raises many kinds for odd camera data: it is cut all the same
            add(findings, 'other', texts.BLOCK_CAMERA)
        if not findings:
            add(findings, 'other', texts.BLOCK_CAMERA)
    if 'exif' in cut and data[:2] == b'\xff\xd8' and re.search(rb'\xff\xd8\xff', data[2:65_536 * 2]):
        add(findings, 'picture', texts.PREVIEW_PICTURE)
    if 'preview' in cut:
        add(findings, 'picture', texts.PREVIEW_PICTURE)
    if 'xmp' in cut:
        have = {one.kind for one in findings}
        if 'place' not in have and re.search(rb'GPSLatitude|GPSLongitude', data):
            add(findings, 'place', texts.IN_BLOCK)
        if 'name' not in have and re.search(rb'<dc:creator|photoshop:AuthorsPosition|<Iptc4xmpExt:PersonInImage', data):
            add(findings, 'name', texts.IN_BLOCK)
        add(findings, 'other', texts.BLOCK_DETAILS)
    for key, value in (getattr(picture, 'text', None) or {}).items():
        if 'comment' in cut and not str(key).startswith('XML:'):
            add(findings, 'text', f'{key}: {value}', str(value))
    comment = picture.info.get('comment')
    if 'comment' in cut and comment and not getattr(picture, 'text', None):
        add(findings, 'text', _words(comment), _words(comment))
    if 'comment' in cut and not any(one.kind == 'text' for one in findings):
        add(findings, 'text', texts.IN_BLOCK)
    if 'time' in cut:
        add(findings, 'date', texts.IN_BLOCK)
    for name, kind, says in (('iptc', 'other', texts.BLOCK_PRESS), ('after', 'picture', texts.EXTRA_PICTURES),
                             ('unknown', 'other', texts.BLOCK_UNKNOWN)):
        if name in cut:
            add(findings, kind, says)
    return findings


def kind_of(path: Path) -> str:
    return SUFFIXES.get(path.suffix.lower(), '')


def clean(path: Path) -> tuple[bytes, bytes, list[Finding]]:
    """(the file, the file without its details, what it told)."""
    _register_heif()
    kind = kind_of(path)
    if not kind:
        raise PrivateError(f'{texts.CANNOT_KIND} {texts.CANNOT_PICTURE}')
    try:
        data = path.read_bytes()
        with Image.open(io.BytesIO(data)) as picture:
            turn = picture.getexif().get(ORIENTATION, 1) if kind != 'heif' else 1
            cleaned, cut = CUTTERS[kind](data, turn if isinstance(turn, int) else 1)
            findings = _told_by(picture, data, cut) if cut else []
    except _OPENING:
        raise PrivateError(texts.NOT_READABLE.format(name=path.name)) from None
    return data, cleaned, findings


def pixels(data: bytes) -> list:
    """Every frame as it is stored, to compare a copy with its original."""
    _register_heif()
    frames = []
    with Image.open(io.BytesIO(data)) as picture:
        for number in range(getattr(picture, 'n_frames', 1)):
            picture.seek(number)
            picture.load()
            frames.append((picture.mode, picture.size, picture.tobytes(), picture.getexif().get(ORIENTATION, 1),
                           picture.info.get('icc_profile')))
    return frames
