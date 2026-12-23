"""Checking a finished file before it gets its name. Pages that build their own command (Join, Song to video) use ``check``."""
from __future__ import annotations

from .. import media
from ..errors import ConversionError, MediaError, ProcessFailed
from . import texts
from .problems import TooShort, megabytes
from .run import Report, run, source

TOLERANCE = 0.5         # s; the last picture or piece of sound of a file may be stated or cut a little differently
_PICTURES = 3           # with very slow pictures, that many


def _end(track, clip) -> float:
    return clip.seconds or 0.0 if track.seconds is None else track.start + track.seconds


def check(path, *, seconds: float | None = None, picture_seconds: float | None = None,
          sound_seconds: float | None = None, size: tuple[int, int] | None = None, sound: bool | None = None,
          most_bytes: int | None = None, may_be_longer: bool = False, part: bool = False,
          tolerance: float = TOLERANCE, read_through: bool = True, progress=None, cancel=None, log=None) -> media.Clip:
    """Read the result back and decode all of it (``read_through``). Only what is given is compared. ``size``: as a player
    shows it. ``part``: only a part of the source was wanted, so its subtitles have to end with it too.

    ConversionError with a sentence for the user; ``TooShort`` when it ends early."""
    try:
        made = media.read(path, cancel=cancel)
    except MediaError as error:
        raise ConversionError(texts.CHECK_UNREADABLE) from error
    if made.video is None:
        raise ConversionError(texts.CHECK_NO_PICTURE)
    if most_bytes is not None and made.size > most_bytes:
        raise ConversionError(texts.CHECK_TOO_BIG.format(made=megabytes(made.size), wanted=megabytes(most_bytes)))
    if size is not None and (made.video.width, made.video.height) != tuple(size):
        raise ConversionError(texts.CHECK_SHAPE)
    if sound is not None and sound != bool(made.audio):
        raise ConversionError(texts.CHECK_NO_SOUND if sound else texts.CHECK_SOUND)
    if made.video.fps:
        tolerance = max(tolerance, _PICTURES / float(made.video.fps))
    lengths = [(made.seconds or 0.0, seconds), (_end(made.video, made), picture_seconds)]
    if made.audio:
        lengths.append((_end(made.audio[0], made), sound_seconds))
    for found, wanted in lengths:
        if wanted is not None and found < wanted - tolerance:
            raise TooShort(found, wanted)
    # The file's own length counts subtitles as well: in a whole video the last one may be meant to stay longer than the picture.
    longest = max([_end(track, made) for track in (made.video, *made.audio)] + ([made.seconds or 0.0] if part else []))
    if seconds is not None and not may_be_longer and longest > seconds + tolerance:
        raise ConversionError(texts.CHECK_TOO_LONG)
    if read_through and decode(made, progress=progress, cancel=cancel, log=log).faults:
        raise ConversionError(texts.CHECK_DAMAGED)
    return made


def decode(made: media.Clip, *, progress=None, cancel=None, log=None) -> Report:
    """Play the whole file, without showing it. ``Report.faults``: what was wrong with it."""
    try:
        return run([*source(made.path), '-map', '0:v:0', '-map', '0:a?', '-f', 'null', '-'], seconds=made.seconds,
                   progress=progress, cancel=cancel, log=log)
    except ProcessFailed as error:
        raise ConversionError(texts.CHECK_DAMAGED) from error
