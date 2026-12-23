"""Faster or slower sound at its own pitch (no Qt). Qt does this for the sound it plays itself, not for the sound it hands
over for the equalizer.

Short pieces of the sound are laid over each other closer together or further apart; each is shifted by a few milliseconds
to where its waves fit the piece before it (the way known as WSOLA).
"""
from __future__ import annotations

import math
from array import array

from .equalizer import blend

_PIECE, _OVERLAP, _SEARCH = 0.060, 0.010, 0.012         # seconds
_THIN = 4                       # every fourth sample is enough to compare waves
_COARSE = 16                    # samples between two tries; then finer around the best


class Stretch:
    """For one stream of stereo sound (``array('f')``: left, right, left...) played at ``tempo`` times its speed."""

    def __init__(self, rate: int, tempo: float):
        self.tempo = tempo
        self._piece, self._overlap = round(rate * _PIECE), round(rate * _OVERLAP)
        self._search = round(rate * _SEARCH)
        self.reset()

    def reset(self):
        self._waiting = array('f')
        self._tail: array | None = None         # how the piece before would have gone on
        self._rest = 0.0                        # parts of samples the skips have left over

    @property
    def inside(self) -> int:
        """Samples taken in that have not come out yet."""
        return len(self._waiting) // 2

    def process(self, sound: array) -> array:
        self._waiting.extend(sound)
        made, step = array('f'), self._piece - self._overlap
        skip = step * self.tempo
        while len(self._waiting) // 2 >= max(self._search + self._piece, math.ceil(skip) + 1):
            waiting = self._waiting
            at = self._best() if self._tail is not None else 0
            first = waiting[2 * at:2 * (at + self._overlap)]
            made.extend(first if self._tail is None else blend(self._tail, first))
            made.extend(waiting[2 * (at + self._overlap):2 * (at + step)])
            self._tail = waiting[2 * (at + step):2 * (at + self._piece)]
            whole = int(skip + self._rest)
            self._rest += skip - whole
            del waiting[:2 * whole]
        return made

    def _best(self) -> int:
        """Where the waves fit the tail best, in samples from the start."""
        tail = self._tail[::2 * _THIN].tolist()

        def fit(at: int) -> float:
            part = self._waiting[2 * at:2 * (at + self._overlap):2 * _THIN].tolist()
            return math.sumprod(tail, part) / math.sqrt(math.sumprod(part, part) + 1e-9)
        best = max(range(0, self._search, _COARSE), key=fit)
        return max(range(max(0, best - _COARSE + _THIN), min(self._search, best + _COARSE), _THIN), key=fit)
