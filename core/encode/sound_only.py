"""Only the sound of a video, as an MP3 or M4A file: copied where the video already holds that kind, else made anew."""
from __future__ import annotations

import math
from contextlib import nullcontext
from dataclasses import dataclass, replace

from .. import media
from ..errors import ConversionError, MediaError, ProcessFailed
from . import texts, tracks
from .checks import TOLERANCE
from .damage import first_damage, is_serious, lost_seconds, stops_at
from .make import CHECK_WEIGHT, Made, inside, with_ending
from .plan import RESULT, counted_from_start
from .problems import Damaged, clock, in_words
from .progress import Meter
from .run import Report, explain, run, source

FORMATS = {'mp3': 'mp3', 'm4a': 'aac'}      # the kind of file -> the sound in it
KBPS = 192                                  # for stereo; what music shops used for a long time
_RATES = (44100, 48000)                     # Hz; every player knows these
_BESIDES = 3_000                            # bytes a file holds besides the sound, for the expected size


@dataclass(frozen=True)
class SoundOnly:
    """What a page asks for; the counterpart of ``Settings``."""
    format: str = 'mp3'
    end: float | None = None                # seconds; None: all of it

    def __post_init__(self):
        if self.format not in FORMATS:
            raise ValueError(f'no sound file: {self.format}')


@dataclass(frozen=True)
class Plan:
    """``encoder``: '' when the sound is copied; ``bytes``: about how big, as in ``plan.Plan``."""
    track: media.AudioTrack
    encoder: str
    seconds: float | None
    bytes: int
    notes: tuple[str, ...]
    lost: int = 0               # as in ``tracks.Tracks``


def plan(clip: media.Clip, settings: SoundOnly) -> Plan:
    """How it will be made; starts nothing. ConversionError when there is no sound to save."""
    chosen = tracks.choose(clip, 'mkv', one_sound=True)
    if not chosen.audio:
        raise ConversionError(texts.SOUND_UNREADABLE.format(count=len(clip.audio)) if clip.audio else texts.NO_SOUND)
    track = chosen.audio[0]
    whole = clip.seconds if track.seconds is None else track.start + track.seconds
    seconds = whole if settings.end is None else settings.end if whole is None else min(settings.end, whole)
    copied = track.codec == FORMATS[settings.format]
    kbps = tracks.kbps(min(track.channels or 2, 2), KBPS)
    if copied:
        kbps = _stated_kbps(clip, track) or kbps
    told = chosen.told(*((texts.SOUND_COPIED,) if copied else ()))
    notes = tuple(note for note in told if note != texts.COVER_LEFT)            # nobody expects a picture here
    return Plan(track, '' if copied else FORMATS[settings.format], seconds, round((seconds or 0.0) * kbps * 125) + _BESIDES, notes,
                chosen.lost)


def _stated_kbps(clip: media.Clip, track) -> float | None:
    stream = next((stream for stream in clip.info['streams'] if stream['index'] == track.index), {})
    try:
        return int(stream.get('bit_rate') or 0) / 1000 or None
    except ValueError:
        return None


@in_words
def make_sound(clip: media.Clip, settings: SoundOnly, guard, folder, name: str, *, progress=None, notice=None, cancel=None,
               publish=nullcontext, log=None) -> Made:
    """Save the sound of ``clip``. The arguments and problems are those of ``make.make``."""
    if not clip.current():
        clip = media.read(clip.path, cancel=cancel)
    wanted = plan(clip, settings)
    guard.check_room(round(wanted.bytes * 1.1))
    stop = stops_at(clip, cancel) if clip.video is not None else None
    if stop is not None and (settings.end is None or settings.end > stop):
        raise Damaged(stop)
    notes, meter = list(wanted.notes), Meter(progress, (1.0, CHECK_WEIGHT))
    with guard.workspace(*inside(folder)) as workspace:
        result = workspace / (RESULT + settings.format)
        try:
            report = run(_arguments(clip, settings, wanted, result.name), seconds=wanted.seconds, progress=meter.step(0),
                         cancel=cancel, log=log, cwd=workspace)
        except ProcessFailed as error:
            raise explain(error, clip.path, with_ending(name, settings.format)) from error
        made, played = _check(result, clip, settings, wanted, meter.step(1), cancel, log)
        if not wanted.encoder:                  # a copy was not listened to while it was made: its damage is heard only now
            report = played
        if report.lost_from is not None and clip.video is not None:
            at = first_damage(clip, report.lost_from, cancel)
            left = math.inf if settings.end is None else settings.end - at      # (reading goes on a little after the wanted end)
            if is_serious(min(left, lost_seconds(clip, report)), wanted.seconds):
                raise Damaged(at)
            if left > 0:
                notes.insert(0, texts.SMALL_DAMAGE_AT.format(time=clock(at)))
        for text in notes:
            if notice is not None:
                notice(text)
        with publish():
            path = guard.finalize(result, guard.folder(*inside(folder)), with_ending(name, settings.format), source=clip.path, kind='sound',
                                  cancel=cancel)
    if progress:
        progress(100.0, 0.0)
    return Made(path, made.size, made.seconds, tuple(notes))


