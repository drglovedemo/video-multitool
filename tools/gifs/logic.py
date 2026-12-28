"""The work of GIFs & frames: the part, what can be chosen, and what will come out. No Qt, no program started here."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from pathlib import Path

from core import frames
from core.encode import limits, picture

from . import texts

ANIMATION, STILLS, SHEET = 'animation', 'stills', 'sheet'
GIF, WEBP = 'gif', 'webp'
FORMAT_NAMES = {GIF: 'GIF', WEBP: 'WebP'}          # the same in every language
THIS_FRAME, EVERY = 'frame', 'every'
PNG, JPG = 'png', 'jpg'
FOREVER, ONCE = 'forever', 'once'

# A GIF keeps each picture's time in whole hundredths of a second: only rates that fit that play as made. WebP counts in
# thousandths, so it can have a few more.
RATES = {GIF: (5.0, 10.0, 12.5, 20.0, 25.0, 50.0), WEBP: (5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 50.0)}
SIZES = (240, 320, 480, 640, 800, 1080, 0)         # the longer side in px; 0: as the video
DEFAULT_RATE = {GIF: 12.5, WEBP: 15.0}

LONGEST_ANIMATION = 120.0       # s; longer would be a huge file that plays badly everywhere
SUGGESTED_PART = 5.0            # s; what an animation takes before anything is marked
SHORTEST_PART = 0.04            # s
MOST_STILLS = 500
ACROSS, DOWN = (2, 8), (1, 10)
CELL = 400                      # px: the longer side of one frame on a contact sheet
MB = 1_000_000

DEFAULTS = {'mode': ANIMATION, 'format': GIF, 'size': 480, 'rate': DEFAULT_RATE[GIF], 'loop': FOREVER, 'limit': '',
            'which': THIS_FRAME, 'every': 5, 'picture': PNG, 'across': 4, 'down': 5}
_CHOICES = {'mode': (ANIMATION, STILLS, SHEET), 'format': (GIF, WEBP), 'size': SIZES, 'loop': (FOREVER, ONCE),
            'which': (THIS_FRAME, EVERY), 'picture': (PNG, JPG)}


def usable(saved: dict) -> dict:
    """The settings as remembered, each one that makes no sense replaced by the usual one."""
    choice = dict(DEFAULTS)
    for key, value in (saved or {}).items():
        if key in _CHOICES:
            if value in _CHOICES[key]:
                choice[key] = value
        elif key == 'limit':
            if isinstance(value, str) and read_limit(value) is not False:
                choice[key] = value
        elif key == 'rate':
            if isinstance(value, (int, float)) and 1 <= value <= 60:
                choice[key] = float(value)
        elif key in ('every', 'across', 'down') and type(value) is int:
            low, high = {'every': (1, 3600), 'across': ACROSS, 'down': DOWN}[key]
            choice[key] = min(high, max(low, value))
    return choice


def read_limit(text: str) -> int | None | bool:
    """What is typed beside "Fit under": bytes; None when nothing is (no limit); False when it is no size."""
    return limits.read_size(text, 10_000, 2000 * MB)


# ----- the part -----

@dataclass(frozen=True)
class Part:
    start: float
    end: float

    @property
    def seconds(self) -> float:
        return self.end - self.start


def length(clip) -> float:
    """How long there is something to see: the sound may go on after the picture has ended."""
    video = clip.video
    if video.seconds is None:
        return float(clip.seconds)
    return min(float(clip.seconds), video.start + video.seconds)


def part_for(clip, mode: str, marked: Part | None) -> Part:
    """What the job takes: the marked part, else the whole video, but only its first seconds for an animation."""
    if marked is not None:
        return marked
    whole = length(clip)
    return Part(0.0, min(whole, SUGGESTED_PART) if mode == ANIMATION else whole)


def mark_start(clip, mode: str, marked: Part | None, at: float) -> Part | None:
    """"Start here". The end stays when it is later, else the part runs on from here. None: nothing is left after this."""
    whole, part = length(clip), part_for(clip, mode, marked)
    at = max(0.0, at)
    if part.end - at < SHORTEST_PART:
        end = min(whole, at + SUGGESTED_PART) if mode == ANIMATION else whole
        part = Part(at, end)
    else:
        part = Part(at, part.end)
    return part if part.seconds >= SHORTEST_PART else None


def mark_end(clip, mode: str, marked: Part | None, at: float) -> Part | None:
    """"End here". The start stays when it is earlier, else the part leads up to here."""
    whole, part = length(clip), part_for(clip, mode, marked)
    at = min(whole, at)
    if at - part.start < SHORTEST_PART:
        start = max(0.0, at - SUGGESTED_PART) if mode == ANIMATION else 0.0
        part = Part(start, at)
    else:
        part = Part(part.start, at)
    return part if part.seconds >= SHORTEST_PART else None


def moved(clip, part: Part, side: str, at: float) -> Part:
    """One edge of a part dragged to ``at``; it stops before it meets the other."""
    whole = length(clip)
    if side == 'start':
        return Part(min(max(0.0, at), part.end - SHORTEST_PART), part.end)
    return Part(part.start, max(min(whole, at), part.start + SHORTEST_PART))


def typed(clip, part: Part, side: str, at: float) -> Part | None:
    """A time was typed for one side. Past the other side the part goes there and keeps its length, as far as there is room; None: no room."""
    whole = length(clip)
    at = min(whole, max(0.0, at))
    if side == 'start':
        found = Part(at, part.end if at <= part.end - SHORTEST_PART else min(whole, at + part.seconds))
    else:
        found = Part(part.start if at >= part.start + SHORTEST_PART else max(0.0, at - part.seconds), at)
    return found if found.seconds >= SHORTEST_PART else None


def ends_at(clip, stop: float):
    """The clip as long as there is something to see: half a download still names its whole length."""
    return replace(clip, seconds=stop, video=replace(clip.video, seconds=max(0.0, stop - clip.video.start)))


def shown_time(clip, seconds: float, *, cancel=None) -> float:
    """When the frame shown at this moment starts: the time a still or a sheet names, and a mark stands on."""
    track = clip.video
    seconds = max(0.0, min(seconds, frames.last_moment(clip)))
    if frames.steady(clip):
        return max(0.0, float(track.start + max(0, frames.number_at(track, seconds)) / track.fps))
    times = frames.frame_times(clip, seconds, cancel=cancel)
    before = [time for time in times if time <= seconds + frames.ROUNDING]
    return max(0.0, before[-1]) if before else seconds


def snapped(clip, seconds: float) -> float:
    """``shown_time`` where it costs nothing (an even frame rate): for marks made in the window."""
    return shown_time(clip, seconds) if frames.steady(clip) else seconds


# ----- an animation -----

def offered_rates(kind: str, clip) -> tuple[float, ...]:
    """Never more pictures a second than the video has (they would only be twins)."""
    fps = float(clip.video.fps or 30)
    return tuple(rate for rate in RATES[kind] if rate <= fps * 1.05) or RATES[kind][:1]


def rate_for(kind: str, wanted: float, clip) -> float:
    offered = offered_rates(kind, clip)
    lower = [rate for rate in offered if rate <= wanted + 0.01]
    return lower[-1] if lower else offered[0]


def size_for(clip, box: int) -> tuple[int, int]:
    """The picture's size inside ``box`` x ``box`` (0: as the video), never bigger than the video, in even numbers."""
    video = clip.video
    return picture.fitted((video.width, video.height), (box, box) if box else None)


