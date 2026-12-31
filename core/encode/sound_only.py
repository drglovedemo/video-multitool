"""Only the sound of a video, as a file of its own: copied where the video already holds that kind, else made anew."""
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

# The kind of file -> the sound in it. WAV gets 24 bits a sample in place of 16 where the video has more than 16.
FORMATS = {'mp3': 'mp3', 'm4a': 'aac', 'opus': 'opus', 'flac': 'flac', 'wav': 'pcm_s16le'}
LOSSLESS = ('flac', 'wav')                  # nothing is lost, so there is no quality to choose
QUALITIES = ('high', 'good', 'small')
KBPS = {'mp3': {'high': 320, 'good': 192, 'small': 128}, 'm4a': {'high': 256, 'good': 192, 'small': 128},       # for stereo
        'opus': {'high': 192, 'good': 128, 'small': 64}}
_EXACT = ('flac', 'alac', 'truehd', 'mlp', 'dts', 'wavpack', 'ape')     # sound that can hold more than 16 bits, besides raw sound (pcm_...)
_FLAC_SHARE = 0.6                           # of raw sound; ordinary music, about
_FLAC_CHANNELS = 8                          # it has no room for more
_RATES = (44100, 48000)                     # Hz; every player knows these
# What else each kind of file asks for. A WAV file says its size in a way that ends at 4 GB: a larger one says it in the newer way.
_FILE = {'mp3': ('-id3v2_version', 3), 'm4a': ('-movflags', '+faststart'), 'wav': ('-rf64', 'auto')}
_BESIDES = 3_000                            # bytes a file holds besides the sound, for the expected size


@dataclass(frozen=True)
class SoundOnly:
    """What a page asks for; the counterpart of ``Settings``."""
    format: str = 'mp3'
    end: float | None = None                # seconds; None: all of it
    quality: str = 'good'                   # one of QUALITIES; without meaning for LOSSLESS

    def __post_init__(self):
        if self.format not in FORMATS or self.quality not in QUALITIES:
            raise ValueError(f'no sound file: {self.format}, {self.quality}')


@dataclass(frozen=True)
class Plan:
    """``encoder``: '' when the sound is copied; ``bytes``: about how big, as in ``plan.Plan``."""
    track: media.AudioTrack
    encoder: str
    seconds: float | None
    bytes: int
    notes: tuple[str, ...]
    lost: int = 0               # as in ``tracks.Tracks``
    codec: str = ''             # the sound in the new file
    kbps: int = 0               # what it is made with; 0: nothing is lost, or it is copied


def plan(clip: media.Clip, settings: SoundOnly) -> Plan:
    """How it will be made; starts nothing. ConversionError when there is no sound to save."""
    chosen = tracks.choose(clip, 'mkv', one_sound=True)
    if not chosen.audio:
        raise ConversionError(texts.SOUND_UNREADABLE.format(count=len(clip.audio)) if clip.audio else texts.NO_SOUND)
    track = chosen.audio[0]
    whole = clip.seconds if track.seconds is None else track.start + track.seconds
    seconds = whole if settings.end is None else settings.end if whole is None else min(settings.end, whole)
    stated, lossless = _stated_kbps(clip, track), settings.format in LOSSLESS
    codec = 'pcm_s24le' if settings.format == 'wav' and _deep(clip, track) else FORMATS[settings.format]
    kbps = 0 if lossless else tracks.kbps(min(track.channels or 2, 2), KBPS[settings.format][settings.quality])
    copied = track.codec == codec and (settings.quality != 'small' or lossless or (stated or _at_most_kbps(clip)) <= kbps * 1.1)
    if copied and stated:
        size = stated
    elif lossless:
        size = _raw_kbps(clip, track) * (_FLAC_SHARE if settings.format == 'flac' else 1)
    else:
        size = kbps
    told = chosen.told(*((texts.SOUND_COPIED,) if copied else ()))
    notes = tuple(note for note in told if note != texts.COVER_LEFT)            # nobody expects a picture here
    return Plan(track, '' if copied else codec, seconds, round((seconds or 0.0) * size * 125) + _BESIDES, notes, chosen.lost, codec,
                0 if copied else kbps)


def _stream(clip: media.Clip, track) -> dict:
    return next((stream for stream in clip.info['streams'] if stream['index'] == track.index), {})


def _deep(clip: media.Clip, track) -> bool:
    """Whether it has more than 16 bits a sample. Compressed sound has no such number: 16 are more than enough for it."""
    if track.codec not in _EXACT and not track.codec.startswith('pcm_'):
        return False
    stream = _stream(clip, track)
    try:
        return max(int(stream.get(name) or 0) for name in ('bits_per_raw_sample', 'bits_per_sample')) > 16
    except ValueError:
        return False


def _raw_kbps(clip: media.Clip, track) -> float:
    return (track.rate or _RATES[1]) * (track.channels or 2) * (24 if _deep(clip, track) else 16) / 1000


def _stated_kbps(clip: media.Clip, track) -> float | None:
    """What the file says of this sound. MKV files say it in a tag, if at all."""
    stream = _stream(clip, track)
    tags = {str(name).upper(): value for name, value in (stream.get('tags') or {}).items()}
    try:
        return int(stream.get('bit_rate') or tags.get('BPS') or tags.get('BPS-ENG') or 0) / 1000 or None
    except ValueError:
        return None


def _at_most_kbps(clip: media.Clip) -> float:
    """More than this no sound in the file can have: it is what all of it has."""
    return clip.size / 125 / clip.seconds if clip.seconds else math.inf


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
        # A gap or a late begin is filled with silence, so the sound lasts as long as in the video.
        args += ['-af', 'aresample=async=1:first_pts=0']
        if settings.format in LOSSLESS:         # every channel and every sample as they are
            args += ['-c:a', wanted.encoder]
            if settings.format == 'flac':
                args += ['-sample_fmt', 's32', '-bits_per_raw_sample', 24] if _deep(clip, track) else ['-sample_fmt', 's16']
                args += ['-ac', _FLAC_CHANNELS] if (track.channels or 2) > _FLAC_CHANNELS else []
        else:
            count = max(1, min(track.channels or 2, 2))
            args += (['-c:a', 'libmp3lame', '-b:a', f'{wanted.kbps}k'] if wanted.encoder == 'mp3' else
                     tracks.encoder(wanted.encoder, count, wanted.kbps))
            args += ['-ac', count, '-ar', track.rate if track.rate in _RATES and wanted.encoder != 'opus' else _RATES[1]]
    if settings.end is not None:
        args += ['-t', f'{settings.end:.6f}']
    args += ['-map_metadata', 0, '-map_chapters', -1]
    for name in tracks.PLACES:
        args += ['-metadata', f'{name}=', '-metadata:s', f'{name}=']
    return [*args, *_FILE.get(settings.format, ()), result]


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
    if made.video is not None or [track.codec for track in made.audio] != [wanted.codec]:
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
