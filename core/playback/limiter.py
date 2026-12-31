"""Keeps loud moments under full scale without bending them: it looks a few milliseconds ahead and turns the sound down smoothly
before the loud part arrives, then lets it come back. No Qt; sound is an ``array('f')`` of stereo samples (left, right, left...).

- The sound is looked at in blocks of ``BLOCK`` samples. Each says how many dB less it needs; left and right are turned down alike.
- **Before:** a block is turned down by the mean of what the last few blocks saw coming, each looking ``AHEAD`` blocks on. So the way down is a
  slope that has arrived when the loud block does, and nothing ever comes out above ``CEILING``.
- **After:** the level stays for ``HOLD`` (longer than half a wave of the lowest bass, which would make it wobble), then comes back within
  ``FAST``. What a song needs all the time is remembered over ``SLOW`` and not given back between two beats.
- It keeps the last few milliseconds back to look ahead (``held``). Quiet sound passes unchanged, and costs next to nothing.
"""
from __future__ import annotations

import math
from array import array
from collections import deque
from itertools import repeat
from operator import mul

CEILING = 0.95                  # room is left for peaks between the samples
BLOCK = 64                      # samples looked at together (1.3 ms)
AHEAD = 4                       # blocks (5.3 ms)
HOLD, FAST, SLOW = 0.020, 0.12, 1.0         # seconds
_NOTHING = 0.001                # dB: less is no turning down at all
_WIDE = 2 * BLOCK
_UP = [number / BLOCK for number in range(1, BLOCK + 1) for _ in range(2)]


class Limiter:
    """For one stream; from one thread."""

    held = AHEAD * BLOCK        # samples kept back once it runs

    def __init__(self, rate: int):
        step = BLOCK / rate
        self._hold_for = math.ceil(HOLD / step)
        self._fast, self._slowly = 1 - math.exp(-step / FAST), 1 - math.exp(-step / SLOW)
        self.reset()

    def reset(self):
        """Another place in the file: forget the sound before it."""
        self._sound = array('f')                        # kept back; begins with a block
        self._needs: deque[float] = deque()             # dB, of each whole block of it
        self._seen: deque[float] | None = None          # what the last blocks handed out saw coming; None: at the very start
        self._level = self._usual = 0.0                 # dB: now, and what the song needs all the time
        self._hold = 0
        self._gain = 1.0                                # at the end of the last block handed out

    @property
    def inside(self) -> int:
        """Samples taken in that have not come out yet."""
        return len(self._sound) // 2

    def process(self, sound: array) -> array:
        """Takes in any amount; gives back whole blocks. How the sound is cut into pieces makes no difference."""
        waiting, needs = self._sound, self._needs
        known = len(needs)
        waiting.extend(sound)
        whole = len(waiting) // _WIDE
        if whole > known:
            fresh = waiting[known * _WIDE:whole * _WIDE]
            if max(max(fresh), -min(fresh)) <= CEILING:
                needs.extend(repeat(0.0, whole - known))
            else:
                for at in range(0, len(fresh), _WIDE):
                    block = fresh[at:at + _WIDE]
                    peak = max(max(block), -min(block))
                    needs.append(20 * math.log10(peak / CEILING) if peak > CEILING else 0.0)
        ready = whole - AHEAD
        if ready <= 0:
            return array('f')
        made = waiting[:ready * _WIDE]
        del waiting[:ready * _WIDE]
        if not self._level and not any(needs) and not any(self._seen or ()):         # nothing to do, as most of the time
            for _ in range(ready):
                needs.popleft()
            self._seen = self._seen or deque([0.0] * AHEAD, AHEAD)
            self._usual, self._gain = 0.0, 1.0
            return made
        for at in range(0, len(made), _WIDE):
            before, now = self._next_gain()
            if before == now == 1.0:
                continue
            gains = repeat(now) if before == now else [before + (now - before) * part for part in _UP]
            made[at:at + _WIDE] = array('f', map(mul, made[at:at + _WIDE], gains))
        return made

    def _next_gain(self) -> tuple[float, float]:
        """The factor at the start and at the end of the next block."""
        needs = self._needs
        need = self._come_back(max(needs[number] for number in range(AHEAD + 1)) if len(needs) > AHEAD else max(needs))
        needs.popleft()
        if self._seen is None:                  # the first sample already may be too loud
            self._seen, self._gain = deque([need] * AHEAD, AHEAD), 10 ** (need / -20)
        self._seen.append(need)
        less, before = sum(self._seen) / AHEAD, self._gain
        self._gain = 10 ** (less / -20) if less >= _NOTHING else 1.0
        return before, self._gain

    def _come_back(self, need: float) -> float:
        self._usual += (need - self._usual) * self._slowly
        if need >= self._level:
            self._level, self._hold = need, self._hold_for
        elif self._hold:
            self._hold -= 1
        else:
            self._level += (max(need, min(self._usual, self._level)) - self._level) * self._fast
            if self._level < _NOTHING:
                self._level = 0.0
        if not self._level:
            self._usual = 0.0
        return self._level