def frame_count(seconds: float, rate: float) -> int:
    return max(1, round(seconds * rate))


def rate_words(rate: float) -> str:
    return f'{rate:g}'


# ----- stills and the contact sheet -----

def still_times(part: Part, every: int) -> list[float]:
    """The first frame of the part, then one every ``every`` seconds while still inside it."""
    count = max(1, math.ceil(part.seconds / every - 1e-6))
    return [part.start + number * every for number in range(count)]


def sheet_times(clip, part: Part, across: int, down: int) -> list[float]:
    """Evenly spread through the part, never more than it has frames."""
    fps = float(clip.video.fps or 30)
    count = min(across * down, max(1, int(part.seconds * fps + 1e-6)))
    return [part.start + at for at in frames.strip_times(part.seconds, count)]


@dataclass(frozen=True)
class Sheet:
    across: int
    down: int
    cell: tuple[int, int]
    margin: int
    gap: int
    head: int               # px above the frames: the video's name and facts
    line: int               # px under each frame: its time
    width: int
    height: int


def sheet_layout(clip, count: int, across: int) -> Sheet:
    video = clip.video
    across = min(across, count)
    down = math.ceil(count / across)
    scale = min(1.0, CELL / max(video.width, video.height))
    cell = max(2, round(video.width * scale)), max(2, round(video.height * scale))
    margin, gap, head, line = 32, 14, 80, 28
    width = max(720, 2 * margin + across * cell[0] + (across - 1) * gap)
    height = 2 * margin + head + down * (cell[1] + line) + (down - 1) * gap
    return Sheet(across, down, cell, margin, gap, head, line, width, height)


# ----- names -----

def time_name(seconds: float) -> str:
    """A time that can stand in a file's name: "0m04.50s", "1h02m03.00s"."""
    hundredths = int(max(0.0, seconds) * 100 + 0.5)
    whole, rest = divmod(hundredths, 100)
    minutes, part = divmod(whole, 60)
    hours, minutes = divmod(minutes, 60)
    text = f'{minutes}m{part:02d}.{rest:02d}s'
    return f'{hours}h{minutes:02d}m{part:02d}.{rest:02d}s' if hours else text


def stem(clip) -> str:
    return Path(clip.path).stem


def still_name(clip, at: float, kind: str) -> str:
    return f'{texts.FILE_STILL.format(name=stem(clip), time=time_name(at))}.{kind}'
