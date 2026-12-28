"""The Player's queue and what is remembered of it. No Qt, no files opened."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path

from core import media
from core.folders import natural_key
from core.subtitles.files import language_of, short

OFF, ALL, ONE = REPEATS = ('off', 'all', 'one')
SPEEDS = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0)
SKIP, LEAP = 5, 30                  # seconds the arrow keys go
LAST = 5                            # seconds before the end the End key goes to
LOUDER = 5                          # percent a key changes the volume
START_AGAIN = 3                     # "previous" within the first seconds goes to the file before, later to this one's start
MOST_REMEMBERED = 2000              # files
MOST_UNDONE = 50                    # changes of the queue that can be taken back
VOLUME_SCALE = 1                    # how a saved volume is meant; a file without it is from before the slider followed the ear

DEFAULTS = {'volume': 100, 'muted': False, 'repeat': OFF, 'shuffle': False, 'queue': [], 'current': -1, 'position': 0.0,
            'volume_scale': 0, 'speed': 1.0, 'language': {}, 'folder': False, 'media_keys': True, 'equalizer': False, 'gains': [0.0] * 10,
            'own': {}, 'small': []}

# Gains in dB for core.playback.equalizer.BANDS.
PRESETS = {'flat': (0,) * 10, 'voices': (-4, -3, -2, 0, 3, 4, 4, 2, 0, -2), 'bass': (6, 5, 4, 2, 0, 0, 0, 0, 0, 0),
           'treble': (0, 0, 0, 0, 0, 0, 1, 3, 5, 6), 'night': (-8, -6, -3, 0, 2, 3, 3, 1, 0, -2)}
OWN = 'own'
LONGEST_NAME = 40                   # letters: of an equalizer setting somebody named

_numbers = count(1)


@dataclass(eq=False)
class Entry:
    """One file in the queue. ``problem``: why it cannot be played, as a sentence; ``gone``: it is not where it was."""
    path: Path
    seconds: float | None = None
    problem: str = ''
    gone: bool = False
    looked: bool = False                # it was read since the app started
    words: list = field(default_factory=list)       # subtitle files: those beside it, and those somebody chose for it
    chosen_words: Path | None = None    # the one of them somebody chose
    after: tuple = ()                   # the videos that follow it in its folder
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
        gone = set(entries)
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
        chosen = set(entries)
        moved = [entry for entry in self.entries if entry in chosen]
        before = [entry for entry in self.entries[:to] if entry not in chosen]
        after = [entry for entry in self.entries[to:] if entry not in chosen]
        self.entries = before + moved + after

    def sort(self):
        self.entries.sort(key=lambda entry: natural_key(entry.path)[::-1])      # by name; the same names by folder

    def put(self, entries):
        """The queue as it was before a change. The current file stays when it is among them."""
        self.entries = list(entries)
        there = set(self.entries)
        self._played = [entry for entry in self._played if entry in there]
        if self.current not in there:
            self.current, self._next_place = None, 0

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
        start = 0
        if len(self.entries) > MOST_REMEMBERED and self.current is not None:       # those around the one that is open
            start = min(max(0, self.place - MOST_REMEMBERED // 2), len(self.entries) - MOST_REMEMBERED)
        kept = self.entries[start:start + MOST_REMEMBERED]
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


class History:
    """What the queue was like before each change, and after those that were taken back."""

    def __init__(self):
        self._before, self._after = [], []

    def note(self, state):
        self._before = [*self._before[1 - MOST_UNDONE:], state]
        self._after = []

    def can(self, way: int) -> bool:
        return bool(self._before if way < 0 else self._after)

    def go(self, way: int, now):
        """``way``: -1 back, 1 forward again. ``now`` is what is left behind."""
        here, there = (self._before, self._after) if way < 0 else (self._after, self._before)
        there.append(now)
        return here.pop()


def seconds_of(value) -> float | None:
    good = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0
    return float(value) if good else None


def percent_of(value) -> int:
    seconds = seconds_of(value)
    return 100 if seconds is None else min(100, round(seconds))


def loudness(percent: float) -> float:
    """How loud the sound is made (0 to 1) for a place of the slider, so that every step of it is heard as the same step. Sent as it is, nearly
    all of the change would lie in the slider's lowest quarter."""
    share = percent / 100
    return 1.0 if share >= 0.99 else -math.log(1 - share) / math.log(100)


def volume_from_before(percent: int) -> int:
    """The place of the slider that sounds as this one did when it was sent as it is."""
    return min(100, round(100 * (1 - 100 ** (-percent / 100)) / 0.99))


def speed_of(value) -> float:
    return value if value in SPEEDS and not isinstance(value, bool) else 1.0


def chapters_of(clip) -> list[tuple[float, str]]:
    """(when it starts, its name or '') of each chapter; none when there is only one."""
    found = []
    for chapter in clip.info.get('chapters', []) if clip is not None else ():
        start = seconds_of(_number_of(chapter.get('start_time')))
        if start is not None and start < (clip.seconds or math.inf):
            found.append((start, str((chapter.get('tags') or {}).get('title', '')).strip()))
    return sorted(found) if len(found) > 1 else []


def _number_of(text) -> float | None:
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


NO_WORDS = 'off'                    # the language of who chose no subtitles


def words_for(clip, files, wanted: str | None, app: str):
    """Which subtitles a video starts with: the number of a track in it, one of ``files`` beside it, or None. ``wanted``: the language chosen by
    hand last (as ``short`` writes it), or NO_WORDS. Else the file somebody put beside the video, else what the video itself asks for; ``app``: the app's language."""
    if clip.video is None or wanted == NO_WORDS:
        return None
    tracks = [(number, track) for number, track in enumerate(clip.subtitles) if track.text]
    if wanted:
        found = [path for path in files if language_of(path) == wanted] + [number for number, track in tracks if short(track.language) == wanted]
        if found:
            return found[0]
    if files:
        return next((path for path in files if language_of(path) == short(app)), files[0])
    asked = {stream.get('index'): stream.get('disposition') or {} for stream in clip.info.get('streams', [])}
    for mark in ('forced', 'default'):
        found = [number for number, track in tracks if asked.get(track.index, {}).get(mark)]
        if found:
            return found[0]
    return None


def preset_of(gains) -> str:
    """The name of the preset these gains are, or ``OWN``."""
    values = [float(gain) for gain in gains]
    return next((name for name, preset in PRESETS.items() if values == [float(gain) for gain in preset]), OWN)


def own_presets(saved) -> dict[str, list[float]]:
    """From the settings: what does not fit is left out."""
    return {name[:LONGEST_NAME]: [float(gain) for gain in gains] for name, gains in (saved.items() if isinstance(saved, dict) else ())
            if name.strip() and isinstance(gains, list) and len(gains) == len(PRESETS['flat'])
            and all(isinstance(gain, (int, float)) and not isinstance(gain, bool) and -12 <= gain <= 12 for gain in gains)}


def own_name(gains, own: dict) -> str:
    """The name somebody gave to these gains, or ''."""
    return next((name for name, kept in own.items() if list(kept) == list(gains)), '')


def speed_text(speed: float) -> str:
    return f'{speed:g}×'
