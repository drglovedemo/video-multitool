"""The equalizer's sums: ten bands that make parts of the sound louder or softer. No Qt; sound comes in and goes out as an
``array('f')`` of stereo samples (left, right, left...).

- Each band is a "peaking" filter from the Audio EQ Cookbook (Robert Bristow-Johnson), one octave wide. Their joint curve is
  applied to the sound's spectrum, block by block, so every frequency keeps its timing (linear phase).
- The Fourier transform is the one in ffmpeg's own library, which comes with QtMultimedia (``libavutil``, its public ``av_tx``
  functions). In Python alone it would cost a third of a processor core.
- The volume is applied here too, because it says how much room a louder band has: at half the volume 6 dB are free, and a band
  raised by 6 dB is simply louder. Only what does not fit is taken off the whole sound (``lowered``), and the last ``SQUEEZE`` dB
  are left to the limiter (``limiter.py``), which turns loud moments down for as long as they last.
- A change of the curve or the volume is blended over one block, so it does not click.
"""
from __future__ import annotations

import ctypes
import math
import os
from array import array
from functools import cache, lru_cache
from importlib import util
from itertools import chain, pairwise, repeat
from operator import add, mul
from pathlib import Path

from .limiter import Limiter

BANDS = (31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)      # Hz
MAX_GAIN = 12.0                 # dB, up and down
_Q = 1.41                       # one octave wide
_SIZE = 4096                    # samples in one transform
_FINE = 4 * _SIZE               # the curve is drawn finer than that: the lowest band is 20 Hz wide
_LOW = _FINE // 16              # up to here (3 kHz) every point is worked out, above it every fourth
_HALF = 1536                    # half the filter's length: how much later the sound comes out
BLOCK = _SIZE - 2 * _HALF       # new samples per transform
SQUEEZE = 3.0                   # dB of a boost left to the limiter before the whole sound is lowered: more would be heard
_BEND = 5.0                     # how gradually the last part of the volume slider flattens out where the room ends
WILD = 8.0                      # a damaged file can hold samples a billion times too loud: none counts for more than this
_FLOAT_FFT, _UNALIGNED = 0, 2   # libavutil/tx.h


def libraries(name: str) -> list[Path]:
    """Where one of ffmpeg's own libraries stands that come with QtMultimedia ('avutil')."""
    found = util.find_spec('PySide6')
    folder = Path(found.origin).parent if found and found.origin else Path()
    names = (f'{name}*.dll',) if os.name == 'nt' else (f'Qt/lib/lib{name}*.dylib', f'lib{name}*.dylib', f'Qt/lib/lib{name}*.so*')
    return [file for pattern in names for file in sorted(folder.glob(pattern))]


class _Transform:
    """The Fourier transform of ``size`` complex numbers, or the way back."""

    def __init__(self, size: int, back: bool):
        self._size = size
        library = _avutil()
        self._context, function, scale = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_float(1.0)
        if library.av_tx_init(ctypes.byref(self._context), ctypes.byref(function), _FLOAT_FFT, int(back), size,
                              ctypes.byref(scale), _UNALIGNED) < 0:
            raise OSError('av_tx_init')
        # PYFUNCTYPE keeps Python's lock: a transform has working memory of its own, which two threads must not use at once.
        self._run = ctypes.PYFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ssize_t)(function.value)

    def __call__(self, numbers: array) -> array:
        made = array('f', bytes(8 * self._size))
        self._run(self._context, made.buffer_info()[0], numbers.buffer_info()[0], 8)
        return made


@cache
def _avutil():
    for file in libraries('avutil'):
        library = ctypes.CDLL(str(file))
        library.av_tx_init.argtypes = (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                       ctypes.c_void_p, ctypes.c_uint64)
        return library
    raise OSError('libavutil')


@cache
def _transforms() -> tuple[_Transform, _Transform, _Transform]:
    return _Transform(_SIZE, False), _Transform(_SIZE, True), _Transform(_FINE, True)


def available() -> bool:
    """Whether this computer's Qt brings what the equalizer needs."""
    try:
        return bool(_transforms())
    except (OSError, AttributeError):
        return False


def clean(gains) -> tuple[float, ...]:
    """Ten gains in dB, none beyond the limits, whatever came in."""
    good = [float(gain) if isinstance(gain, (int, float)) and math.isfinite(gain) else 0.0 for gain in gains or ()]
    return tuple(min(MAX_GAIN, max(-MAX_GAIN, gain)) for gain in (good + [0.0] * len(BANDS))[:len(BANDS)])


def curve(gains, frequencies, rate: int) -> list[float]:
    """How much the bands together raise each frequency, in dB."""
    squares = [math.sin(math.pi * frequency / rate) ** 2 for frequency in frequencies]
    total = [0.0] * len(squares)
    for band, gain in zip(BANDS, gains):
        if not gain or band > 0.45 * rate:
            continue
        loud, turn = 10 ** (gain / 40), 2 * math.pi * band / rate
        width, middle = math.sin(turn) / (2 * _Q), math.cos(turn)
        # |H|² of a filter with two zeros and two poles, written with sin²(w/2): exact also at low frequencies
        top = _response(1 + width * loud, -2 * middle, 1 - width * loud)
        below = _response(1 + width / loud, -2 * middle, 1 - width / loud)
        total = [so_far + 10 * math.log10(top(square) / below(square)) for so_far, square in zip(total, squares)]
    return total


def _response(first: float, second: float, third: float):
    whole, side, ends = (first + second + third) ** 2, -4 * (first * second + 4 * first * third + second * third), 16 * first * third
    return lambda square: max(1e-20, whole + square * (side + square * ends))


