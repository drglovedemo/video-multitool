"""AVI, WAV and AIFF: every chunk is one the app knows, or it is listed. No Qt.

A chunk is a name of four bytes, a length and a content; AIFF writes the length the other way round.
"""
from __future__ import annotations

import re
import struct
from datetime import datetime, timedelta

from .id3 import id3v2
from .notes import Notes, name_of, words, zeros

DEPTH = 6
INFO = {b'INAM': 'title', b'IART': 'artist', b'ICMT': 'comment', b'ICRD': 'date', b'IDIT': 'date', b'ISFT': 'software',
        b'IENG': 'engineer', b'ITCH': 'technician', b'ICOP': 'copyright', b'IGNR': 'genre', b'IPRD': 'album',
        b'ISBJ': 'subject', b'IKEY': 'keywords', b'ISRC': 'source', b'ICMS': 'owner', b'IPRT': 'track', b'ITRK': 'track'}
AIFF_WORDS = {b'NAME': 'title', b'AUTH': 'author', b'(c) ': 'copyright', b'ANNO': 'comment'}
# chunks of numbers about the sound or the picture, by the list that holds them
PLAIN = {b'AVI ': {b'idx1', b'ISMP'}, b'hdrl': {b'avih'}, b'strl': {b'strh', b'strf', b'indx', b'vprp'},
         b'odml': {b'dmlh'}, b'WAVE': {b'fmt ', b'data', b'fact', b'cue ', b'smpl', b'inst', b'ds64'},
         b'AIFF': {b'COMM', b'SSND', b'FVER', b'INST', b'CHAN'}}
PLAIN[b'AIFC'] = PLAIN[b'AIFF']
# how long the numbers in some of them are: (at least, where they say how many there are, bytes for each of those)
LONG = {b'fact': (12, None, 0), b'inst': (7, None, 0), b'cue ': (4, 0, 24), b'smpl': (36, 28, 24), b'ds64': (28, 24, 12)}
LISTS = {b'AVI ': {b'hdrl', b'movi', b'INFO'}, b'hdrl': {b'strl', b'odml', b'INFO'}, b'strl': {b'INFO'},
         b'WAVE': {b'INFO', b'adtl'}}
PADDING = (b'JUNK', b'PAD ', b'FLLR')
_MOVIE = re.compile(rb'\d\d(dc|db|wb|pc|tx|st|iv)|ix\d\d')
_RESERVED = re.compile(rb'\x04\x00.\x00\x00\x00\x00\x00\d\d(dc|db|wb|pc|tx|st)', re.DOTALL)


