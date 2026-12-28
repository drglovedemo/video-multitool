"""A source that cannot be read to its end: how bad it is, and where."""
from __future__ import annotations

from .. import proc
from ..media import Clip, clip_zero, packets
from .run import COMMON, Report, source

_SOUND_PIECE = 0.021        # s; about what one stored piece of sound holds
_HICCUP = 0.4               # s of picture or sound gone that are only worth a word, and for long recordings (from TV, say):
_SHARE = 0.005              # ... this share of the length, up to
_MOST = 10.0                # ... so many seconds
_HARDLY = 0.1               # s of hidden pictures that nobody would notice
_BEFORE = 1.0               # s; start looking for the place this much before it came up ...
_LOOKED_THROUGH = 120       # ... and look through so many
_WORTH_A_LOOK = 20.0        # s; a shorter clip is worked through as quickly as looked at
_LOOK = 2.0                 # s; how much of it one look takes
_MISSING = 1.0              # s; less than this gone at the end is left to the check of the result


def lost_seconds(clip: Clip, report: Report) -> float:
    fps = float(clip.video.fps or 30)
    return max(report.lost_pictures / fps, report.lost_sounds * _SOUND_PIECE)


def is_serious(lost: float, seconds: float | None) -> bool:
    return lost >= max(_HICCUP, min(_MOST, _SHARE * (seconds or 0.0)))


def first_damage(clip: Clip, near: float, cancel=None) -> float:
    """The moment (in the clip) of the first piece after ``near`` that cannot be decoded: that part is read once more,
    stopping there. One thread, so the pictures before it have all come out when ffmpeg stops; and each track alone, because the
    others would have run ahead by then. The sounds first: they are read in no time, and nothing after their damage matters."""
    begin, reached = max(0.0, near - _BEFORE) if clip.jumps else 0.0, 0.0

    def on_stdout(line):
        nonlocal reached
        value = line.partition('out_time_us=')[2]
        if value.isdigit():
            reached = int(value) / 1_000_000

    looked, found = _LOOKED_THROUGH + (0 if clip.jumps else near), None
    for track in (*clip.audio, clip.video):
        reached = 0.0
        args = [proc.exe('ffmpeg'), *COMMON, '-xerror', '-threads', 1, '-err_detect', 'explode', '-ss', f'{begin:.6f}', '-t',
                looked, *source(clip.path), '-map', f'0:{track.index}', '-f', 'null', '-']
        if proc.stream(args, on_stdout=on_stdout, cancel=cancel, gentle=True):
            found, looked = begin + reached, max(reached, _HARDLY)
    return near if found is None else found


def hides_pictures(clip: Clip, cancel=None) -> bool:
    """Whether the file holds pictures that it says not to show (a beginning that was cut off without a new encode, say). An MKV cannot
    say so: copied into one, they would be seen again."""
    if not any(name in clip.container.split(',') for name in ('mp4', 'mov')):
        return False
    return sum(packet.seconds for packet in packets(clip.path, clip.video.index, cancel=cancel) if packet.hidden) > _HARDLY


def stops_at(clip: Clip, cancel=None) -> float | None:
    """Where a file that was cut off really ends (a download that stopped half-way still names its whole length); None when its last
    pictures are there, or when that cannot be told. A few quick looks, instead of all the work up to there."""
    video = clip.video
    if not clip.jumps or video.seconds is None or video.seconds < _WORTH_A_LOOK or video.variable or not video.fps:
        return None
    zero, end = clip_zero(clip.info), video.start + video.seconds

    def last(begin: float) -> float | None:
        """The last picture stored from the key frame before ``begin`` to a little after it."""
        times = [packet.time for packet in packets(clip.path, video.index, around=(begin + zero, begin + zero + _LOOK), cancel=cancel)
                 if packet.time is not None]
        return max(times, default=None)
    if (found := last(end - _LOOK)) is not None and found >= end - _LOOK:
        return None
    there, gone = 0.0, end - _LOOK
    while found is None or found < there:       # until a look begins at a picture that is there and does not get to where it should
        middle = (there + gone) / 2
        if gone - there < _LOOK / 2:
            found = there
            break
        found = last(middle)
        if found is None:
            gone = middle
        elif found >= middle:
            there, found = middle, None
        else:
            break
    if not there and not found or found > end - _MISSING:
        return None
    return found if _ends_there(clip, found, cancel) else None


def _ends_there(clip: Clip, moment: float, cancel) -> bool:
    """Whether ffmpeg, reading for real, finds nothing after this moment either."""
    reached = 0.0

    def on_stdout(line):
        nonlocal reached
        value = line.partition('out_time_us=')[2]
        if value.isdigit():
            reached = int(value) / 1_000_000
    begin = max(0.0, moment - _BEFORE)
    proc.stream([proc.exe('ffmpeg'), *COMMON, '-ss', f'{begin:.6f}', '-t', _BEFORE + _LOOK + _MISSING, *source(clip.path), '-map',
                 f'0:{clip.video.index}', '-f', 'null', '-'], on_stdout=on_stdout, cancel=cancel, gentle=True)
    return begin + reached < moment + _MISSING
