"""Pictures out of a video, made by ffmpeg: small ones for the frame strips, and the exact frame at one moment.

Nothing is written to disk: ffmpeg hands over raw pictures. Times are seconds from the clip's start, as players
show them.
"""
from __future__ import annotations

import math
import os
import subprocess
from collections.abc import Callable
from dataclasses import dataclass

from . import media, parallel, proc, texts
from .errors import Cancelled, MediaError, MultitoolError

SIDE_BY_SIDE = 3            # pictures made at the same time
_THREADS = min(6, os.cpu_count() or 1)      # per picture: every further one keeps more 4K frames in memory
_LONGEST_WAIT = 60          # seconds for one picture; then its place stays empty
_LOOK_BACK = 3.0            # seconds before a moment without a picture in which the last one is looked for
ROUNDING = 0.001           # players count in whole milliseconds: a moment this close to the next frame means that one
# ffmpeg can land a little after the moment it is sent to, in TV recordings even seconds: for the exact frame it starts
# this much earlier and lets the frames before the moment go by.
_RUN_UP, _RUN_UP_TV = 1.0, 4.0


@dataclass(frozen=True)
class Picture:
    width: int
    height: int
    rgb: bytes          # three bytes per pixel, rows without gaps


def strip_times(seconds: float, count: int) -> list[float]:
    """The middle of ``count`` equal parts of a clip. The first and last moments are left out: they are often black."""
    edge = min(1.0, seconds * 0.05)
    return [min(max((number + 0.5) * seconds / count, edge), seconds - edge) for number in range(count)]


def grab(clip, times, *, height: int, cancel=None, on_frame: Callable[[int, Picture], None]):
    """Call ``on_frame(number, picture)`` for each time, in any order and from several threads. A picture that cannot be
    read is left out. Close to the moment, not exact: made for small pictures."""
    def one(number, seconds):
        picture = small(clip, seconds, height=height, cancel=cancel)
        if picture is not None:
            on_frame(number, picture)
    parallel.run_all(one, times, workers=SIDE_BY_SIDE, cancel=cancel)
    if cancel:
        cancel.check()


def small(clip, seconds: float, *, height: int, cancel=None) -> Picture | None:
    """One small picture close to this moment, or None when it cannot be read. Runs at below-normal priority."""
    track = _track(clip)
    size = max(1, round(height * track.width / track.height)), max(1, height)
    # Frames no other frame needs are skipped (about half of them), which makes it twice as fast.
    quick = ['-threads', _THREADS, *(['-skip_frame', 'noref'] if clip.jumps else [])]      # skipped, a bare stream miscounts
    gentle = _Gentle(cancel)
    try:
        seconds = min(seconds, last_moment(clip))
        return _picture(clip, seconds, size, quick, gentle) or _last_before(clip, seconds, size, quick, gentle)
    except Cancelled:
        raise
    except MultitoolError:              # damaged here, too slow: this place stays empty
        return None


def still(clip, seconds: float, *, max_width: int, max_height: int, cancel=None) -> Picture:
    """The exact frame shown at this moment, as large as fits (never larger than the video)."""
    track = _track(clip)
    scale = min(1.0, max_width / track.width, max_height / track.height)
    size = max(1, round(track.width * scale)), max(1, round(track.height * scale))
    start, before = _shown_at(clip, seconds, cancel)
    # Aimed between the frame before and this one, so that rounding never picks a neighbour.
    picture = (_picture(clip, (start + before) / 2, size, [], cancel, exact=True)
               or _last_before(clip, seconds, size, [], cancel))
    if picture is None:
        raise media.gone(clip.path) or _unreadable(clip)
    return picture


def _unreadable(clip) -> MediaError:
    return MediaError(texts.MEDIA_NOT_MEDIA.format(name=clip.path.name))


def frame_times(clip, seconds: float, *, after: float = 2.0, cancel=None) -> list[float]:
    """When the frames around a moment start: from the key frame before it to ``after`` seconds later. Empty when the
    file keeps no times (some AVI files)."""
    moment = seconds + media.clip_zero(clip.info)
    around = (moment - _RUN_UP if seconds > _RUN_UP else None, moment + after) if clip.jumps else None
    found = media.packets(clip.path, _track(clip).index, around=around, cancel=cancel)
    return sorted({packet.time for packet in found if packet.time is not None and not packet.hidden})


