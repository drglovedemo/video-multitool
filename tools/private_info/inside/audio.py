"""MP3, AAC and FLAC: tags, then frames of sound to the very end; anything else is listed. No Qt."""
from __future__ import annotations

from .. import texts
from .id3 import id3_length, id3v2, tail
from .notes import Notes, name_of, words, zeros

# MPEG audio: bit rates in kbit/s by (version 1?, layer), and sample rates by version
_RATES = {(True, 1): (32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448),
          (True, 2): (32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384),
          (True, 3): (32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320),
          (False, 1): (32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256),
          (False, 2): (8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)}
_RATES[(False, 3)] = _RATES[(False, 2)]
_SPEEDS = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}


def _mpeg(head: bytes) -> int:
    """The length of the MPEG audio frame that starts with these four bytes, or 0."""
    if len(head) < 4 or head[0] != 0xFF or head[1] & 0xE0 != 0xE0:
        return 0
    version, layer = head[1] >> 3 & 3, 4 - (head[1] >> 1 & 3)
    rate, speed, pad = head[2] >> 4, head[2] >> 2 & 3, head[2] >> 1 & 1
    if version == 1 or layer == 4 or rate in (0, 15) or speed == 3:
        return 0
    bits, hertz = _RATES[(version == 3, layer)][rate - 1] * 1000, _SPEEDS[version][speed]
    if layer == 1:
        return (12 * bits // hertz + pad) * 4
    return (144 if layer == 2 or version == 3 else 72) * bits // hertz + pad


def _adts(head: bytes) -> int:
    if len(head) < 6 or head[0] != 0xFF or head[1] & 0xF6 != 0xF0:
        return 0
    length = (head[3] & 3) << 11 | head[4] << 3 | head[5] >> 5
    return length if length >= 7 else 0


def _frames(data, start: int, end: int, length_of, notes: Notes):
    place = start
    while place < end:
        length = length_of(bytes(data[place:place + 7]))
        if not length:
            break
        notes.step()
        place += length                     # the last frame may be cut off
    if not zeros(data, min(place, end), end):
        notes.unread('')


def _crc(data: bytes, width: int, poly: int) -> int:
    top, mask, value = 1 << width - 1, (1 << width) - 1, 0
    table = []
    for byte in range(256):
        step = byte << width - 8
        for _bit in range(8):
            step = (step << 1 ^ poly if step & top else step << 1) & mask
        table.append(step)
    for byte in data:
        value = (value << 8 & mask) ^ table[value >> width - 8 ^ byte]
    return value


def _ends_with_a_frame(data, start: int, end: int, largest: int) -> bool:
    """Whether the last FLAC frame ends where the file does: each frame carries a sum over all of itself."""
    lowest = max(start, end - max(largest + 4096, 1 << 18))
    block = bytes(data[lowest:end])
    place, tried = len(block), 0
    while tried < 8:
        place = block.rfind(0xFF, 0, place)
        if place < 0:
            return False
        head = block[place:place + 17]
        if len(head) < 6 or head[1] & 0xFE != 0xF8 or not head[2] >> 4 or head[2] & 15 == 15:
            continue
        coded = 8 - (head[4] ^ 0xFF).bit_length()           # how long the number of the frame is
        length = 4 + max(1, coded) + {6: 1, 7: 2}.get(head[2] >> 4, 0) + {12: 1, 13: 2, 14: 2}.get(head[2] & 15, 0)
        if len(head) <= length or _crc(head[:length], 8, 0x07) != head[length]:
            continue
        tried += 1
        if not _crc(block[place:], 16, 0x8005):
            return True
    return False


def _flac_block(data, kind: int, content: int, size: int, notes: Notes):
    if kind == 1:
        if not zeros(data, content, content + size):
            notes.unread('FLAC/PADDING')
    elif kind == 4:
        comments(bytes(data[content:content + size]), notes, 'FLAC/VORBIS_COMMENT')
    elif kind == 6:
        notes.add('picture', texts.COVER)
    elif kind not in (0, 3):
        label = name_of(bytes(data[content:content + 4])) if kind == 2 else str(kind)
        notes.unread(f'FLAC/{label}')


def flac_in_mp4(data, start: int, end: int, notes: Notes):
    """The same blocks as at the beginning of a FLAC file, in the description of an MP4's sound track."""
    place = start
    while end - place >= 4:
        kind, size = data[place] & 0x7F, int.from_bytes(data[place + 1:place + 4], 'big')
        if size > end - place - 4:
            break
        _flac_block(data, kind, place + 4, size, notes)
        place += 4 + size
    if not zeros(data, place, end):
        notes.unread('FLAC')


def _flac(data, start: int, end: int, notes: Notes):
    place, largest, last = start + 4, 0, False
    while not last:
        if place + 4 > end:
            notes.unread('')
            return
        head = data[place]
        last, kind, size = bool(head & 0x80), head & 0x7F, int.from_bytes(data[place + 1:place + 4], 'big')
        content = place + 4
        if size > end - content:
            notes.unread('')
            return
        notes.step()
        if kind == 0 and size >= 10:
            largest = int.from_bytes(data[content + 7:content + 10], 'big')
        _flac_block(data, kind, content, size, notes)
        place = content + size
    if not zeros(data, place, end) and not _ends_with_a_frame(data, place, end, largest):
        notes.unread('')


def comments(raw: bytes, notes: Notes, where: str, spans: list | None = None) -> int:
    """A list of comments as FLAC and Ogg write it; returns where it ends. ``spans`` gets where private words stand."""
    spans = [] if spans is None else spans
    place = 4 + int.from_bytes(raw[:4], 'little')
    maker = words(raw[4:place])
    if maker and not maker.lower().startswith(('lavf', 'lavc', 'ffmpeg', 'xiph', 'libopus', 'reference lib')):
        notes.tag('encoder', maker)
        spans.append((4, place))
    count = int.from_bytes(raw[place:place + 4], 'little')
    place += 4
    for _ in range(min(count, 1000)):
        size = int.from_bytes(raw[place:place + 4], 'little')
        if place + 4 + size > len(raw):
            notes.unread(where)
            return len(raw)
        key, equals, value = raw[place + 4:place + 4 + min(size, 2000)].partition(b'=')
        if not equals and key.strip():                      # no name, just words
            notes.tag('comment', words(key))
            spans.append((place + 4, place + 4 + size))
        key = words(key[:80])
        if key.upper() != 'WAVEFORMATEXTENSIBLE_CHANNEL_MASK' and value.strip():
            if key.upper() in ('METADATA_BLOCK_PICTURE', 'COVERART'):
                notes.add('picture', texts.COVER)
            else:
                notes.tag(key, words(value))
            spans.append((place + 4 + min(size, 2000) - len(value), place + 4 + size))
        place += 4 + size
    return place


def walk(data, notes: Notes):
    start, end = 0, len(data)
    while length := id3_length(data, start):
        if length > end - start or length > 32 << 20:
            notes.unread('ID3')
            return
        id3v2(bytes(data[start:start + length]), notes)
        start += length
    end = tail(data, start, end, notes)
    while start < end and not data[start]:
        start += 1
    head = bytes(data[start:start + 7])
    if head[:4] == b'fLaC':
        _flac(data, start, end, notes)
    elif _adts(head):
        _frames(data, start, end, _adts, notes)
    elif _mpeg(head):
        _frames(data, start, end, _mpeg, notes)
    else:
        notes.full = False
