"""The work of Trim: the marked parts, the ruler, and saving. No Qt."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from pathlib import Path

from core import encode, frames, words
from core.encode import cut, limits, presets
from core.errors import Cancelled, MultitoolError, any_file_problem

from . import texts

EXACT, LOSSLESS = 'exact', 'lossless'
SEPARATE, TOGETHER, CUT_OUT = 'separate', 'together', 'cut_out'         # what the marked parts become
DEFAULTS = {'how': EXACT}
SHORTEST = 0.1          # s
SHORTEST_PIECE = 0.5    # s, of a video split into equal ones
MOST_PIECES = 100       # the strip cannot show more in a way that makes sense
SMALLEST, LARGEST = 100_000, 100_000 * limits.MB        # bytes one can ask for
SAME = 0.02             # s: a lossless cut that starts this close to the mark starts at the mark


@dataclass(frozen=True)
class Part:
    start: float
    end: float

    @property
    def seconds(self) -> float:
        return self.end - self.start


class Parts:
    """The marked parts of a video of ``length`` seconds: in order, never overlapping."""

    def __init__(self, length: float):
        self.length = length
        self.all: list[Part] = []

    def __len__(self):
        return len(self.all)

    def __iter__(self):
        return iter(self.all)

    def __getitem__(self, number: int) -> Part:
        return self.all[number]

    def at(self, seconds: float) -> int | None:
        """The number of the part this moment is in."""
        return next((n for n, part in enumerate(self.all) if part.start <= seconds <= part.end), None)

    def start_here(self, seconds: float) -> int | None:
        """"Start part here": inside a part its start moves here; else a new part goes from here to the next one, or to the
        end. None: no room."""
        number = self.at(seconds)
        if number is not None and seconds < self.all[number].end:
            return number if self.move(number, start=seconds) else None
        end = next((part.start for part in self.all if part.start > seconds), self.length)
        return self._add(Part(seconds, end))

    def end_here(self, seconds: float) -> int | None:
        """"End part here": inside a part its end moves here; after one that part grows until here; before all of them a new
        part goes from the beginning until here."""
        before = [number for number, part in enumerate(self.all) if part.start < seconds]
        if before:
            return before[-1] if self.move(before[-1], end=seconds) else None
        return self._add(Part(0.0, seconds))

    def _add(self, part: Part) -> int | None:
        if part.seconds < SHORTEST:
            return None
        self.all.append(part)
        self.all.sort(key=lambda p: p.start)
        return self.all.index(part)

    def move(self, number: int, *, start: float | None = None, end: float | None = None) -> bool:
        """Move one side of a part; it stops at its neighbours. False when the part would become too short."""
        part = self.all[number]
        low = self.all[number - 1].end if number else 0.0
        high = self.all[number + 1].start if number + 1 < len(self.all) else self.length
        moved = Part(part.start if start is None else min(max(start, low), high),
                     part.end if end is None else min(max(end, low), high))
        if moved.seconds < SHORTEST:
            return False
        self.all[number] = moved
        return True

    def put(self, number: int, side: str, seconds: float) -> int | None:
        """A time was typed for one side of a part: unlike a dragged one it may be anywhere. Where the other side would be on the wrong side of
        it, or another part in between, the part moves there and keeps its length as far as there is room. The part's number then; None
        when another part is there."""
        part = self.all[number]
        before = self.all[number - 1].end if number else 0.0
        after = self.all[number + 1].start if number + 1 < len(self.all) else self.length
        if (before <= seconds <= part.end - SHORTEST) if side == 'start' else (part.start + SHORTEST <= seconds <= after):
            self.move(number, **{side: seconds})
            return number
        others = self.all[:number] + self.all[number + 1:]
        low = max((other.end for other in others if other.start < seconds), default=0.0)
        high = min((other.start for other in others if other.end > seconds), default=self.length)
        if side == 'start':
            moved = Part(seconds, min(high, seconds + part.seconds))
        else:
            moved = Part(max(low, seconds - part.seconds), seconds)
        if not low <= seconds <= high or moved.seconds < SHORTEST:
            return None
        self.all = sorted([*others, moved], key=lambda p: p.start)
        return self.all.index(moved)

    def remove(self, number: int):
        del self.all[number]

    def marks(self) -> list[float]:
        return sorted({0.0, self.length, *(edge for part in self.all for edge in (part.start, part.end))})

    def mark_before(self, seconds: float) -> float:
        return max((mark for mark in self.marks() if mark < seconds - SAME), default=0.0)

    def mark_after(self, seconds: float) -> float:
        return min((mark for mark in self.marks() if mark > seconds + SAME), default=self.length)


def wanted(parts, way: str, length: float) -> list[Part]:
    """What is saved, in the video's order: the marked parts, or everything but them."""
    if way != CUT_OUT:
        return list(parts)
    kept, spot = [], 0.0
    for part in [*parts, Part(length, length)]:
        if part.start - spot >= SHORTEST:
            kept.append(Part(spot, part.start))
        spot = part.end
    return kept


