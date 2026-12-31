"""The listening volume as numbers (no Qt): how loud a place of the slider is, and how the volume is saved.

It is one volume for the whole app. It stands in the Player's own section of the settings, where every version has had it, so it is the
same after going back to an older one."""
from __future__ import annotations

import math

LOUDER = 5                          # percent a key changes the volume
SCALE = 1                           # how a saved volume is meant; a file without it is from before the slider followed the ear
DEFAULTS = {'volume': 100, 'volume_scale': 0, 'muted': False}


def percent_of(value) -> int:
    good = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0
    return min(100, round(value)) if good else 100


def loudness(percent: float) -> float:
    """How loud the sound is made (0 to 1) for a place of the slider, so that every step of it is heard as the same step. Sent as it is, nearly
    all of the change would lie in the slider's lowest quarter."""
    share = percent / 100
    return 1.0 if share >= 0.99 else -math.log(1 - share) / math.log(100)


def volume_from_before(percent: int) -> int:
    """The place of the slider that sounds as this one did when it was sent as it is."""
    return min(100, round(100 * (1 - 100 ** (-percent / 100)) / 0.99))


def read(saved: dict) -> tuple[int, bool]:
    """(the volume, whether the sound is off) of a section of the settings, whatever stands there."""
    volume = percent_of(saved.get('volume'))
    return volume if saved.get('volume_scale') == SCALE else volume_from_before(volume), saved.get('muted') is True


def to_save(volume: int, muted: bool) -> dict:
    return {'volume': volume, 'volume_scale': SCALE, 'muted': muted}
