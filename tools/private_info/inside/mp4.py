"""MP4, MOV, M4A and 3GP: every box is one the app knows, or it is listed. No Qt.

A box is a length, a name of four bytes and a content. The picture and sound themselves lie in ``mdat``; the tables in
``moov`` say which bytes of it they are, so anything else in there is noticed too.
"""
from __future__ import annotations

import struct
from array import array
from datetime import datetime, timedelta
from itertools import accumulate

from .. import texts
from .audio import flac_in_mp4
from .id3 import id3v2
from .notes import Notes, name_of, words, zeros

XMP_ID = bytes.fromhex('BE7ACFCB97A942E89C71999491E3AFAC')
# the mark an iPod wants in the description of its video: the same bytes in every file
IPOD = bytes.fromhex('6B6840F25F244FC5BA39A51BCF0323F300000000')
DEPTH = 12

# what each box may hold: names of boxes without anything personal, and of boxes that are looked into
KNOWN = {
    b'': b'ftyp styp mdat sidx ssix pdin',
    b'moov': b'mvhd iods',
    b'trak': b'tkhd tref load imap',
    b'mdia': b'mdhd elng',
    b'minf': b'vmhd smhd hmhd nmhd sthd',
    b'gmhd': b'gmin text',
    b'tmcd': b'tcmi',
    b'edts': b'elst',
    b'mvex': b'mehd trex leva trep',
    b'stbl': b'stts ctts stss stsh stps sdtp sbgp sgpd cslg padb stdp subs saiz saio stz2',
    b'tapt': b'clef prof enof',
    b'moof': b'mfhd',
    b'traf': b'tfhd tfdt trun sbgp sgpd subs saiz saio senc',
    b'mfra': b'tfra mfro',
}
KNOWN = {parent: {one.ljust(4) for one in names.split()} for parent, names in KNOWN.items()}
INSIDE = {b'': b'moov moof mfra udta', b'moov': b'trak mvex', b'trak': b'mdia edts tapt', b'mdia': b'minf',
           b'minf': b'dinf stbl gmhd tmcd', b'gmhd': b'tmcd', b'moof': b'traf'}
INSIDE = {parent: set(names.split()) for parent, names in INSIDE.items()}
# inside the description of a picture or sound track
_CODEC = {one.ljust(4) for one in
          b'avcC hvcC av1C vpcC esds colr pasp btrt fiel chan dac3 dec3 dac4 dOps alac mdcv clli dvcC dvvC dvwC '
          b'st3d sv3d SmDm CoLL gama glbl d263 damr pcmC srat chnl lhvC amve vexu hfov ccst auxi APRG ARES ACLR AORD '
          b'clap enda frma mp4a sinf SA3D ADHR dmlp ftab vttC'.split()} | {b'ms\x00U', b'ms\x00\x02', b'ms\x00\x11', b'\x00\x00\x00\x00'}
_WORDS_BEFORE = {b'tx3g': 38, b'wvtt': 8, b'c608': 8, b'c708': 8, b'mp4s': 8}       # subtitles: what comes before their boxes
_COMMON_CODECS = ('lavc', 'h.264', 'h.265', 'hevc', 'avc coding', 'apple prores', 'photo - jpeg', 'mpeg-4 video')

_WORDS = {b'\xa9nam': 'title', b'\xa9ART': 'artist', b'\xa9art': 'artist', b'\xa9aut': 'author', b'aART': 'album_artist',
          b'\xa9alb': 'album', b'\xa9day': 'date', b'\xa9cmt': 'comment', b'\xa9inf': 'comment', b'\xa9gen': 'genre',
          b'\xa9too': 'encoder', b'\xa9swr': 'software', b'\xa9enc': 'encoded_by', b'\xa9wrt': 'composer',
          b'\xa9cpy': 'copyright', b'cprt': 'copyright', b'\xa9des': 'description', b'desc': 'description',
          b'\xa9lyr': 'lyrics', b'\xa9xyz': 'location', b'\xa9mak': 'make', b'\xa9mod': 'model',
          b'\xa9dir': 'director', b'\xa9prd': 'producer', b'name': 'title'}
_3GPP = {b'titl': 'title', b'auth': 'author', b'perf': 'performer', b'dscp': 'description', b'albm': 'album',
         b'cprt': 'copyright', b'gnre': 'genre'}
_PLAIN_ITEMS = {'pgap', 'cpil', 'tmpo', 'stik', 'trkn', 'disk', 'gnre', 'rtng', 'hdvd', 'shwm', 'pcst',
                'com.apple.itunes:itunsmpb', 'com.apple.itunes:itunnorm'}