def pieces(clip, length: float, *, every: float | None = None, into: int | None = None) -> list[Part]:
    """The whole video in pieces of ``every`` seconds (the last one shorter), or ``into`` so many equal ones. Too many: only their number counts."""
    count = into or math.ceil(length / every - 1e-6)
    edges = [length * number / into if into else every * number for number in range(1, count)]
    edges = [0.0, *(nearest_frame(clip, edge + 0.001) if frames.steady(clip) else edge for edge in edges), length]
    found = [Part(start, end) for start, end in zip(edges, edges[1:])]
    if len(found) > 1 and found[-1].seconds < min(SHORTEST_PIECE, found[0].seconds / 2):        # a leftover nobody wants as a file
        found[-2:] = [Part(found[-2].start, length)]
    return found


def real_start(clip, part: Part, keyframes: list[float] | None) -> float | None:
    """Where a lossless cut of this part starts; None while the places are not known, or when there is none."""
    if not keyframes:
        return None
    try:
        return cut.cut_plan(clip, part.start, part.end, keyframes)[0]
    except MultitoolError:
        return None


def nearest_frame(clip, seconds: float) -> float:
    """The start of the frame shown at this moment, where the frame rate is even; so that a mark is a frame."""
    if not frames.steady(clip):
        return seconds
    track = clip.video
    return float(track.start + max(0, frames.number_at(track, seconds)) / track.fps)


STEPS = (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200)


def ticks(length: float, width: float, room: float = 72) -> list[int]:
    """The seconds the ruler names: round numbers, at least ``room`` px apart."""
    if length <= 0 or width <= 0:
        return [0]
    step = next((step for step in STEPS if step / length * width >= room), STEPS[-1])
    return list(range(0, int(length) + 1, step))


def exact_settings(clip) -> encode.Settings:
    """An exact cut is made anew: at high quality, in the original's own kind of file where that plays widely, and in H.265 when
    the original is (it keeps HDR)."""
    suffix = Path(clip.path).suffix.lower()
    return encode.Settings(format={'.mov': 'mov', '.mkv': 'mkv'}.get(suffix, 'mp4'),
                           codec='hevc' if clip.video.codec == 'hevc' else 'h264', quality='high', sound_kbps=256)


def read_limit(text: str) -> int | None | bool:
    """What is typed beside "Fit under": bytes; None when nothing is (no limit); False when it is no size."""
    return limits.read_size(text, SMALLEST, LARGEST)


def settings_for(clip, limit: int | None) -> encode.Settings:
    """With a size: as Convert's "Smaller", an MP4 that plays everywhere, for it is made to be sent."""
    return exact_settings(clip) if limit is None else replace(presets.smaller(), fit_bytes=limit, stay='')


def names(clip, count: int, way: str = SEPARATE) -> list[str]:
    stem = Path(clip.path).stem
    if way != SEPARATE:
        return [(texts.FILE_TOGETHER if way == TOGETHER else texts.FILE_CUT_OUT).format(name=stem)]
    if count == 1:
        return [texts.FILE_ONE.format(name=stem)]
    return [texts.FILE_MANY.format(name=stem, number=number) for number in range(1, count + 1)]


