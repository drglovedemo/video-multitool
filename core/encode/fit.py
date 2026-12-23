"""Fitting under a size: how many bits there are, and the picture that still looks fine with them. Pure arithmetic."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from .picture import fitted, limited_rate

# Bits each codec needs for the same look, H.264 = 1.
NEED = {'h264': 1.0, 'hevc': 0.6, 'vp9': 0.6, 'av1': 0.5, 'mpeg2video': 2.0, 'mpeg4': 1.4, 'msmpeg4v3': 1.5, 'vp8': 1.1,
        'wmv3': 1.2, 'vc1': 1.1}
_COMFORT = 0.045            # bits per pixel (H.264) below which a smaller picture looks better than a blocky big one
_LEAST = 0.03               # the same at the smallest picture: below, nothing helps
_PLENTY = 0.2               # above this more bits change nothing anybody sees
_HEIGHTS = (1080, 720, 540, 480, 360, 240)          # shorter sides to try
_SMOOTH, _SLOW = 30, 15     # pictures per second: first the extra ones go, then size, then half of the rest
_SAFETY = 0.98              # an encoder does not hit its target exactly
_SOUND_STEPS = ((900, 1.0), (500, 96), (250, 64), (0, 48))      # total kbps from → sound for stereo (1.0: as wanted)
_LEAST_SOUND = 48


@dataclass(frozen=True)
class Fit:
    size: tuple[int, int]
    fps: Fraction
    video_kbps: int
    sound_kbps: int             # for stereo


def overhead(seconds: float, fps: float, sounds: int) -> float:
    """Bytes the file's own bookkeeping takes: a fixed part and some for each stored piece."""
    return 12_000 + seconds * (fps * 18 + sounds * 47 * 14)


def _sound_for(total: float, wanted: int) -> int:
    step = next(step for least, step in _SOUND_STEPS if total >= least)
    return wanted if step == 1.0 else min(wanted, step)


def _video_kbps(limit: float, seconds: float, fps: Fraction, sound: float, sounds: int) -> float:
    return ((limit - overhead(seconds, float(fps), sounds)) * 8 / seconds / 1000 - sound * sounds) * _SAFETY


def _tries(size, box, fps, most):
    """Pictures from the best to the smallest: (size, fps)."""
    full, smooth, slow = (limited_rate(fps, rate) for rate in (most, min(most or _SMOOTH, _SMOOTH), _SLOW))
    whole = fitted(size, box)
    yield whole, full
    yield whole, smooth
    smaller = [height for height in _HEIGHTS if height < min(whole)]
    for height in smaller:
        yield fitted(whole, (10 ** 6, height)), smooth
    yield (fitted(whole, (10 ** 6, smaller[-1])) if smaller else whole), slow


def fit(limit: int, seconds: float, *, size, box, fps: Fraction, most_fps, codec: str, sounds: int, sound_kbps: int,
        source_kbps: float | None = None, source_codec: str = '') -> Fit | int:
    """The best picture for ``limit`` bytes, or (an int) the smallest limit that would work.

    ``source_kbps``: what the source's picture uses; more than that (allowing for the codecs) would only add bytes."""
    need = NEED[codec]
    limit = max(1, limit)
    sound = _sound_for(limit * 8 / seconds / 1000, sound_kbps)
    tries = list(_tries(size, box, fps, most_fps))
    for number, (picture, rate) in enumerate(tries):
        kbps = _video_kbps(limit, seconds, rate, sound, sounds)
        pixels = picture[0] * picture[1] * float(rate) / 1000
        if kbps >= pixels * need * (_LEAST if number == len(tries) - 1 else _COMFORT):
            most = pixels * need * _PLENTY
            if source_kbps:
                most = min(most, max(100.0, 1.05 * source_kbps * need / NEED.get(source_codec, 1.0)))
            return Fit(picture, rate, max(1, int(min(kbps, most))), sound)
    picture, rate = tries[-1]
    least = picture[0] * picture[1] * float(rate) / 1000 * need * _LEAST
    kbps = least / _SAFETY + min(_LEAST_SOUND, sound_kbps) * sounds
    return round(kbps * 1000 / 8 * seconds * 1.02 + overhead(seconds, float(rate), sounds))


def corrected(kbps: int, made: int, limit: int, seconds: float) -> int:
    """The picture's rate for one more try after ``made`` bytes were too many."""
    over = (made - limit) * 8 / seconds / 1000
    return max(1, int(min(kbps - 1.3 * over, kbps * limit / made) * 0.96))


def hopeless(kbps: int, size, fps: Fraction, codec: str) -> bool:
    """Too little for a picture anybody would keep."""
    return kbps < size[0] * size[1] * float(fps) / 1000 * NEED[codec] * _LEAST / 2
