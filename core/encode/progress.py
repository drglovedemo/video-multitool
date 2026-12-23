"""One percentage and one estimate for a job made of several ffmpeg runs."""
from __future__ import annotations

import time

_SETTLED = 1.5          # s and ...
_ENOUGH = 0.01          # ... share done before an estimate is worth showing


def never_back(report):
    """``report(percent, seconds_left)`` that stands still while work is done a second time."""
    best = 0.0

    def forward(percent: float, left: float | None):
        nonlocal best
        best = max(best, percent)
        report(best, left)
    return forward if report is not None else None


class Meter:
    """``weights``: how much of the work each step is. ``report(percent, seconds_left)`` gets the whole."""

    def __init__(self, report, weights=(1.0,)):
        self._report, self._weights, self._began = never_back(report), list(weights), time.monotonic()

    def step(self, number: int):
        """The ``progress`` to give a step's own ``run`` (its estimate is for that step alone, so not used)."""
        def set_percent(percent: float, _left: float | None = None):
            if self._report is None:
                return
            share = min(100.0, max(0.0, percent)) / 100
            done = (sum(self._weights[:number]) + self._weights[number] * share) / sum(self._weights)
            elapsed = time.monotonic() - self._began
            known = elapsed >= _SETTLED and done >= _ENOUGH
            self._report(done * 100, elapsed * (1 - done) / done if known else None)
        return set_percent
