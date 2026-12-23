"""The Player's queue and what is remembered of it. No Qt, no files opened."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path

from core import media

OFF, ALL, ONE = REPEATS = ('off', 'all', 'one')
SPEEDS = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0)
SKIP, LEAP = 5, 30                  # seconds the arrow keys go
LOUDER = 5                          # percent a key changes the volume
START_AGAIN = 3                     # "previous" within the first seconds goes to the file before, later to this one's start
MOST_REMEMBERED = 2000              # files

DEFAULTS = {'volume': 100, 'muted': False, 'repeat': OFF, 'shuffle': False, 'queue': [], 'current': -1, 'position': 0.0,
            'equalizer': False, 'gains': [0.0] * 10, 'small': []}

# Gains in dB for core.playback.equalizer.BANDS.
PRESETS = {'flat': (0,) * 10, 'voices': (-4, -3, -2, 0, 3, 4, 4, 2, 0, -2), 'bass': (6, 5, 4, 2, 0, 0, 0, 0, 0, 0),
           'treble': (0, 0, 0, 0, 0, 0, 1, 3, 5, 6), 'night': (-8, -6, -3, 0, 2, 3, 3, 1, 0, -2)}
OWN = 'own'

_numbers = count(1)


@dataclass(eq=False)
class Entry:
    """One file in the queue. ``problem``: why it cannot be played, as a sentence; ``gone``: it is not where it was."""
    path: Path
    seconds: float | None = None
    problem: str = ''
    gone: bool = False
    looked: bool = False                # it was read since the app started
    number: int = field(default_factory=lambda: next(_numbers))

    @property
    def name(self) -> str:
        return self.path.name


class Queue:
    def __init__(self):
        self.entries: list[Entry] = []
        self.current: Entry | None = None
        self.repeat = OFF
        self.shuffle = False
        self._next_place = 0            # where to go on when the current file was taken out
        self._played: list[Entry] = []  # in this order, for "previous" while shuffled
        self._random = random.Random()

    def __len__(self) -> int:
        return len(self.entries)

    @property
    def place(self) -> int:
        """The current file's place in the queue, or -1."""
        return self.entries.index(self.current) if self.current is not None else -1

    def add(self, paths, after: Entry | None = None) -> tuple[list[Entry], list[Entry]]:
        """Each file is in the queue once. Returns the new entries and those that were there already."""
        known = media.Places((entry.path, entry) for entry in self.entries)
        new, already = [], []
        for path in paths:
            found = known.get(path)
            if found is None:
                entry = Entry(Path(path))
                known.add(path, entry)
                new.append(entry)
            elif found not in new:
                already.append(found)
        at = self.entries.index(after) + 1 if after in self.entries else len(self.entries)
        self.entries[at:at] = new
        return new, already

    def choose(self, entry: Entry):
        self.current = entry
        if not self._played or self._played[-1] is not entry:
            self._played.append(entry)

    def remove(self, entries) -> bool:
        """True: the current one was among them. Going on then starts at the file that followed it."""
        gone = [entry for entry in entries if entry in self.entries]
        was_current = self.current in gone
        if was_current:
            place = self.place
            self._next_place = sum(entry not in gone for entry in self.entries[:place])
            self.current = None
        self.entries = [entry for entry in self.entries if entry not in gone]
        self._played = [entry for entry in self._played if entry not in gone]
        return was_current

    def clear(self):
        self.entries, self._played, self.current, self._next_place = [], [], None, 0

    def move(self, entries, to: int):
        """Put these, in the order they have, before the file that is at place ``to`` now."""
        moved = [entry for entry in self.entries if entry in entries]
        before = [entry for entry in self.entries[:to] if entry not in moved]
        after = [entry for entry in self.entries[to:] if entry not in moved]
        self.entries = before + moved + after

    def play_next(self, entries):
        """Put these right after the current file."""
        others = [entry for entry in entries if entry is not self.current]
        self.move(others, self.place + 1 if self.current is not None else self._next_place)

    def following(self, *, by_itself: bool = False) -> Entry | None:
        """What comes after the current file. ``by_itself``: it has ended, so "repeat one" counts."""
        if not self.entries:
            return None
        if by_itself and self.repeat == ONE and self.current is not None:
            return self.current
        if self.shuffle:
            left = [entry for entry in self.entries if entry not in self._played and not self._bad(entry)]
            if not left and (self.repeat == ALL or not by_itself):
                self._played = [self.current] if self.current is not None else []
                left = [entry for entry in self.entries if entry is not self.current and not self._bad(entry)]
                if not left and self.repeat == ALL and self.current is not None and not self._bad(self.current):
                    return self.current         # the only one there is
            return self._random.choice(left) if left else None
        place = self.place + 1 if self.current is not None else self._next_place
        order = self.entries[place:] + (self.entries[:place] if self.repeat == ALL else [])
        return next((entry for entry in order if not self._bad(entry)), None)

    def before(self) -> Entry | None:
        if self.shuffle:
            earlier = self._played[:-1] if self._played and self._played[-1] is self.current else self._played
            if not earlier:
                return None
            self._played = earlier[:-1]             # ``choose`` puts it back
            return earlier[-1]
        place = self.place if self.current is not None else self._next_place
        order = list(reversed(self.entries[:place])) + (list(reversed(self.entries[place:])) if self.repeat == ALL else [])
        return next((entry for entry in order if not self._bad(entry)), None)

    @staticmethod
    def _bad(entry: Entry) -> bool:
        return entry.gone or bool(entry.problem)

    # ----- between two starts -----

    def saved(self) -> dict:
        kept = self.entries[:MOST_REMEMBERED]
        return {'queue': [[str(entry.path), entry.seconds] for entry in kept],
                'current': kept.index(self.current) if self.current in kept else -1,
                'repeat': self.repeat, 'shuffle': self.shuffle}

    def restore(self, saved: dict):
        """From the settings, which somebody may have edited: what does not fit is left out."""
        self.clear()
        lines, current = saved.get('queue'), saved.get('current')
        for place, line in enumerate(lines if isinstance(lines, list) else []):
            if isinstance(line, list) and len(line) == 2 and isinstance(line[0], str) and line[0]:
                entry = Entry(Path(line[0]), seconds_of(line[1]))
                self.entries.append(entry)
                if place == current and type(current) is int:
                    self.choose(entry)
        self.repeat = saved.get('repeat') if saved.get('repeat') in REPEATS else OFF
        self.shuffle = saved.get('shuffle') is True


def seconds_of(value) -> float | None:
    good = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0
    return float(value) if good else None


def percent_of(value) -> int:
    seconds = seconds_of(value)
    return 100 if seconds is None else min(100, round(seconds))


def preset_of(gains) -> str:
    """The name of the preset these gains are, or ``OWN``."""
    values = [float(gain) for gain in gains]
    return next((name for name, preset in PRESETS.items() if values == [float(gain) for gain in preset]), OWN)


def speed_text(speed: float) -> str:
    return f'{speed:g}×'