def _shown_at(clip, seconds: float, cancel) -> tuple[float, float]:
    """When the frame shown at this moment starts, and when the one before it does."""
    track = _track(clip)
    if not steady(clip):
        times = frame_times(clip, seconds, cancel=cancel)
        shown = [time for time in times if time <= seconds + ROUNDING] or times[:1]
        if shown:
            return shown[-1], shown[-2] if len(shown) > 1 else shown[-1] - 2 * ROUNDING
        if not track.fps:
            return seconds, seconds
    seconds = max(0.0, min(seconds, last_moment(clip)))
    number = max(0, number_at(track, seconds))
    return track.start + float(number / track.fps), track.start + float((number - 1) / track.fps)


def steady(clip) -> bool:
    """Whether every frame lasts exactly as long, so that a frame's time follows from its number. Phones call their
    clips 30 a second while the real frames drift away from that: there only the file's own times are right."""
    track = clip.video
    stated = next((s for s in clip.info.get('streams', ()) if s.get('index') == track.index), {})
    return bool(track.fps) and not track.variable and stated.get('avg_frame_rate') == stated.get('r_frame_rate')


def number_at(track, seconds: float) -> int:
    """Which frame is shown at this moment, counted from 0 (steady frame rate)."""
    return math.floor((seconds - track.start + ROUNDING) * track.fps)


def last_moment(clip) -> float:
    """A moment inside the last frame, as far as the file says. The sound may go on after the picture has ended: then
    the last frame stays."""
    track = clip.video
    if track.seconds is None:
        return max(0.0, clip.seconds or 0.0) or math.inf
    return max(0.0, track.start + track.seconds - (0.5 / float(track.fps) if steady(clip) else 5 * ROUNDING))


def _track(clip):
    if clip.video is None:
        raise _unreadable(clip)
    return clip.video


def _command(clip, seconds: float, size, options, *, exact=False, length: float | None = None) -> list[str]:
    """The frames from this moment on. Times stay as the file counts them ("-copyts"): ffmpeg's own count starts at the
    picture in some kinds of files and at the sound in others."""
    if clip.jumps:
        run_up = (_RUN_UP_TV if clip.container in ('mpegts', 'mpeg') else _RUN_UP) if exact else 0.0
        begin = max(0.0, seconds - run_up)
    else:                   # read from the start, and let what is before the moment go by
        begin, exact = 0.0, True
        length = None if length is None else length + seconds
    args = [proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-copyts',
            *map(str, options)]
    if begin > 0:
        args += ['-ss', f'{begin:.6f}']
    if length is not None:
        args += ['-t', f'{length:.3f}']
    filters = _filters(clip, size)
    if exact:
        filters = f'trim=start={seconds + media.clip_zero(clip.info):.6f},{filters}'
    return [*args, '-i', str(clip.path), '-map', f'0:{clip.video.index}', '-an', '-sn', '-dn', '-vf', filters,
            '-fps_mode', 'passthrough', *([] if length is not None else ['-frames:v', '1']),
            '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']


def _picture(clip, seconds: float, size, options, cancel, *, exact=False) -> Picture | None:
    """The first frame from this moment on; None when there is none."""
    return _made(_run(_command(clip, seconds, size, options, exact=exact), cancel), size)


