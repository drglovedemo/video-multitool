"""Listening through a song once: how long it really is, how loud it is where, and the cover picture inside it. No Qt."""
from __future__ import annotations

from array import array
from dataclasses import replace

from core import media, proc
from core import texts as core_texts
from core.encode.run import source
from core.errors import MediaError

from . import texts
from .logic import Song, Source

_RATE = 8000                # samples a second are plenty to draw a song
_PIECE = 400                # samples per drawn piece: 1/20 of a second
_EARLY = 1.0                # seconds a song may end before the time the file states


def read_song(path, cancel=None) -> Song:
    """Everything the page needs to know. MediaError in plain words when it cannot be used."""
    try:
        clip = media.read(path, cancel=cancel)
    except MediaError as error:             # (the shared sentence speaks of videos)
        if str(error) == core_texts.MEDIA_NOT_MEDIA.format(name=path.name):
            raise MediaError(texts.NOT_A_SONG) from error
        raise
    if clip.video is not None and media.kind_of(path) != 'audio':
        raise MediaError(texts.IS_VIDEO)
    clip = replace(clip, video=None)        # (an audiobook can hold chapter pictures as a video track)
    if clip.sound is None:
        raise MediaError(texts.NO_SOUND)
    peaks, seconds = measure(clip, cancel)
    notes = []
    if clip.seconds and seconds < clip.seconds - _EARLY:
        stated = media.stated_length(clip.path, clip.sound.index, cancel)       # None: it was only a guess
        if stated and seconds < stated - _EARLY:
            notes.append(texts.ENDS_EARLY)
    return Song(clip.path, replace(clip, seconds=seconds), peaks, front_cover(clip), end=seconds, notes=tuple(notes))


def measure(clip, cancel=None) -> tuple[tuple[float, ...], float]:
    """(the loudest moment of each 1/20 second from 0 to 1, the length in seconds), by decoding all of it."""
    rest, peaks, count = bytearray(), [], 0

    def take(data: bytes):
        nonlocal count
        rest.extend(data)
        whole = len(rest) - len(rest) % (2 * _PIECE)
        samples = array('h', bytes(rest[:whole]))
        del rest[:whole]
        count += len(samples)
        for at in range(0, len(samples), _PIECE):
            piece = samples[at:at + _PIECE]
            peaks.append(max(max(piece), -min(piece)) / 32768)
    proc.stream_bytes([proc.exe('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'error', *source(clip.path),
                       '-map', f'0:{clip.sound.index}', '-af', f'aresample=async=1:first_pts=0,aresample={_RATE}', '-ac', '1',
                       '-f', 's16le', '-'], take, cancel=cancel)
    count += len(rest) // 2
    if count < _RATE / 10:
        raise MediaError(texts.NOTHING_TO_HEAR)
    return tuple(peaks), count / _RATE


def front_cover(clip) -> Source | None:
    """The cover meant for the front, else the first one."""
    if not clip.covers:
        return None
    said = {stream.get('index'): (stream.get('tags') or {}).get('comment', '').lower() for stream in clip.info.get('streams', ())}
    return Source(clip.path, next((index for index in clip.covers if 'front' in said.get(index, '')), clip.covers[0]))


def cover_bytes(found: Source, *, as_png: bool = False, cancel=None) -> bytes:
    """The cover as it lies in the song, or drawn anew by ffmpeg for kinds only that can read."""
    data = bytearray()
    proc.stream_bytes([proc.exe('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'error', *source(found.path), '-map', f'0:{found.cover}',
                       '-frames:v', '1', '-c:v', 'png' if as_png else 'copy', '-f', 'image2pipe', '-'], data.extend, cancel=cancel)
    return bytes(data)
