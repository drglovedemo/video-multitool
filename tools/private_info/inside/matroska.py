"""MKV, WebM and MKA: every element is one Matroska has, or it is listed. No Qt.

An element is a number that says what it is, a length and a content; both numbers have as many bytes as their first
byte says.
"""
from __future__ import annotations

import mmap
import struct
import zlib
from datetime import datetime, timedelta

from .. import texts
from . import headers
from .notes import Notes, words, zeros

VOID, CRC = 0xEC, 0xBF
CLUSTER = 0x1F43B675
DEPTH = 12
MOST_HEADER = 4 << 20            # bytes of a track's header that are read
# the elements a segment holds: a cluster of unknown length ends where one of them begins
TOP = {0x114D9B74, 0x1549A966, 0x1654AE6B, CLUSTER, 0x1C53BB6B, 0x1941A469, 0x1043A770, 0x1254C367}


def _ids(text: str) -> set:
    return {int(one, 16) for one in text.split()}


# for each element that holds others: (its name, the ones that hold more, the plain ones)
TREE = {
    0x1A45DFA3: ('EBML', '', '4286 42F7 42F2 42F3 4282 4287 4285 4281'),
    0x18538067: ('Segment', '114D9B74 1549A966 1654AE6B 1F43B675 1C53BB6B 1941A469 1043A770 1254C367', ''),
    0x114D9B74: ('SeekHead', '4DBB', ''),
    0x4DBB: ('Seek', '', '53AB 53AC'),
    0x1549A966: ('Info', '6924', '73A4 3CB923 3EB923 4444 2AD7B1 4489 7384 3C83AB 3E83BB 4461 7BA9 4D80 5741'),
    0x6924: ('ChapterTranslate', '', '69FC 69BF 69A5'),
    0x1F43B675: ('Cluster', 'A0', 'E7 5854 A7 AB A3 AF'),
    0xA0: ('BlockGroup', '75A1 8E', 'A1 9B FA FB A4 75A2 FD'),
    0x75A1: ('BlockAdditions', 'A6', ''),
    0xA6: ('BlockMore', '', 'EE A5'),
    0x8E: ('Slices', 'E8', ''),
    0xE8: ('TimeSlice', '', 'CC CD CB CE CF'),
    0x5854: ('SilentTracks', '', '58D7'),
    0x1654AE6B: ('Tracks', 'AE', ''),
    0xAE: ('TrackEntry', 'E0 E1 6D80 41E4 6624 E2',
           'D7 73C5 83 B9 88 55AA 55AB 55AC 55AD 55AE 55AF 9C 6DE7 6DF8 23E383 234E7A 23314F 537F 55EE 536E 22B59C '
           '22B59D 86 63A2 258688 7446 3A9697 3B4040 26B240 AA 6FAB 56AA 56BB'),
    0xE0: ('Video', '55B0 7670',
           '9A 9D 53B8 53C0 53B9 B0 BA 54AA 54BB 54CC 54DD 54B0 54BA 54B2 54B3 2EB524 2FB523 2383E3'),
    0x55B0: ('Colour', '55D0', '55B1 55B2 55B3 55B4 55B5 55B6 55B7 55B8 55B9 55BA 55BB 55BC 55BD'),
    0x55D0: ('MasteringMetadata', '', '55D1 55D2 55D3 55D4 55D5 55D6 55D7 55D8 55D9 55DA'),
    0x7670: ('Projection', '', '7671 7672 7673 7674 7675'),
    0xE1: ('Audio', '', 'B5 78B5 9F 7D7B 6264 52F1'),
    0x6D80: ('ContentEncodings', '6240', ''),
    0x6240: ('ContentEncoding', '5034 5035', '5031 5032 5033'),
    0x5034: ('ContentCompression', '', '4254 4255'),
    0x5035: ('ContentEncryption', '47E7', '47E1 47E2 47E3 47E4 47E5 47E6'),
    0x47E7: ('ContentEncAESSettings', '', '47E8'),
    0x41E4: ('BlockAdditionMapping', '', '41F0 41A4 41E7 41ED'),
    0x6624: ('TrackTranslate', '', '66FC 66BF 66A5'),
    0xE2: ('TrackOperation', 'E3 E9', ''),
    0xE3: ('TrackCombinePlanes', 'E4', ''),
    0xE4: ('TrackPlane', '', 'E5 E6'),
    0xE9: ('TrackJoinBlocks', '', 'ED'),
    0x1C53BB6B: ('Cues', 'BB', ''),
    0xBB: ('CuePoint', 'B7', 'B3'),
    0xB7: ('CueTrackPositions', 'DB', 'F7 F1 F0 B2 5378 EA'),
    0xDB: ('CueReference', '', '96 97 535F EB'),
    0x1941A469: ('Attachments', '61A7', ''),
    0x61A7: ('AttachedFile', '', '467E 466E 4660 465C 46AE 4675 4661 4662'),
    0x1043A770: ('Chapters', '45B9', ''),
    0x45B9: ('EditionEntry', 'B6 4520', '45BC 45BD 45DB 45DD'),
    0x4520: ('EditionDisplay', '', '4521 45E4'),
    0xB6: ('ChapterAtom', 'B6 80 8F', '73C4 5654 91 92 98 4598 6E67 6EBC 63C3 4588'),
    0x80: ('ChapterDisplay', '', '85 437C 437D 437E'),
    0x8F: ('ChapterTrack', '', '89'),
    0x1254C367: ('Tags', '7373', ''),
    0x7373: ('Tag', '63C0 67C8', ''),
    0x63C0: ('Targets', '', '68CA 63CA 63C5 63C9 63C4 63C6'),
    0x67C8: ('SimpleTag', '67C8', '45A3 447A 447B 4484 4487 4485'),
}
TREE = {number: (name, _ids(deeper), _ids(plain)) for number, (name, deeper, plain) in TREE.items()}