def _last_before(clip, seconds: float, size, options, cancel) -> Picture | None:
    """The last frame before a moment that has none of its own: the picture ended earlier than the file says."""
    start = max(0.0, seconds - _LOOK_BACK) if math.isfinite(seconds) else 0.0
    length, kept = size[0] * size[1] * 3, bytearray()

    def keep(data):                 # only the newest whole frame and what follows it: all of them would fill the memory
        kept.extend(data)
        if len(kept) >= 2 * length:
            del kept[:(len(kept) // length - 1) * length]
    proc.stream_bytes(_command(clip, start, size, options, length=_LOOK_BACK + 0.1), keep, cancel=cancel, chunk_size=1 << 20)
    return _made(bytes(kept[:length]), size)


def _run(args, cancel) -> bytes:
    return proc.run(args, cancel=cancel, check=False, text=False, timeout=_LONGEST_WAIT).stdout


def _made(data: bytes, size) -> Picture | None:
    return Picture(*size, data) if len(data) == size[0] * size[1] * 3 else None


class _Gentle(proc.CancelToken):
    """Lets every other program go first: pictures are made while the user works, or while a video is converted."""

    def __init__(self, cancel=None):
        super().__init__()
        self._cancel = cancel or proc.CancelToken()

    def check(self):
        self._cancel.check()

    def attach(self, process):
        try:
            if os.name == 'nt':
                import ctypes
                ctypes.windll.kernel32.SetPriorityClass(int(process._handle), subprocess.BELOW_NORMAL_PRIORITY_CLASS)
            else:
                os.setpriority(os.PRIO_PROCESS, process.pid, 10)
        except OSError:                     # it has already ended
            pass
        self._cancel.attach(process)

    def detach(self, process):
        self._cancel.detach(process)


# ----- colours -----

_WHITE, _PEAK = 203, 1000       # nits: a white page in an HDR video, and the brightest spots worth keeping apart
_KNEE = 0.3                     # up to here (1 = white) nothing changes; what is brighter is pressed together below 1
# All of it as ``encode.picture`` does it for a converted video, so a saved frame and the video show the same colours.


def _stored_as(clip) -> str:
    """For ``scale``: HD pictures that do not say how their colours are stored are HD's, as in ``encode.picture.colours``."""
    from .encode import picture             # (only when a picture is made: not while the app starts)
    track = clip.video
    stream = next(stream for stream in clip.info['streams'] if stream['index'] == track.index)
    said = stream.get('color_space') not in (None, '', 'unknown')
    return ':in_color_matrix=bt709' if not said and picture.colours(track, stream, keep_wide=False).source_matrix == 'bt709' else ''


def _filters(clip, size) -> str:
    """To the wanted size (square pixels; ffmpeg has already turned the picture) and, for HDR, down to normal colours.

    Written with basic filters: ffmpeg copies without "zscale" (the usual one on a Mac) can do it too. "area" is the better way
    to make a picture smaller, but on the way to rgb48 it loses the colour (skin turns magenta) when the height stays the same;
    "bicubic" does not."""
    track = clip.video
    scale = f'scale={size[0]}:{size[1]}:flags={'bicubic' if track.hdr else 'area'}{_stored_as(clip)},setsar=1'
    if not track.hdr:
        return scale
    if track.hdr == 'pq':
        light = (_each(f'st(0,{_PQ}/{_WHITE});{_TONED}*maxval'),)
    else:                       # how much brighter a screen shows a spot depends on its brightness, not on its red, green and blue
        light = (_each(f'{_HLG}*maxval'), 'format=gbrp16le', f'split[light][grey];[grey]{_BRIGHTNESS}', _each('pow(val/maxval,0.2)*maxval'),
                 'format=gbrp16le[more];[light][more]blend=all_mode=multiply', 'format=rgb48le',
                 _each(f'st(0,{_PEAK}*val/maxval/{_WHITE});{_TONED}*maxval'))
    return ','.join((scale, 'format=rgb48le', *light,
                     'colorchannelmixer=1.6605:-0.5876:-0.0728:0:-0.1246:1.1329:-0.0083:0:-0.0182:-0.1006:1.1187',
                     _each(f'{_GAMMA}*maxval')))


def _each(formula: str) -> str:
    return f"lutrgb=r='{formula}':g='{formula}':b='{formula}'"


# From the stored value to light in nits, for the two kinds of HDR (ITU-R BT.2100).
_PQ = ('(10000*pow(max(pow(val/maxval,1/78.84375)-0.8359375,0)'
       '/(18.8515625-18.6875*pow(val/maxval,1/78.84375)),1/0.1593017578125))')
_HLG = ('if(lte(val/maxval,0.5),pow(val/maxval,2)/3,'       # (here a share of the brightest light, before the screen's part)
        '(exp((val/maxval-0.55991073)/0.17883277)+0.28466892)/12)')
_BRIGHTNESS = 'colorchannelmixer=' + ':'.join(('0.2627:0.6780:0.0593:0',) * 3)       # the same in all three: how bright the spot is
_GAMMA = 'pow(val/maxval,1/2.4)'          # what a normal screen makes this much light from (ITU-R BT.1886)


def _toned() -> str:
    """Light (1 = white) pressed into 0 to 1: straight up to the knee, then a curve that reaches 1 at the peak."""
    peak, knee = _PEAK / _WHITE, _KNEE
    a = -knee * knee * (peak - 1) / (knee * knee - 2 * knee + peak)
    b = (knee * knee - 2 * knee * peak + peak) / (peak - 1)
    scale = (b * b + 2 * b * knee + knee * knee) / (b - a)
    return f'min(1,if(lt(ld(0),{knee}),ld(0),{scale:.6f}*(ld(0)+{a:.6f})/(ld(0)+{b:.6f})))'


_TONED = _toned()