@dataclass(frozen=True)
class Outcome:
    """What became of the parts: ``made[n]`` is an encode.Made or the MultitoolError that stopped that part. One video of them all: one."""
    made: tuple
    way: str = SEPARATE

    @property
    def saved(self) -> list:
        return [one for one in self.made if isinstance(one, encode.Made)]

    @property
    def problems(self) -> list:
        return [(number, one) for number, one in enumerate(self.made, 1) if isinstance(one, Exception)]


def save(job, clip, parts: list[Part], how: str, keyframes, guard, folder: str, moved, made: list | None = None, limit: int | None = None) -> Outcome:
    """The job: every part its own file. ``moved(number, percent, seconds_left)`` for the part being saved. ``limit``: bytes for each, exact
    cuts only. ``made``: gets every part's outcome as it comes, so what is saved is known after a Stop too."""
    whole = sum(part.seconds for part in parts)
    before, made = 0.0, [] if made is None else made
    for number, (part, name) in enumerate(zip(parts, names(clip, len(parts)))):
        def progress(percent, left=None, number=number, part=part, before=before):
            moved(number, percent, left)
            job.report(min(99.0, (before + part.seconds * percent / 100) / whole * 100))
        job.token.check()
        progress(0.0)

        def one(part=part, name=name, progress=progress):
            if how == LOSSLESS:
                return cut.cut_lossless(clip, part.start, part.end, guard, folder, name, keyframes=keyframes,
                                        progress=progress, cancel=job.token, log=job.log)
            settings = replace(settings_for(clip, limit), start=part.start, end=part.end)
            return encode.make(clip, settings, guard, folder, name, progress=progress, cancel=job.token, log=job.log)
        made.append(_tried(one))
        before += part.seconds
    outcome = Outcome(tuple(made))
    job.report(message=summary(outcome))
    return outcome


def save_together(job, clip, parts: list[Part], way: str, guard, folder: str, moved, limit: int | None = None) -> Outcome:
    """The job: one video of these ``parts``. ``moved(None, percent, seconds_left)``."""
    def progress(percent, left=None):
        moved(None, percent, left)
        job.report(min(99.0, percent))
    settings, (name,) = settings_for(clip, limit), names(clip, 1, way)
    more = dict(progress=progress, cancel=job.token, log=job.log)
    progress(0.0)

    def one():
        if len(parts) == 1:                 # nothing to put together: an exact cut keeps subtitles and chapters too
            return encode.make(clip, replace(settings, start=parts[0].start, end=parts[0].end), guard, folder, name, **more)
        return encode.make_parts(clip, [(part.start, part.end) for part in parts], settings, guard, folder, name, **more)
    outcome = Outcome((_tried(one),), way)
    job.report(message=summary(outcome))
    return outcome


def _tried(work):
    """What the work made, or the problem as a sentence. A Stop goes on up."""
    try:
        return work()
    except Cancelled:
        raise
    except MultitoolError as error:
        return error
    except OSError as error:
        return any_file_problem(error)


def summary(outcome: Outcome) -> str:
    if not outcome.made:                    # stopped before anything was saved
        return texts.STOPPED
    if outcome.way != SEPARATE:
        return (texts.SAVED_TOGETHER.format(length=words.clock(outcome.saved[0].seconds)) if outcome.saved else str(outcome.made[0]))
    if outcome.problems:
        return texts.SAVED_SOME.format(saved=len(outcome.saved), failed=len(outcome.problems))
    return texts.SAVED.format(count=len(outcome.saved))


def line(number: int | None, count: int, left: float | None) -> str:
    """For the bottom bar. ``number`` None: one video of all."""
    text = (texts.STATUS_TOGETHER if number is None else texts.STATUS_ONE if count == 1 else
            texts.STATUS_MANY.format(number=number + 1, count=count))
    return f'{text} {words.about_left(left)}'.rstrip()