class Movie:
    def __init__(self, data, notes: Notes):
        self.data, self.notes = data, notes
        self.media: list = []           # (from, to) of each mdat
        self.used: list = []            # (from, to) that the tables of the tracks name
        self.track: dict = {}
        self.fragmented = False

    # ----- boxes -----
    def boxes(self, start: int, end: int, where: str):
        """(name, content, end) of each box; what is left that is no box is listed."""
        data, place = self.data, start
        while end - place >= 8:
            size, kind = struct.unpack_from('>I4s', data, place)
            head = 8
            if size == 1 and end - place >= 16:
                size, head = struct.unpack_from('>Q', data, place + 8)[0], 16
            elif size == 0 and kind != b'\x00\x00\x00\x00':
                size = end - place
            if size < head or size > end - place:
                break
            self.notes.step()
            yield kind, place + head, place + size
            place += size
        if not zeros(data, place, end):
            self.notes.unread(where)

    def walk(self, parent: bytes, start: int, end: int, where: str, depth: int = 0):
        if depth > DEPTH:
            self.notes.unread(where)
            return
        for kind, content, stop in self.boxes(start, end, where):
            here = f'{where}/{name_of(kind)}' if where else name_of(kind)
            if kind in (b'free', b'skip', b'wide'):
                if not zeros(self.data, content, stop):
                    self.notes.unread(here)
            elif kind == b'uuid':
                self.uuid(content, stop, here)
            elif kind == b'udta':
                self.udta(content, stop, here)
            elif kind == b'meta':
                self.meta(content, stop, here)
            elif kind == b'hdlr':
                self.handler(parent, content, stop)
            elif kind == b'dref' and parent == b'dinf':
                self.references(content, stop, here)
            elif kind == b'stsd' and parent == b'stbl':
                self.descriptions(content, stop, here)
            elif kind in (b'stsz', b'stsc', b'stco', b'co64') and parent == b'stbl':
                self.track[kind] = (content, stop)
            elif kind in INSIDE.get(parent, ()):
                self.inner(kind, content, stop, here, depth)
            elif kind in KNOWN.get(parent, ()):
                self.leaf(parent, kind, content, stop)
            else:
                self.notes.unread(here)

    def inner(self, kind: bytes, content: int, stop: int, here: str, depth: int):
        if kind == b'trak':
            self.track = {}
        if kind == b'moof':
            self.fragmented = True
        self.walk(kind, content, stop, here, depth + 1)
        if kind == b'trak':
            self.count()

    def leaf(self, parent: bytes, kind: bytes, content: int, stop: int):
        if kind == b'mdat':
            self.media.append((content, stop))
        elif kind == b'stz2':
            self.notes.full = False             # a rare, packed table: its samples are not added up
        elif kind in (b'mvhd', b'tkhd', b'mdhd') and stop - content >= 12:
            long = self.data[content] == 1
            made = struct.unpack_from('>Q' if long else '>I', self.data, content + 4)[0]
            if made and not any(one.kind == 'date' for one in self.notes.findings):
                if made < 1 << 34:
                    self.notes.add('date', f'{datetime(1904, 1, 1) + timedelta(seconds=made):%Y-%m-%d %H:%MZ}')

    # ----- tracks -----
    def handler(self, parent: bytes, content: int, stop: int):
        if parent == b'mdia':
            self.track['handler'] = bytes(self.data[content + 8:content + 12])
        raw = bytes(self.data[content + 24:min(stop, content + 280)])
        if raw and raw[0] == len(raw) - 1:          # QuickTime writes the length first
            raw = raw[1:]
        self.notes.tag('handler_name', words(raw))

    def references(self, content: int, stop: int, where: str):
        for kind, begin, end in self.boxes(content + 8, stop, where):
            inside_this_file = self.data[begin + 3] & 1
            if zeros(self.data, begin + 4, end):
                continue
            if inside_this_file:
                self.notes.unread(f'{where}/{name_of(kind)}')
            else:
                self.notes.add('path', texts.OUTSIDE_FILE)

    def descriptions(self, content: int, stop: int, where: str):
        handler = self.track.get('handler')
        for kind, begin, end in self.boxes(content + 8, stop, where):
            here = f'{where}/{name_of(kind)}'
            if handler == b'vide' and end - begin >= 78:
                raw = bytes(self.data[begin + 42:begin + 74])
                maker = words(raw[1:1 + raw[0]] if raw[0] < 32 else raw)
                if maker and not maker.lower().startswith(_COMMON_CODECS):
                    self.notes.add('program', maker)
                self.codec(begin + 78, end, here)
            elif handler == b'soun' and end - begin >= 28:
                version = struct.unpack_from('>H', self.data, begin + 8)[0]
                channels, bits = struct.unpack_from('>HH', self.data, begin + 16)
                each = struct.unpack_from('>I', self.data, begin + 36)[0] if version == 1 and end - begin >= 44 else 0
                self.track['frame'] = each or channels * bits // 8
                self.codec(begin + {1: 44, 2: 64}.get(version, 28), end, here)
            elif kind in _WORDS_BEFORE:
                self.codec(begin + _WORDS_BEFORE[kind], end, here)
            elif kind == b'tmcd':                   # a timecode track can carry the name of a tape or a reel
                found = bytes(self.data[begin:min(end, begin + 400)])
                at = found.find(b'name')
                if at >= 0:
                    self.notes.tag('title', words(found[at + 8:]))

    def codec(self, start: int, end: int, where: str, depth: int = 0):
        for kind, content, stop in self.boxes(start, end, where):
            here = f'{where}/{name_of(kind)}'
            if kind == b'wave' and depth < 2:
                self.codec(content, stop, here, depth + 1)
            elif kind in (b'free', b'skip'):
                if not zeros(self.data, content, stop):
                    self.notes.unread(here)
            elif kind == b'uuid' and self.data[content:stop] == IPOD:
                continue
            elif kind == b'dfLa':
                flac_in_mp4(self.data, content + 4, stop, self.notes)
            elif kind not in _CODEC:
                self.notes.unread(here)

    def table(self, name: bytes, head: int, each: int, count: int) -> array | None:
        """A table of 4 or 8 byte numbers from a box, or None if the box is shorter than it says."""
        content, stop = self.track[name]
        if count * each > stop - content - head:
            return None
        found = array('Q' if each == 8 else 'I')
        found.frombytes(self.data[content + head:content + head + count * each])
        found.byteswap()                            # the file writes the big end first
        return found

    def count(self):
        """Which bytes of the media the samples of one track are."""
        offsets_box = b'co64' if b'co64' in self.track else b'stco'
        if not {b'stsz', b'stsc', offsets_box} <= self.track.keys():
            return
        data = self.data
        size, samples = struct.unpack_from('>II', data, self.track[b'stsz'][0] + 4)
        sizes = None if size else self.table(b'stsz', 12, 4, samples)
        runs = struct.unpack_from('>I', data, self.track[b'stsc'][0] + 4)[0]
        runs_table = self.table(b'stsc', 8, 4, runs * 3)
        chunks = struct.unpack_from('>I', data, self.track[offsets_box][0] + 4)[0]
        offsets = self.table(offsets_box, 8, 8 if offsets_box == b'co64' else 4, chunks)
        if (sizes is None and not size) or runs_table is None or offsets is None:
            self.notes.unread(texts.END_OF_FILE)
            return
        if size == 1 and self.track.get('handler') == b'soun':      # old QuickTime sound counts in single values
            size = self.track.get('frame') or size
        total = None if sizes is None else list(accumulate(sizes, initial=0))
        firsts, pers = runs_table[0::3], runs_table[1::3]
        run, done = 0, 0
        for chunk, offset in enumerate(offsets, 1):
            while run + 1 < len(firsts) and firsts[run + 1] <= chunk:
                run += 1
            here = min(pers[run] if pers else 0, samples - done)
            length = here * size if total is None else total[done + here] - total[done]
            done += here
            if self.used and self.used[-1][1] == offset:
                self.used[-1] = (self.used[-1][0], offset + length)
            else:
                self.used.append((offset, offset + length))

    def unnamed(self):
        """Bytes of the media that no track's table names: some cameras write places there."""
        self.used.sort()
        for start, end in self.media:
            place = start
            for begin, stop in self.used:
                if stop <= place:
                    continue
                if begin >= end:
                    break
                if begin > place and not zeros(self.data, place, begin):
                    self.notes.unread('mdat')
                place = stop
            if place < end and not zeros(self.data, place, end):
                self.notes.unread('mdat')

    # ----- what people put in -----
    def uuid(self, content: int, stop: int, where: str):
        if bytes(self.data[content:content + 16]) == XMP_ID:
            self.notes.xmp(bytes(self.data[content + 16:min(stop, content + 16 + (1 << 20) + 1)]), where)
        else:
            self.notes.unread(where)

    def udta(self, content: int, stop: int, where: str):
        """The box for the makers of files to put things in: each thing is named, or listed as unread."""
        for kind, begin, end in self.boxes(content, stop, where):
            here = f'{where}/{name_of(kind)}'
            raw = bytes(self.data[begin:min(end, begin + 4096)])
            if kind == b'meta':
                self.meta(begin, end, here)
            elif kind == b'XMP_':
                self.notes.xmp(bytes(self.data[begin:min(end, begin + (1 << 20) + 1)]), here)
            elif kind == b'uuid':
                self.uuid(begin, end, here)
            elif zeros(self.data, begin, end):
                continue
            elif kind in (b'free', b'skip'):
                self.notes.unread(here)
            elif kind == b'chpl':
                self.notes.add('text', texts.CHAPTERS)
            elif kind == b'loci' and len(raw) > 19:
                name_end = raw.find(b'\0', 6)
                if name_end < 0 or len(raw) < name_end + 10:
                    self.notes.unread(here)
                    continue
                east, north = (value / 65536 for value in struct.unpack_from('>ii', raw, name_end + 2))
                self.notes.add('place', f'{north:.5f}, {east:.5f}')
            elif kind in _3GPP and raw[:4] == b'\0\0\0\0':
                self.notes.tag(_3GPP[kind], words(raw[6:]))
            elif kind in _WORDS or kind[:1] == b'\xa9':
                if raw[4:8] == b'data':
                    text = words(raw[16:])
                elif len(raw) >= 4 and struct.unpack_from('>H', raw)[0] <= end - begin - 4:
                    text = words(raw[4:4 + struct.unpack_from('>H', raw)[0]])
                else:
                    text = words(raw)
                self.notes.tag(_WORDS.get(kind, name_of(kind)), text)
            else:
                self.notes.unread(here)

    def meta(self, content: int, stop: int, where: str):
        if bytes(self.data[content + 4:content + 8]) != b'hdlr':      # MP4 has four more bytes here, MOV does not
            content += 4
        keys: list = []
        for kind, begin, end in self.boxes(content, stop, where):
            here = f'{where}/{name_of(kind)}'
            if kind == b'keys':
                for _space, start, after in self.boxes(begin + 8, end, here):
                    keys.append(words(bytes(self.data[start:min(after, start + 200)])))
            elif kind == b'ilst':
                self.items(begin, end, here, keys)
            elif kind == b'uuid':
                self.uuid(begin, end, here)
            elif kind in (b'xml ', b'bxml'):
                self.notes.xmp(bytes(self.data[begin + 4:min(end, begin + (1 << 20) + 5)]), here)
            elif kind == b'ID32':
                id3v2(bytes(self.data[begin + 6:min(end, begin + (32 << 20))]), self.notes)
            elif kind in (b'free', b'skip'):
                if not zeros(self.data, begin, end):
                    self.notes.unread(here)
            elif kind != b'hdlr':
                self.notes.unread(here)

    def items(self, content: int, stop: int, where: str, keys: list):
        """The list of tags: name, then one or more ``data`` boxes."""
        for kind, begin, end in self.boxes(content, stop, where):
            number = int.from_bytes(kind, 'big')
            key = keys[number - 1] if 0 < number <= len(keys) else _WORDS.get(kind, name_of(kind))
            extra: list = []
            for inner, start, after in self.boxes(begin, end, f'{where}/{name_of(kind)}'):
                raw = bytes(self.data[start:min(after, start + 4096)])
                if inner in (b'mean', b'name'):
                    extra.append(words(raw[4:]))
                    key = ':'.join(extra)
                elif inner == b'data':
                    if kind == b'covr':
                        self.notes.add('picture', texts.COVER)
                    elif raw[:4] in (b'\0\0\0\1', b'\0\0\0\2'):
                        text = words(raw[8:], 'utf-16-be' if raw[3] == 2 else 'utf-8')
                        if key.lower() not in _PLAIN_ITEMS:
                            self.notes.tag(key, text)
                    elif key.lower() not in _PLAIN_ITEMS:
                        self.notes.add('other', key)
                elif not zeros(self.data, start, after):
                    self.notes.unread(f'{where}/{name_of(kind)}/{name_of(inner)}')


def walk(data, notes: Notes):
    movie = Movie(data, notes)
    movie.walk(b'', 0, len(data), '')
    if movie.fragmented:                # its samples are named piece by piece, which is not added up here
        notes.full = False
    else:
        movie.unnamed()