def _number(data, place: int, end: int, keep: bool) -> tuple[int | None, int]:
    """A number of one to eight bytes; ``keep`` leaves in the bit that says how many. (None, ...) if there is none."""
    if place >= end or not data[place]:
        return None, place
    width = 9 - data[place].bit_length()
    if place + width > end:
        return None, place
    value = int.from_bytes(data[place:place + width], 'big')
    return (value if keep else value & ((1 << 7 * width) - 1)), place + width


class Segments:
    def __init__(self, data, notes: Notes):
        self.data, self.notes = data, notes
        self.tag: dict = {}
        self.tracks: list = []          # (from, to) of each list of tracks
        self.subtitles: list = []       # (from, to) of the headers of subtitle tracks
        self.private: list = []         # (from, to) of what is private in the tracks' headers

    def walk(self, parent: int | None, start: int, end: int, where: str, open_ended: bool = False,
             depth: int = 0) -> int:
        """The elements from ``start`` to ``end``; returns where the walk stopped."""
        data, notes, place = self.data, self.notes, start
        while place < end:
            number, after = _number(data, place, end, True)
            width_at = after
            size, content = _number(data, after, end, False) if number is not None else (None, after)
            if number is None or size is None or number > 0xFFFFFFFF:
                break
            if open_ended and (number in TOP or number == 0x18538067):
                return place
            unknown = size == (1 << 7 * (content - width_at)) - 1
            if unknown and number in (0x18538067, CLUSTER):
                size = end - content
            elif size > end - content:
                break
            notes.step()
            stop = content + size
            name = TREE[number][0] if number in TREE else f'0x{number:X}'
            here = f'{where}/{name}' if where else name
            known = TREE.get(parent)
            if number in (VOID, CRC):
                if number == VOID and not zeros(data, content, stop):
                    notes.unread(f'{where}/Void')
            elif (known is None and number in (0x1A45DFA3, 0x18538067)) or (known and number in known[1]):
                if depth >= DEPTH:
                    notes.unread(here)
                else:
                    before = dict(self.tag)
                    self.tag = {}
                    stopped = self.walk(number, content, stop, here, unknown and number == CLUSTER, depth + 1)
                    if number == 0x67C8:
                        self.tagged()
                    elif number == 0xAE:
                        self.header()
                    elif number == 0x1654AE6B:
                        self.tracks.append((content, stop))
                    elif number == 0x6240:
                        before['packed'] = before.get('packed') or self.tag.get('packed')
                    elif number == 0x6D80:
                        before['packed'] = self.tag.get('packed')
                    self.tag = before
                    if unknown and number == CLUSTER:
                        stop = stopped
            elif known and number in known[2]:
                self.plain(parent, number, content, stop, here)
            else:
                notes.unread(here)
            place = stop
        if not zeros(data, place, end):
            notes.unread(where if parent not in (None, 0x18538067) else texts.END_OF_FILE)
        return end

    def plain(self, parent: int, number: int, content: int, stop: int, here: str):
        notes = self.notes
        raw = bytes(self.data[content:min(stop, content + 4096)]) if parent in (0x1549A966, 0x67C8, 0xAE, 0x61A7,
                                                                                0xA6, 0x80, 0x4520, 0x6240) else b''
        if parent == 0x1549A966:
            if number in (0x7384, 0x3C83AB, 0x3E83BB):
                notes.add('path', words(raw), words(raw))
            elif number == 0x4461 and len(raw) == 8:
                since = int.from_bytes(raw, 'big', signed=True) / 1e9
                if abs(since) < 1e10:
                    notes.add('date', f'{datetime(2001, 1, 1) + timedelta(seconds=since):%Y-%m-%d %H:%MZ}')
            elif number == 0x7BA9:
                notes.tag('title', words(raw))
            elif number in (0x4D80, 0x5741):
                notes.tag('encoder', words(raw))
        elif parent == 0x67C8:
            if number == 0x45A3:
                self.tag['name'] = words(raw)
            elif number == 0x4487:
                self.tag['value'] = words(raw)
            elif number == 0x4485:
                self.tag['binary'] = here
        elif parent == 0xAE and number == 0x536E:
            notes.tag('title', words(raw))
        elif parent == 0xAE and number == 0x86:
            self.tag['codec'] = words(raw)
        elif parent == 0xAE and number == 0x63A2:
            self.tag['header'] = content, stop
        elif parent == 0x6240 and number == 0x5032:
            self.tag['packed'] = bool(int.from_bytes(raw, 'big') & 2)       # the header is packed too
        elif (parent, number) in ((0x80, 0x85), (0x4520, 0x4521)) and words(raw):
            notes.add('text', texts.CHAPTERS)
        elif parent == 0x61A7 and number in (0x466E, 0x467E):
            notes.add('file' if number == 0x466E else 'text', words(raw), words(raw))
        elif parent == 0xA6 and number == 0xEE and int.from_bytes(raw, 'big') not in (1, 4):
            notes.unread(here)              # data beside a frame that is neither see-through parts nor HDR

    def header(self):
        """What a track gives its decoder: subtitles and some sound keep words there."""
        codec, (content, stop) = self.tag.get('codec', ''), self.tag.get('header', (0, 0))
        if stop <= content:
            return
        if self.tag.get('packed') or stop - content > MOST_HEADER:
            self.notes.full = False
            return
        try:
            found = headers.private(codec, bytes(self.data[content:stop]), self.notes)
        except IndexError:                      # not built like one
            self.notes.full = False
            return
        if codec.startswith(('S_', 'D_')):
            self.subtitles.append((content, stop))
        self.private += [(content + start, content + end) for start, end in found]

    def tagged(self):
        name = self.tag.get('name', '')
        if 'value' in self.tag:
            self.notes.tag(name or '?', self.tag['value'])
        if 'binary' in self.tag:
            self.notes.unread(self.tag['binary'])


def walk(data, notes: Notes):
    Segments(data, notes).walk(None, 0, len(data), '')


def subtitle_headers(path) -> list[bytes]:
    """The headers of the subtitle tracks of an MKV or WebM file that has been looked at: how they are drawn, with names of looks."""
    with open(path, 'rb') as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as data:
        if data[:4] != b'\x1aE\xdf\xa3':
            return []
        found = Segments(data, Notes([]))
        found.walk(None, 0, len(data), '')
        return [bytes(data[start:end]) for start, end in found.subtitles]


def blank(path):
    """Write spaces over what is private in the tracks' headers of a file that this app has just made."""
    with open(path, 'r+b') as handle, mmap.mmap(handle.fileno(), 0) as data:
        if data[:4] != b'\x1aE\xdf\xa3':
            return
        found = Segments(data, Notes([]))
        found.walk(None, 0, len(data), '')
        for start, end in found.private:
            data[start:end] = b' ' * (end - start)
        for start, end in found.tracks if found.private else ():
            if data[start] == CRC and data[start + 1] == 0x84:          # the list of tracks begins with a sum over the rest of it
                data[start + 2:start + 6] = struct.pack('<I', zlib.crc32(data[start + 6:end]))
        data.flush()
