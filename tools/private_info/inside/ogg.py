"""OGG and Opus: the comments of each track, and pages to the very end. No Qt."""
from __future__ import annotations

from .audio import comments
from .notes import Notes, zeros

MOST = 16 << 20                 # bytes of one head that are put together
# how the first packet of a track starts: (name, how its second packet, the one with the comments, starts)
CODECS = {b'\x01vorbis': ('vorbis', b'\x03vorbis'), b'OpusHead': ('opus', b'OpusTags'),
          b'\x80theora': ('theora', b'\x81theora'), b'\x7fFLAC': ('flac', b''), b'Speex   ': ('speex', b'')}


class Track:
    def __init__(self):
        self.packets = 0
        self.part = bytearray()
        self.codec = None

    def packet(self, raw: bytes, notes: Notes):
        self.packets += 1
        if self.packets == 1:
            self.codec = next((found for head, found in CODECS.items() if raw.startswith(head)), None)
            if self.codec is None:
                notes.unread('OGG')
        elif self.packets == 2 and self.codec:
            name, head = self.codec
            if name == 'flac':
                if raw[:1] and raw[0] & 0x7F == 4:
                    comments(raw[4:], notes, 'OGG/flac')
                return
            if not raw.startswith(head):
                notes.unread(f'OGG/{name}')
                return
            body = raw[len(head):]
            end = comments(body, notes, f'OGG/{name}')
            rest = body[end + (1 if name == 'vorbis' else 0):]
            if rest.strip(b'\0'):
                notes.unread(f'OGG/{name}')


def walk(data, notes: Notes):
    tracks: dict = {}
    place, end = 0, len(data)
    while end - place >= 27 and data[place:place + 5] == b'OggS\0':
        serial = bytes(data[place + 14:place + 18])
        count = data[place + 26]
        table = data[place + 27:place + 27 + count]
        content = place + 27 + count
        if len(table) < count or content + sum(table) > end:
            break
        notes.step()
        track = tracks.get(serial)
        if track is None:
            if len(tracks) >= 64:
                notes.unread('OGG')
                return
            track = tracks[serial] = Track()
        if track.packets < 2:
            spot = content
            for length in table:
                if len(track.part) < MOST:
                    track.part += data[spot:spot + length]
                spot += length
                if length < 255:
                    track.packet(bytes(track.part), notes)
                    track.part = bytearray()
                    if track.packets >= 2:
                        break
        place = content + sum(table)
    if not zeros(data, place, end):
        notes.unread('')
