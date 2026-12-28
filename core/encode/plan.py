"""Deciding how a video is made. ``plan`` starts no program, so a page can show the outcome while settings change."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from fractions import Fraction
from typing import Callable

from ..errors import ConversionError
from ..media import Clip, clip_zero, packets
from . import codecs, fit, picture, texts, tracks
from .engine import Engine
from .problems import CannotFit, megabytes
from .run import source
from .settings import FORMATS, FULL_HD, STRICT_FPS, Settings

RESULT = 'result.'              # the file in the workspace, + its type
SEEK_EARLY = 5.0                # s; in these containers a jump can land after the wanted picture
_LOOSE_SEEK = ('mpegts', 'mpeg', 'avi', 'asf', 'flv')
_A_LITTLE_EARLY = 1.0       # s; elsewhere: pictures shown before a key frame can be stored after it, and a jump skips those
_FROM_FIRST_USED = ('mpegts', 'mpeg', 'ogg')    # recordings: ffmpeg counts from the first track it uses, not from the first
_TIMELESS = ('mpeg',)            # not every picture in these says when it is shown, and a copy needs it
_SUBTITLE_UP = 10.0         # s; one that began up to so long before the part and is still up is found
_ROUNDED = 0.002                # s; files round their times this much
_FIRST_PASS = 0.4               # work of a first pass, the last one = 1
_BITS = {'high': 0.12, 'good': 0.075, 'small': 0.04}            # per pixel for H.264: a guess, for the expected size only
_COPY_TOLERANCE = 1.001
_PHONE_LEVEL, _TV_LEVEL = 41, 42            # H.264's levels, as ffprobe says them: up to 1920 × 1080 at 30, at 60
_PLAYS_KBPS = 20_000                        # and never more than this; what is made here stays far below
_NAMES = {'mp4': 'MP4', 'mov': 'MOV', 'mkv': 'MKV', 'webm': 'WebM'}
_USUAL_H264 = ('yuv420p', 'yuvj420p')       # how every player's H.264 stores its colours: 8 bits, one colour for four pixels
_PROFILES = ('Constrained Baseline', 'Baseline', 'Main', 'High')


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
    lost: int = 0               # as in ``tracks.Tracks``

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

    @property
    def whole(self) -> bool:
        return self.pictures is None and not self.start


def _part(clip: Clip, settings: Settings, fps: Fraction) -> _Part:
    if settings.start is None and settings.end is None:
        return _Part(0.0, clip.seconds, None, 0.0)
    video, end = clip.video, settings.end
    if clip.seconds is not None:
        end = clip.seconds if end is None else min(end, clip.seconds)
    first = 0
    begin = max(0.0, settings.start or 0.0)
    if begin and not video.variable:
        first = max(0, round((begin - video.start) * float(fps)))
        begin = max(0.0, video.start) + float(first / fps) if first else 0.0
    if end is None:
        return _Part(begin, None, None, _read_from(clip, begin))
    pictures = round((end - begin) * float(fps))
    if pictures < 1:
        raise ConversionError(texts.NOTHING_BETWEEN)
    return _Part(begin, float(pictures / fps), pictures, _read_from(clip, begin))


def _read_from(clip: Clip, begin: float) -> float:
    early = SEEK_EARLY if any(name in clip.container.split(',') for name in _LOOSE_SEEK) else _A_LITTLE_EARLY
    return max(0.0, begin - early) if clip.jumps else 0.0


def begins_reading(clip: Clip, settings: Settings, cancel=None) -> float:
    """Where reading has to begin for ``plan``, so that the picture on the screen at the start mark is there. A little before the mark, as a
    rule; in a recording of a still screen that picture can have come up long before. A few quick looks."""
    begin = settings.start or 0.0
    read_from = _read_from(clip, begin)
    if not read_from or clip.video is None or clip.video.start >= begin:
        return read_from
    zero, until, back = clip_zero(clip.info), begin + _ROUNDED, _A_LITTLE_EARLY
    while read_from > 0:
        found = [packet.time for packet in packets(clip.path, clip.video.index, around=(read_from + zero, until + zero), cancel=cancel)
                 if packet.time is not None and packet.time <= until]
        if found and max(found) >= read_from:
            break
        if found:                       # it came up before that; what is read must begin there
            read_from = max(found) - _ROUNDED
        else:                           # the jump went to a key frame after the mark: pictures are not stored in the order they are shown
            read_from, back = read_from - back, back * 2
    return max(0.0, read_from)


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


def plan(clip: Clip, settings: Settings, engine: Engine, *, may_copy: bool = True, read_from: float | None = None) -> Plan:
    """How ``clip`` becomes what ``settings`` ask for. CannotFit when the wanted size is too small for its length.
    ``may_copy``: False when copying the picture was tried and did not go well. ``read_from``: from ``begins_reading``, needed when the
    video is really made."""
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
    if settings.stay == 'only' or may_copy and _can_stay(clip, settings, stream):
        return _copied(clip, settings, chosen)
    return _encoded(clip, stream, settings, engine, chosen, read_from)


# ----- a clip that is fine as it is -----

def _can_stay(clip: Clip, settings: Settings, stream: dict) -> bool:
    """The picture is already in the wanted form, and small enough: then a copy is quicker and loses nothing."""
    video, size = clip.video, (clip.video.width, clip.video.height)
    if (not (settings.stay or settings.fit_bytes) or settings.start or settings.end is not None and not settings.stay
            or settings.filters or settings.sound_filters
            or settings.fit_bytes and _share(clip, settings) * clip.size >= settings.fit_bytes):
        return False
    if settings.stay == 'only':
        return True
    if (settings.box and picture.fitted(size, settings.box) != picture.fitted(size, None)
            or settings.fps is not None and float(video.fps or 0) > settings.fps * _COPY_TOLERANCE):
        return False
    if settings.stay == 'any':
        # Many phones and TVs cannot play H.264 with more than 8 bits or with finer colours, and their graphics chips neither.
        return video.codec in FORMATS[settings.format] and not (video.codec == 'h264' and video.pixels not in _USUAL_H264)
    if (video.codec != settings.codec or video.pixels != 'yuv420p' or video.hdr or video.interlaced or not video.square
            or picture.fitted(size, None) != size):
        return False
    return bool(settings.fit_bytes) or _plays_everywhere(clip, settings, stream)


def _plays_everywhere(clip: Clip, settings: Settings, stream: dict) -> bool:
    """For a preset that names a device: nothing in the stored picture that some of them cannot keep up with."""
    if settings.codec != 'h264':
        return True
    return (int(stream.get('level') or 0) in range(10, (_PHONE_LEVEL if settings.strict else _TV_LEVEL) + 1)
            and stream.get('profile') in _PROFILES and (_source_kbps(clip) or _PLAYS_KBPS + 1) <= _PLAYS_KBPS
            and (settings.strict or not clip.video.variable))       # phones film like that; some TVs stutter


def _sound_stays(track, settings: Settings) -> bool:
    if settings.stay == 'only':
        return settings.sound == 'copy' and tracks.holds(settings.format, track.codec)
    if settings.strict or settings.one_sound:
        return track.codec == 'aac' and (track.channels or 9) <= 2 and track.rate in (44100, 48000)
    return track.codec in ('aac', 'opus', 'mp3') and tracks.holds(settings.format, track.codec)


def _share(clip: Clip, settings: Settings) -> float:
    """How much of the clip is wanted, when only its end is cut off."""
    return min(1.0, settings.end / clip.seconds) if settings.end is not None and clip.seconds else 1.0


def _copied(clip: Clip, settings: Settings, chosen: tracks.Tracks) -> Plan:
    if not tracks.shows(settings.format, clip.video.codec):
        raise ConversionError(texts.CANNOT_HOLD.format(format=_NAMES[settings.format]))
    result = RESULT + settings.format
    part = _part(clip, settings, picture.steady_rate(clip.video))
    lasts = None if part.pictures is None else part.seconds
    kept = frozenset(track.index for track in chosen.audio if _sound_stays(track, settings))
    timeless = ['-fflags', '+genpts'] if clip.container in _TIMELESS else []
    args = [*counted_from_start(clip, _used(clip, chosen), 0.0), *timeless, *source(clip.path), '-map', f'0:{clip.video.index}',
            '-c:v:0', 'copy', *codecs.tag(clip.video.codec, settings.format),
            *tracks.sound_args(chosen, settings, settings.sound_kbps, 0.0, lasts, kept),
            *tracks.other_args(chosen, settings.format, seconds=lasts),
            *([] if lasts is None else ['-t', f'{lasts:.6f}']), '-max_muxing_queue_size', 4096,
            *(['-strict', 'unofficial'] if clip.video.dolby_vision else []),        # for its description
            *_container_args(settings.format), result]
    note = (texts.ONLY_THE_SOUND if len(kept) < len(chosen.audio) else texts.ONLY_THE_KIND if settings.stay == 'only' else
            texts.ALREADY_FITS.format(limit=megabytes(settings.fit_bytes)) if settings.fit_bytes else texts.ALREADY_PLAYS)
    ends = _ends(clip, chosen, part)
    return Plan((Run(tuple(args)),), result, settings.format, (clip.video.width, clip.video.height), clip.video.fps, *ends,
                0.0, len(chosen.audio), round(clip.size * _share(clip, settings)), '', False, chosen.told(note),
                lost=chosen.lost)


def _used(clip: Clip, chosen: tracks.Tracks) -> set[int]:
    return {clip.video.index, *(track.index for track in (*chosen.audio, *chosen.subtitles)), *chosen.attachments}


# ----- a new picture -----

def _encoded(clip: Clip, stream: dict, settings: Settings, engine: Engine, chosen: tracks.Tracks, read_from: float | None) -> Plan:
    video, notes = clip.video, []
    whole_rate = picture.steady_rate(video)
    part = _part(clip, settings, whole_rate)
    if read_from is not None:
        part = replace(part, read_from=min(part.read_from, read_from))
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

    encoder = '' if settings.fit_bytes or not settings.graphics_card else engine.graphics(settings.codec) or ''
    deep = settings.codec != 'h264' and video.bits > 8 and (bool(encoder) or engine.deep(settings.codec))
    colours = picture.colours(video, stream, keep_wide=deep)
    if colours.convert and 'zscale' not in engine.filters:
        raise ConversionError(texts.NO_HDR_FILTER)
    if video.hdr and colours.convert:
        notes.append(texts.HDR_TO_NORMAL)
    elif video.dolby_vision:
        notes.append(texts.DOLBY_VISION_LEFT)
    pixels = ('p010le' if deep else 'nv12') if encoder else 'yuv420p10le' if deep else 'yuv420p'

    begin = part.start - part.read_from
    pictures = None if part.pictures is None else max(1, round(part.seconds * float(fps)))
    chain = picture.filters(video, picture.Look(size, fps, pixels, colours),
                            picture.Window(begin, pictures), settings.filters, settings.filtered_size)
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
                encoder or codecs.SOFTWARE[settings.codec], bool(encoder), chosen.told(*notes), kbps, sized,
                chosen.lost)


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
    codec = clip.video.codec

    def under(limit: int):
        return fit.fit(limit - fonts, part.seconds, size=shown, box=settings.box, fps=fps, most_fps=settings.fps, codec=settings.codec,
                       sounds=len(chosen.audio), sound_kbps=settings.sound_kbps, source_kbps=_source_kbps(clip), source_codec=codec)
    found = 0
    if part.whole and clip.size < settings.fit_bytes and fit.NEED.get(codec, 1.0) >= fit.NEED[settings.codec]:
        found = under(clip.size)            # a codec that needs no more room than the clip's own never makes it bigger
    if isinstance(found, int):
        found = under(settings.fit_bytes)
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