class Chunks:
    def __init__(self, data, notes: Notes, big: bool):
        self.data, self.notes = data, notes
        self.length = '>I' if big else '<I'

    def walk(self, form: bytes, start: int, end: int, where: str, depth: int = 0):
        data, notes, place = self.data, self.notes, start
        while end - place >= 8:
            kind = bytes(data[place:place + 4])
            size = struct.unpack_from(self.length, data, place + 4)[0]
            content = place + 8
            if size > end - content:
                if kind not in (b'data', b'SSND'):          # a recording that was cut off is still a recording
                    break
                size = end - content
            notes.step()
            stop = content + size
            if form != b'movi' or not _MOVIE.fullmatch(kind):       # millions of those, with nothing to read
                self.chunk(form, kind, content, stop, f'{where}/{name_of(kind)}', depth)
            place = min(end, stop + (size & 1))
        if not zeros(data, place, end):
            notes.unread(where if depth else '')

    def chunk(self, form: bytes, kind: bytes, content: int, stop: int, here: str, depth: int):
        data, notes = self.data, self.notes
        if kind == b'LIST':
            inner = bytes(data[content:content + 4])
            here = f'{here.rsplit("/", 1)[0]}/{name_of(inner)}'
            if form in (b'movi', b'rec ') and inner == b'rec ' or inner in LISTS.get(form, ()):
                if depth < DEPTH:
                    self.walk(inner, content + 4, stop, here, depth + 1)
                    return
            notes.unread(here)
        elif kind in PADDING:
            self.padding(content, stop, here)
        elif form in (b'movi', b'rec '):
            if not _MOVIE.fullmatch(kind):
                notes.unread(here)
        elif form == b'INFO':
            text = words(bytes(data[content:min(stop, content + 4096)]))
            notes.tag(INFO.get(kind, name_of(kind)), text)
        elif form == b'adtl' and kind in (b'labl', b'note', b'ltxt'):
            notes.tag('title', words(bytes(data[content + (20 if kind == b'ltxt' else 4):min(stop, content + 4096)])))
        elif kind not in PLAIN.get(form, ()):
            self.other(form, kind, content, stop, here)
        elif form == b'WAVE' and kind in LONG:
            least, at, each = LONG[kind]
            many = struct.unpack_from('<I', data, content + at)[0] if at is not None and stop - content >= least else 0
            if not zeros(data, min(stop, content + least + many * each), stop):         # words behind the numbers
                notes.unread(here)

    def padding(self, content: int, stop: int, here: str):
        """Room kept free. ffmpeg keeps room in an AVI for an index, with a head of its own and then nothing."""
        head = bytes(self.data[content:content + 16])
        if zeros(self.data, content, stop):
            return
        if _RESERVED.match(head) and zeros(self.data, content + 16, stop):
            return
        if head[:8] == b'odmldmlh' and zeros(self.data, content + 16, stop):
            return
        self.notes.unread(here)

    def other(self, form: bytes, kind: bytes, content: int, stop: int, here: str):
        data, notes = self.data, self.notes
        raw = bytes(data[content:min(stop, content + (1 << 20) + 1)])
        if kind == b'IDIT':
            notes.tag('date', words(raw))
        elif kind == b'strn':
            notes.tag('title', words(raw))
        elif kind in (b'_PMX', b'iXML', b'axml', b'XMP_'):
            notes.xmp(raw, here)
        elif kind in (b'id3 ', b'ID3 '):
            id3v2(raw, notes)
        elif kind == b'bext' and form == b'WAVE':
            self.broadcast(raw, here)
        elif kind == b'levl' and form == b'WAVE' and len(raw) >= 120:
            notes.tag('date', words(raw[32:60]))
            if raw[60:120].strip(b'\0'):
                notes.unread(here)
        elif kind == b'PEAK' and len(raw) >= 8:
            made = struct.unpack_from(self.length, raw, 4)[0]
            if made:
                notes.add('date', f'{datetime(1970, 1, 1) + timedelta(seconds=made):%Y-%m-%d %H:%MZ}')
        elif form in (b'AIFF', b'AIFC') and kind in AIFF_WORDS:
            notes.tag(AIFF_WORDS[kind], words(raw))
        elif form in (b'AIFF', b'AIFC') and kind in (b'COMT', b'MARK') and len(raw) >= 2:
            if struct.unpack_from('>H', raw)[0]:            # notes or marks with names of the maker's own
                notes.add('text', words(raw[2:].translate(None, bytes(range(32)))))
        elif not zeros(data, content, stop):
            notes.unread(here)

    def broadcast(self, raw: bytes, here: str):
        """The head that recorders write into a broadcast WAV: who, with what, when."""
        if len(raw) < 602:
            self.notes.unread(here)
            return
        for key, start, end in (('description', 0, 256), ('author', 256, 288), ('serial', 288, 320),
                                ('date', 320, 338)):
            self.notes.tag(key, words(raw[start:end]))
        if raw[348:412].strip(b'\0'):
            self.notes.add('serial', f'UMID {raw[348:380].hex()}')
        if raw[602:].strip(b'\0 \r\n'):
            self.notes.tag('comment', words(raw[602:]))


def walk(data, notes: Notes):
    chunks = Chunks(data, notes, data[:4] == b'FORM')
    place, end = 0, len(data)
    while end - place >= 12:                        # a large AVI goes on in more pieces of its own
        head, form = bytes(data[place:place + 4]), bytes(data[place + 8:place + 12])
        size = struct.unpack_from(chunks.length, data, place + 4)[0]
        if head not in (b'RIFF', b'FORM') or (place and form != b'AVIX'):
            break
        stop = min(end, place + 8 + max(size, 4))
        chunks.walk(b'AVI ' if form == b'AVIX' else form, place + 12, stop, name_of(form))
        place = min(end, stop + (size & 1))
    if not zeros(data, place, end):
        notes.unread('')
