"""How long fits under a size, and how big a length gets. Pure arithmetic: no Qt, no files, no program.

The figures are the ones Convert itself expects (``core.encode``), so the two never disagree: what a quality uses per
pixel, what each codec saves, and how small a picture Convert will go to before it says a video cannot fit.
"""
from __future__ import annotations

from fractions import Fraction

from core.encode import fit
from core.encode.limits import DISCORD, MB
from core.encode.plan import _BITS            # the one place these guesses stand; a test holds this page to Convert's
from core.encode.settings import QUALITIES

PICTURES = {'2160': (3840, 2160), '1440': (2560, 1440), '1080': (1920, 1080), '720': (1280, 720), '480': (854, 480)}
RATES = ('30', '60')
CODECS = {'h264': 'H.264', 'hevc': 'H.265', 'av1': 'AV1'}
CUSTOM = 'custom'
TARGETS = (*DISCORD, CUSTOM)
SOUND_KBPS = 128                # Convert's usual, for stereo; a test holds it to that
BOOKKEEPING = 20_000            # bytes of the file itself, as Convert counts them
CUSTOM_MOST = 100_000           # MB
LONGEST_SEARCHED = 10 ** 9      # s


def target_bytes(target: str, custom_mb: int) -> int:
    """What a file is made to fit (a little under what the service says), or the person's own number of MB."""
    return custom_mb * MB if target == CUSTOM else DISCORD[target].target


def total_kbps(quality: str, picture: str, rate: str, codec: str, sound: bool) -> float:
    width, height = PICTURES[picture]
    picture_kbps = width * height * int(rate) * _BITS[quality] * fit.NEED[codec] / 1000
    return picture_kbps + (SOUND_KBPS if sound else 0)


def bytes_for(seconds: float, quality: str, picture: str, rate: str, codec: str, sound: bool) -> int:
    return round(total_kbps(quality, picture, rate, codec, sound) * 125 * seconds) + BOOKKEEPING


def seconds_under(limit: int, quality: str, picture: str, rate: str, codec: str, sound: bool) -> float:
    return max(0, limit - BOOKKEEPING) / (total_kbps(quality, picture, rate, codec, sound) * 125)


def longest(limit: int, picture: str, rate: str, codec: str, sound: bool) -> int:
    """The most whole seconds Convert still accepts under ``limit``: it makes the picture smaller and blockier until
    nothing more helps (0: not even one second)."""
    def fits(seconds: int) -> bool:
        return not isinstance(fit.fit(limit, seconds, size=PICTURES[picture], box=None, fps=Fraction(int(rate)),
                                      most_fps=None, codec=codec, sounds=int(sound), sound_kbps=SOUND_KBPS), int)
    if not fits(1):
        return 0
    low, high = 1, 2                        # low always fits
    while high <= LONGEST_SEARCHED and fits(high):
        low, high = high, high * 2
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if fits(middle) else (low, middle)
    return low


__all__ = ['CODECS', 'PICTURES', 'QUALITIES', 'RATES', 'TARGETS', 'bytes_for', 'longest', 'seconds_under', 'target_bytes']
