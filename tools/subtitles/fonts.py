"""The fonts burned-in words are drawn with: the ones in ``fonts/`` (Noto, SIL Open Font License) and those a video carries.

A font of the computer is never used: its licence is unknown, and the result would differ between computers. So every
letter is given its font here, and letters no font has are named before anything is made. No Qt."""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

FOLDER = Path(__file__).resolve().parent / 'fonts'
# In this order: the first one that has a letter draws it.
FILES = ('NotoSans-Medium.ttf', 'NotoSansArabic-Medium.ttf', 'NotoSansHebrew-Medium.ttf', 'NotoSansDevanagari-Medium.ttf',
         'NotoSansThai-Medium.ttf', 'NotoSansSymbols-Medium.ttf', 'NotoSansSymbols2-Regular.ttf')
# libass makes a font so large that its highest and lowest letter fit the size asked for. These fonts differ widely there,
# and all have more than usual, so the copies ffmpeg gets state the same height: ascent and descent, for 1000 a letter.
OWN_HEIGHT = 1000, 300
LIKE_ARIAL = 905, 212               # for files made for Arial, which most are: the same sizes come out
_NO_GLYPH = frozenset('\n\r\t\u200b\u200c\u200d\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2060\u2066\u2067\u2068\u2069\ufe0e\ufe0f\xad')


@dataclass(frozen=True)
class Font:
    path: Path
    names: tuple[str, ...]              # the first is the one to ask for
    letters: frozenset[int] = field(repr=False)

    @property
    def name(self) -> str:
        return self.names[0]

    def has(self, letter: str) -> bool:
        return ord(letter) in self.letters or letter in _NO_GLYPH


@lru_cache(maxsize=1)
def own() -> tuple[Font, ...]:
    return tuple(read(FOLDER / name) for name in FILES)


def lacking(text: str, carried: tuple[Font, ...] = ()) -> str:
    """The letters no font has, each once, in the order they come up."""
    fonts = (*own(), *carried)
    return ''.join(letter for letter in dict.fromkeys(text) if not any(font.has(letter) for font in fonts))


def runs(text: str, first: Font | None = None):
    """``text`` in pieces that one font can draw: (font, piece). ``first``: the font to prefer. A space or a full stop stays
    with the letters before it, and a letter nobody has with the font before it (an empty box is drawn)."""
    fonts = [first, *own()] if first else list(own())
    now, piece = fonts[0], ''
    for letter in text:
        if letter.isalpha() or not now.has(letter):
            font = next((font for font in fonts if font.has(letter)), now)
        else:
            font = now
        if font is not now and piece:
            yield now, piece
            piece = ''
        now, piece = font, piece + letter
    if piece:
        yield now, piece


def put(folder: Path, height: tuple[int, int] = OWN_HEIGHT) -> Path:
    """Copies for ffmpeg, all stating ``height``."""
    folder.mkdir(exist_ok=True)
    for name in FILES:
        data = bytearray((FOLDER / name).read_bytes())
        tables = _tables(data)
        each = struct.unpack_from('>H', data, tables[b'head'][0] + 18)[0]
        up, down = (round(part * each / 1000) for part in height)
        struct.pack_into('>HH', data, tables[b'OS/2'][0] + 74, up, down)
        struct.pack_into('>hhh', data, tables[b'hhea'][0] + 4, up, -down, 0)
        (folder / name).write_bytes(data)
    return folder


# ----- reading a font file -----

def read(path: Path) -> Font:
    """ValueError when it is no TrueType or OpenType font."""
    data = Path(path).read_bytes()
    try:
        tables = _tables(data)
        return Font(Path(path), _names(data, *tables[b'name']), _letters(data, tables[b'cmap'][0]))
    except (struct.error, KeyError, IndexError) as error:
        raise ValueError(f'not a font: {Path(path).name}') from error


def _tables(data) -> dict[bytes, tuple[int, int]]:
    begin = struct.unpack_from('>I', data, 12)[0] if data[:4] == b'ttcf' else 0         # a collection: its first font
    count = struct.unpack_from('>H', data, begin + 4)[0]
    found = {}
    for number in range(count):
        tag, _, offset, length = struct.unpack_from('>4sIII', data, begin + 12 + 16 * number)
        found[bytes(tag)] = offset, length
    return found


def _names(data: bytes, offset: int, _length: int) -> tuple[str, ...]:
    count, strings = struct.unpack_from('>HH', data, offset + 2)
    found = {}
    for number in range(count):
        platform, _, _, name_id, length, at = struct.unpack_from('>6H', data, offset + 6 + 12 * number)
        if name_id in (1, 4, 16):
            raw = data[offset + strings + at:offset + strings + at + length]
            found.setdefault((name_id, raw.decode('mac-roman' if platform == 1 else 'utf-16-be', 'ignore')))
    names = tuple(dict.fromkeys(name for _, name in sorted(found, key=lambda entry: (1, 16, 4).index(entry[0])) if name))
    if not names:
        raise KeyError('name')
    return names


def _letters(data: bytes, offset: int) -> frozenset[int]:
    found = set()
    for number in range(struct.unpack_from('>H', data, offset + 2)[0]):
        platform, _, at = struct.unpack_from('>HHI', data, offset + 4 + 8 * number)
        kind = struct.unpack_from('>H', data, offset + at)[0]
        if platform in (0, 3) and kind == 4:
            found |= _by_segments(data, offset + at)
        elif platform in (0, 3) and kind == 12:
            for group in range(struct.unpack_from('>I', data, offset + at + 12)[0]):
                first, last, glyph = struct.unpack_from('>III', data, offset + at + 16 + 12 * group)
                found.update(range(first + (glyph == 0), min(last, 0x10ffff) + 1))
    return frozenset(found)


def _by_segments(data: bytes, at: int) -> set[int]:
    count = struct.unpack_from('>H', data, at + 6)[0] // 2
    ends, starts, deltas, places = (struct.unpack_from(f'>{count}H', data, at + 14 + 2 * count * part + (2 if part else 0))
                                    for part in range(4))
    base = at + 16 + 6 * count
    found = set()
    for number in range(count):
        for letter in range(starts[number], ends[number] + 1):
            if letter == 0xffff:
                continue
            glyph = letter
            if places[number]:
                place = base + 2 * number + places[number] + 2 * (letter - starts[number])
                glyph = struct.unpack_from('>H', data, place)[0]
                if not glyph:
                    continue
            if (glyph + deltas[number]) & 0xffff:
                found.add(letter)
    return found
