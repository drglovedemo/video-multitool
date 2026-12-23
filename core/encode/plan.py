"""Deciding how a video is made. ``plan`` starts no program, so a page can show the outcome while settings change."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from fractions import Fraction
from typing import Callable

from ..errors import ConversionError
from ..media import Clip, clip_zero
from . import codecs, fit, picture, texts, tracks
from .engine import Engine
from .problems import CannotFit, megabytes
from .run import source
from .settings import FULL_HD, STRICT_FPS, Settings

RESULT = 'result.'              # the file in the workspace, + its type
SEEK_EARLY = 5.0                # s; in these containers a jump can land after the wanted picture
_LOOSE_SEEK = ('mpegts', 'mpeg', 'avi', 'asf', 'flv')
_A_LITTLE_EARLY = 1.0       # s; elsewhere: pictures shown before a key frame can be stored after it, and a jump skips those
_FROM_FIRST_USED = ('mpegts', 'mpeg', 'ogg')    # recordings: ffmpeg counts from the first track it uses, not from the first
_SUBTITLE_UP = 10.0         # s; one that began up to so long before the part and is still up is found
_VARIABLE_SLACK = 0.002         # s; for steady rates half a picture
_FIRST_PASS = 0.4               # work of a first pass, the last one = 1
_BITS = {'high': 0.12, 'good': 0.075, 'small': 0.04}            # per pixel for H.264: a guess, for the expected size only
_COPY_TOLERANCE = 1.001


@dataclass(frozen=True)
class Run:
    args: tuple                 # ffmpeg's, run in the workspace
    weight: float = 1.0


@dataclass(frozen=True)
class Plan:
    runs: tuple[Run, ...]
    result: str                 # the finished file's name in the workspace
    format: str
    size: tuple[int, int]
    fps: Fraction | None
    seconds: float | None       # how long the result will be, and its picture and sound alone (None: not known)
    picture_seconds: float | None
    sound_seconds: float | None
    start: float                # where in the source it begins
    sounds: int
    bytes: int                  # about how big; with ``fit_bytes`` the most
    encoder: str                # '': copied
    graphics: bool = False
    notes: tuple[str, ...] = ()
    kbps: int | None = None     # the picture's rate, for a wanted size
    rebuild: Callable | None = field(default=None, repr=False, compare=False)

    def again(self, made: int, limit: int) -> Plan:
        """The last pass once more at a lower rate, after ``made`` bytes were more than ``limit``."""
        kbps = fit.corrected(self.kbps, made, limit, self.seconds)
        return replace(self, kbps=kbps, runs=self.rebuild(kbps)[-1:])


@dataclass(frozen=True)
class _Part:
    """The wanted part of the clip: from the picture nearest to each mark."""
    start: float
    seconds: float | None
    pictures: int | None
    read_from: float            # where ffmpeg starts reading
    slack: float

    @property
    def whole(self) -> bool:
        return self.pictures is None and not self.start


def _part(clip: Clip, settings: Settings, fps: Fraction) -> _Part:
    if settings.start is None and settings.end is None:
        return _Part(0.0, clip.seconds, None, 0.0, 0.0)
    video, end = clip.video, settings.end
    if clip.seconds is not None:
        end = clip.seconds if end is None else min(end, clip.seconds)
    first = 0
    begin = max(0.0, settings.start or 0.0)
    slack = _VARIABLE_SLACK if video.variable else float(1 / fps / 2)
    if begin and not video.variable:
        first = max(0, round((begin - video.start) * float(fps)))
        begin = max(0.0, video.start) + float(first / fps) if first else 0.0
    if end is None:
        return _Part(begin, None, None, _read_from(clip, begin), slack)
    pictures = round((end - begin) * float(fps))
    if pictures < 1:
        raise ConversionError(texts.NOTHING_BETWEEN)
    return _Part(begin, float(pictures / fps), pictures, _read_from(clip, begin), slack)


def _read_from(clip: Clip, begin: float) -> float:
    early = SEEK_EARLY if any(name in clip.container.split(',') for name in _LOOSE_SEEK) else _A_LITTLE_EARLY
    return max(0.0, begin - early) if clip.jumps else 0.0


def counted_from_start(clip: Clip, used, read_from: float) -> list:
    """What makes ffmpeg count a recording's time from the clip's start when the track that begins first is not used.
    ``used``: the numbers of the tracks taken from the file; ``read_from``: where reading starts."""
    if not any(name in clip.container.split(',') for name in _FROM_FIRST_USED):
        return []
    zero = clip_zero(clip.info)
    begins = [float(stream['start_time']) - zero for stream in clip.info['streams']
              if stream['index'] in used and stream.get('start_time') not in (None, 'N/A')]
    late = min(begins, default=0.0) - read_from
    return ['-itsoffset', f'{late:.6f}'] if late > 0 else []


def _read_args(clip: Clip, part: _Part, used, read_from: float) -> list:
    args = counted_from_start(clip, used, read_from)
    if read_from:
        args += ['-ss', f'{read_from:.6f}']
    if part.pictures is not None:           # stop reading there; without it, subtitles would be looked for up to the end
        args += ['-t', f'{part.start - read_from + part.seconds + 1:.6f}']
    return args + source(clip.path)


def plan(clip: Clip, settings: Settings, engine: Engine, *, may_copy: bool = True) -> Plan:
    """How ``clip`` becomes what ``settings`` ask for. CannotFit when the wanted size is too small for its length.
    ``may_copy``: a clip that is fine as it is may be copied."""
    video = clip.video
    if video is None:
        raise ConversionError(texts.NO_PICTURE)
    stream = next(stream for stream in clip.info['streams'] if stream['index'] == video.index)
    if picture.only_dolby_vision(stream):
        raise ConversionError(texts.DOLBY_VISION_ONLY)
    if settings.strict:
        settings = replace(settings, box=settings.box or FULL_HD, fps=min(settings.fps or STRICT_FPS, STRICT_FPS))
    chosen = tracks.choose(clip, settings.format, sound=settings.sound != 'none', one_sound=settings.only_main_sound,
                           begin=settings.start or 0.0, small=bool(settings.fit_bytes))
    if may_copy and settings.fit_bytes and _can_stay(clip, settings, chosen):
        return _copied(clip, settings, chosen)
    return _encoded(clip, stream, settings, engine, chosen)


# ----- a clip that is fine as it is -----

def _can_stay(clip: Clip, settings: Settings, chosen: tracks.Tracks) -> bool:
    """Already small enough and in the wanted form: then a copy is quicker and loses nothing."""
    video = clip.video
    size = (video.width, video.height)
    return (clip.size < settings.fit_bytes and settings.start is None and settings.end is None
            and not settings.filters and not settings.sound_filters
            and video.codec == settings.codec and video.pixels == 'yuv420p' and not video.hdr and not video.interlaced
            and video.square and picture.fitted(size, settings.box) == size
            and (settings.fps is None or float(video.fps or 0) <= settings.fps * _COPY_TOLERANCE)
            and all(track.codec in ('aac', 'opus') and tracks.holds(settings.format, track.codec)
                    for track in chosen.audio))


def _copied(clip: Clip, settings: Settings, chosen: tracks.Tracks) -> Plan:
    result = RESULT + settings.format
    args = [*counted_from_start(clip, _used(clip, chosen), 0.0), *source(clip.path), '-map', f'0:{clip.video.index}']
    for track in chosen.audio:
        args += ['-map', f'0:{track.index}']
    args += ['-c', 'copy', *codecs.tag(settings.codec, settings.format), *tracks.other_args(chosen, settings.format),
             *_container_args(settings.format), result]
    ends = _ends(clip, chosen, _Part(0.0, clip.seconds, None, 0.0, 0.0))
    notes = (texts.ALREADY_FITS.format(limit=megabytes(settings.fit_bytes)), *chosen.notes)
    return Plan((Run(tuple(args)),), result, settings.format, (clip.video.width, clip.video.height), clip.video.fps, *ends,
                0.0, len(chosen.audio), clip.size, '', False, notes)


def _used(clip: Clip, chosen: tracks.Tracks) -> set[int]:
    return {clip.video.index, *(track.index for track in (*chosen.audio, *chosen.subtitles)), *chosen.attachments}


# ----- a new picture -----

def _encoded(clip: Clip, stream: dict, settings: Settings, engine: Engine, chosen: tracks.Tracks) -> Plan:
    video, notes = clip.video, list(chosen.notes)
    whole_rate = picture.steady_rate(video)
    part = _part(clip, settings, whole_rate)
    ends = _ends(clip, chosen, part)
    shown = settings.filtered_size or (video.width, video.height)
    size, fps = picture.fitted(shown, settings.box), picture.limited_rate(whole_rate, settings.fps)
    sound_kbps, kbps = settings.sound_kbps, None
    if settings.fit_bytes:
        found = _fit(clip, settings, chosen, part, shown, whole_rate)
        if (found.size, found.fps) != (size, fps):
            notes.append(texts.MADE_SMALLER.format(width=found.size[0], height=found.size[1], fps=_plain(found.fps)))
        if clip.size < settings.fit_bytes and part.whole:
            notes.append(texts.FITS_ALREADY.format(limit=megabytes(settings.fit_bytes)))
        size, fps, kbps, sound_kbps = found.size, found.fps, found.video_kbps, found.sound_kbps

    deep = settings.codec != 'h264' and video.bits > 8
    colours = picture.colours(video, stream, keep_wide=deep)
    if colours.convert and 'zscale' not in engine.filters:
        raise ConversionError(texts.NO_HDR_FILTER)
    if video.hdr and colours.convert:
        notes.append(texts.HDR_TO_NORMAL)
    elif video.dolby_vision:
        notes.append(texts.DOLBY_VISION_LEFT)
    encoder = '' if settings.fit_bytes or not settings.graphics_card else engine.graphics(settings.codec) or ''
    pixels = ('p010le' if deep else 'nv12') if encoder else 'yuv420p10le' if deep else 'yuv420p'

    begin = part.start - part.read_from
    pictures = None if part.pictures is None else max(1, round(part.seconds * float(fps)))
    chain = picture.filters(video, picture.Look(size, fps, pixels, colours),
                            picture.Window(begin, part.slack, pictures), settings.filters, settings.filtered_size)
    result = RESULT + settings.format
    # Subtitles and chapters cannot be cut like the picture: where reading starts early, they come from the file opened once more.
    apart = part.read_from < part.start and bool(chosen.subtitles or clip.info.get('chapters'))
    beside = {track.index for track in chosen.subtitles} if apart else set()
    reading = _read_args(clip, part, _used(clip, chosen) - beside, part.read_from)
    if apart:
        lead = 0.0 if any(name in clip.container.split(',') for name in _FROM_FIRST_USED) else min(part.start, _SUBTITLE_UP)
        reading += [*(['-itsoffset', f'{-lead:.6f}'] if lead else []), *_read_args(clip, part, beside, part.start - lead)]
    head = ['-map', f'0:{video.index}', '-filter:v:0', chain, *codecs.tag(settings.codec, settings.format)]
    if video.dolby_vision and deep and not encoder:
        head += ['-dolbyvision', 0]         # its extra layer no longer matches a new picture
    until = [] if part.pictures is None else ['-t', f'{part.seconds:.6f}']
    lasts = None if part.pictures is None else part.seconds
    tail = [*tracks.sound_args(chosen, settings, sound_kbps, begin, lasts),
            *tracks.other_args(chosen, settings.format, source=int(apart), begin=0.0 if part.start else None, seconds=lasts),
            *until, '-max_muxing_queue_size', 4096, *_container_args(settings.format), result]

    def sized(rate: int) -> tuple[Run, ...]:
        if codecs.passes(settings.codec) == 1:
            return (Run((*reading, *head, *codecs.sized(settings.codec, rate, 0, settings.strict), *tail)),)
        first = (*_read_args(clip, part, {video.index}, part.read_from), *head, *codecs.sized(settings.codec, rate, 1, settings.strict), '-an', '-sn', '-dn', *until, '-f', 'null',
                 '-')
        return Run(first, _FIRST_PASS), Run((*reading, *head, *codecs.sized(settings.codec, rate, 2, settings.strict), *tail))

    if kbps:
        runs, expected = sized(kbps), settings.fit_bytes
        expected = min(expected, round((kbps + sound_kbps * len(chosen.audio)) * 125 * part.seconds * 1.05) + 20_000)
    else:
        how = (codecs.graphics(encoder, settings.quality, settings.strict) if encoder
               else codecs.software(settings.codec, settings.quality, settings.strict))
        runs = (Run((*reading, *head, *how, *tail)),)
        expected = _guess(clip, settings, chosen, size, fps, part.seconds or 0.0)
    return Plan(runs, result, settings.format, size, fps, *ends, part.start, len(chosen.audio), expected,
                encoder or codecs.SOFTWARE[settings.codec], bool(encoder), tuple(notes), kbps, sized)


def _plain(fps: Fraction) -> str:
    return f'{float(fps):.2f}'.rstrip('0').rstrip('.')


def _container_args(container: str) -> list[str]:
    return ['-movflags', '+faststart'] if container in ('mp4', 'mov') else []


def _ends(clip: Clip, chosen: tracks.Tracks, part: _Part) -> tuple[float | None, float | None, float | None]:
    """(whole, picture, first sound) in seconds, for the result; None for what the source does not state."""
    def inside(track):
        if track is None or track.seconds is None:
            return None
        left = track.start + track.seconds - part.start
        return max(0.0, left if part.pictures is None else min(left, part.seconds))
    shown = inside(clip.video)
    heard = [inside(track) for track in chosen.audio]
    if part.pictures is not None:
        whole = part.seconds
    elif shown is None or None in heard:
        whole = None if clip.seconds is None else clip.seconds - part.start
    else:
        whole = max([shown, *heard])
    return whole, shown, heard[0] if heard else None


def _source_kbps(clip: Clip) -> float | None:
    return clip.size * 8 / clip.seconds / 1000 if clip.seconds else None


def _fit(clip: Clip, settings: Settings, chosen: tracks.Tracks, part: _Part, shown, fps: Fraction) -> fit.Fit:
    if not part.seconds:
        raise ConversionError(texts.LENGTH_UNKNOWN)
    fonts = sum(int(stream.get('extradata_size') or 0) for stream in clip.info['streams'] if stream['index'] in chosen.attachments)
    found = fit.fit(settings.fit_bytes - fonts, part.seconds, size=shown, box=settings.box, fps=fps, most_fps=settings.fps,
                    codec=settings.codec, sounds=len(chosen.audio), sound_kbps=settings.sound_kbps,
                    source_kbps=_source_kbps(clip), source_codec=clip.video.codec)
    if isinstance(found, int):
        raise CannotFit(settings.fit_bytes, part.seconds, found + fonts)
    return found


def _guess(clip: Clip, settings: Settings, chosen: tracks.Tracks, size, fps: Fraction, seconds: float) -> int:
    """About how big a quality-based file will be. The real size depends on the picture and can be half or double."""
    need = fit.NEED[settings.codec]
    kbps = size[0] * size[1] * float(fps) * _BITS[settings.quality] * need / 1000
    if settings.strict:
        kbps = min(kbps, codecs.STRICT_KBPS)
    if source := _source_kbps(clip):
        kbps = min(kbps, 1.2 * source * need / fit.NEED.get(clip.video.codec, 1.0))
    sound = sum(tracks.kbps(tracks.channels(track, settings), settings.sound_kbps) for track in chosen.audio)
    return round((kbps + sound) * 125 * seconds) + 20_000