def _arguments(clip, settings: SoundOnly, wanted: Plan, result: str) -> list:
    track = wanted.track
    args = [*counted_from_start(clip, {track.index}, 0.0), *source(clip.path), '-map', f'0:{track.index}', '-vn', '-sn', '-dn']
    if not wanted.encoder:
        args += ['-c:a', 'copy']
    else:
        count = max(1, min(track.channels or 2, 2))
        kbps = tracks.kbps(count, KBPS)
        args += (tracks.encoder('aac', count, kbps) if wanted.encoder == 'aac' else ['-c:a', 'libmp3lame', '-b:a', f'{kbps}k'])
        # A gap or a late begin is filled with silence, so the sound lasts as long as in the video.
        args += ['-af', 'aresample=async=1:first_pts=0', '-ac', count, '-ar', track.rate if track.rate in _RATES else _RATES[1]]
    if settings.end is not None:
        args += ['-t', f'{settings.end:.6f}']
    args += ['-map_metadata', 0, '-map_chapters', -1]
    for name in tracks.PLACES:
        args += ['-metadata', f'{name}=', '-metadata:s', f'{name}=']
    return [*args, *(['-id3v2_version', 3] if settings.format == 'mp3' else ['-movflags', '+faststart']), result]


def _ends_early(clip, wanted: Plan, heard: float, cancel) -> bool:
    """Whether the sound is over that early in the video, too. Only for a file that does not say how long its sound is: then the length of
    the whole file was expected. In a file that was cut off, the pictures end early as well."""
    if wanted.track.seconds is not None or clip.video is None or clip.seconds is None:
        return False

    def last(index: int) -> float:
        return max((packet.time + packet.seconds for packet in media.packets(clip.path, index, cancel=cancel) if packet.time is not None), default=0.0)
    return heard >= last(wanted.track.index) - TOLERANCE and last(clip.video.index) >= clip.seconds - TOLERANCE


def _check(result, clip, settings: SoundOnly, wanted: Plan, progress, cancel, log) -> tuple[media.Clip, Report]:
    """Read it back: one sound track of the right kind, as long as in the video, and playable to its end. In a copy, pieces that cannot
    be played are those of the video: the caller judges them, as it does when the sound is made anew."""
    try:
        made = media.read(result, cancel=cancel)
    except MediaError as error:
        raise ConversionError(texts.CHECK_SOUND_UNREADABLE) from error
    if made.video is not None or [track.codec for track in made.audio] != [FORMATS[settings.format]]:
        raise ConversionError(texts.CHECK_SOUND_UNREADABLE)
    lasts, late = made.seconds or 0.0, 0.0 if wanted.encoder else max(0.0, wanted.track.start)      # a copy begins with the sound itself
    if wanted.seconds is not None and lasts < wanted.seconds - late - TOLERANCE and not _ends_early(clip, wanted, lasts + late, cancel):
        raise Damaged(lasts + late)
    if wanted.seconds is not None and lasts > wanted.seconds + TOLERANCE:
        raise ConversionError(texts.CHECK_TOO_LONG)
    try:
        played = run([*source(result), '-map', '0:a:0', '-f', 'null', '-'], seconds=made.seconds, progress=progress, cancel=cancel, log=log)
    except ProcessFailed as error:
        raise ConversionError(texts.CHECK_SOUND_UNREADABLE) from error
    if played.faults and (wanted.encoder or played.lost_from is None):
        raise ConversionError(texts.CHECK_SOUND_UNREADABLE)
    return made, played if played.lost_from is None else replace(played, lost_from=played.lost_from + late)