@lru_cache(maxsize=64)
def boost_of(gains: tuple, rate: int = 48000) -> float:
    """The highest point of the curve in dB; 0 when nothing is raised."""
    if max(gains) <= 0:
        return 0.0
    top = min(20000.0, 0.49 * rate)
    places = [20 * (top / 20) ** (number / 300) for number in range(301)] + [float(band) for band in BANDS if band <= top]
    return max(0.0, *curve(gains, places, rate))


def lowered(boost: float, volume: float) -> float:
    """How many dB the whole sound is lowered for a curve that raises something by ``boost`` dB, at this volume (0 to 1). It comes on
    gradually, so that the last part of the volume slider still does a little."""
    most = max(0.0, boost - SQUEEZE)
    if not most or volume <= 0:
        return 0.0
    now, soft = 20 * math.log10(volume), most / _BEND
    high, low = max(-now, most) / soft, min(-now, most) / soft
    return max(0.0, now + soft * (high + math.log1p(math.exp(low - high))))


def without_damage(sound: array) -> array:
    """The same sound; where a damaged file has no numbers or absurd ones, silence, or loud sound at most. One such sample would otherwise
    spoil everything that is worked out with it."""
    if math.isfinite(sum(sound)) and max(max(sound, default=0.0), -min(sound, default=0.0)) <= WILD:
        return sound
    return array('f', [min(WILD, max(-WILD, value)) if math.isfinite(value) else 0.0 for value in sound])


class Equalizer:
    """For one stream of stereo sound; from one thread."""

    delay = _HALF + Limiter.held                # samples the sound comes out later

    def __init__(self, rate: int, gains=(), volume: float = 1.0, fade: float = 1.0):
        self.rate = rate
        self._gains, self._volume, self._fade = clean(gains), volume, fade
        self._shape = self._design(self._gains)
        self._table = self._at_level()
        self._limiter = Limiter(rate)
        self.reset()

    def reset(self):
        """Another place in the file: forget the sound before it, and how loud that was."""
        self._waiting = array('f', bytes(8 * _HALF))        # begins with silence, so that the first sample can come out
        self._old: array | None = None          # the table before the newest change, until the next block
        self._limiter.reset()

    @property
    def inside(self) -> int:
        """Samples taken in that have not come out yet."""
        return len(self._waiting) // 2 - _HALF + self._limiter.inside

    def set_gains(self, gains):
        gains = clean(gains)
        if gains != self._gains:
            self._gains = gains
            self._shape = self._design(gains)
            self._change()

    def set_volume(self, volume: float, fade: float = 1.0):
        """``fade`` comes on top and leaves no room for a boost: the sleep timer makes everything softer alike."""
        if (volume, fade) != (self._volume, self._fade):
            self._volume, self._fade = volume, fade
            self._change()

    def _change(self):
        self._old = self._old or self._table
        self._table = self._at_level()

    def _at_level(self) -> array:
        level = self._volume * self._fade * 10 ** (lowered(boost_of(self._gains, self.rate), self._volume) / -20)
        return array('f', map(mul, self._shape, repeat(level)))

    def _design(self, gains) -> array:
        """A factor for every number of a spectrum, before the volume."""
        places = [*range(_LOW), *range(_LOW, _FINE // 2 + 1, 4)]
        decibels = curve(gains, [place * self.rate / _FINE for place in places], self.rate)
        points = [10 ** (decibel / 20) for decibel in decibels]
        rising = points[:_LOW]
        for this, following in pairwise(points[_LOW:]):
            rising += (this, (3 * this + following) / 4, (this + following) / 2, (this + 3 * following) / 4)
        rising.append(points[-1])
        # A filter as long as the transform would run into itself: cut it to 2 * _HALF + 1 samples, its ends faded out.
        forth, _, back = _transforms()
        response = back(array('f', chain.from_iterable(zip(chain(rising, rising[-2:0:-1]), repeat(0.0)))))[::2]
        fade = [0.5 + 0.5 * math.cos(math.pi * max(0.0, 2 * number / _HALF - 1)) for number in range(_HALF + 1)]
        half = [*map(mul, response, fade)]
        whole = half + [0.0] * (_SIZE - 2 * _HALF - 1) + half[:0:-1]
        factors = forth(array('f', chain.from_iterable(zip(whole, repeat(0.0)))))[::2]
        return array('f', [factor / (_FINE * _SIZE) for factor in factors for _ in range(2)])

    def process(self, sound: array) -> array:
        """Takes in any amount; gives back what is ready, ``delay`` samples late."""
        self._waiting.extend(sound)
        made, waiting, spot = array('f'), self._waiting, 0
        while len(waiting) - spot >= 2 * _SIZE:
            made.extend(self._block(waiting[spot:spot + 2 * _SIZE]))
            spot += 2 * BLOCK
        if spot:
            del waiting[:spot]
        return made

    def _block(self, sound: array) -> array:
        """Left and right travel as one complex number: the factors are real, so they never mix."""
        forth, back, _ = _transforms()
        spectrum = forth(sound)
        made = back(array('f', map(mul, spectrum, self._table)))[2 * _HALF:2 * (_HALF + BLOCK)]
        if self._old is not None:
            before = back(array('f', map(mul, spectrum, self._old)))[2 * _HALF:2 * (_HALF + BLOCK)]
            self._old = None
            made = blend(before, made)
        return self._limiter.process(made)


def blend(before: array, after: array) -> array:
    """From one sound to the other, over their whole length (which is the same)."""
    frames = len(after) // 2
    rising = [number / frames for number in range(frames) for _ in range(2)]
    return array('f', map(add, map(mul, after, rising), map(mul, before, reversed(rising))))
