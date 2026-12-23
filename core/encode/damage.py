"""A source that cannot be read to its end: how bad it is, and where."""
from __future__ import annotations

from .. import proc
from ..media import Clip
from .run import COMMON, Report, source

_SOUND_PIECE = 0.021        # s; about what one stored piece of sound holds
_HICCUP = 0.4               # s of picture or sound gone that are only worth a word, and for long recordings (from TV, say):
_SHARE = 0.005              # ... this share of the length, up to
_MOST = 10.0                # ... so many seconds
_BEFORE = 1.0               # s; start looking for the place this much before it came up ...
_LOOKED_THROUGH = 120       # ... and look through so many


def lost_seconds(clip: Clip, report: Report) -> float:
    fps = float(clip.video.fps or 30)
    return max(report.lost_pictures / fps, report.lost_sounds * _SOUND_PIECE)


def is_serious(lost: float, seconds: float | None) -> bool:
    return lost >= max(_HICCUP, min(_MOST, _SHARE * (seconds or 0.0)))


def first_damage(clip: Clip, near: float, cancel=None) -> float:
    """The moment (in the clip) of the first piece after ``near`` that cannot be decoded: that part is read once more,
    stopping there. One thread, so the pictures before it have all come out when ffmpeg stops."""
    begin, reached = max(0.0, near - _BEFORE) if clip.jumps else 0.0, 0.0

    def on_stdout(line):
        nonlocal reached
        value = line.partition('out_time_us=')[2]
        if value.isdigit():
            reached = int(value) / 1_000_000

    looked = _LOOKED_THROUGH + (0 if clip.jumps else near)
    args = [proc.exe('ffmpeg'), *COMMON, '-xerror', '-threads', 1, '-err_detect', 'explode', '-ss', f'{begin:.6f}', '-t',
            looked, *source(clip.path), '-map', f'0:{clip.video.index}', '-map', '0:a?', '-f', 'null', '-']
    code = proc.stream(args, on_stdout=on_stdout, cancel=cancel, gentle=True)
    return begin + reached if code else near
