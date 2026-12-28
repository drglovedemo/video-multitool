"""What a crash or a power cut left undone in Song to video: written down while videos are made and offered at the next start.
No Qt; the file itself is core/unfinished.py's."""
from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from pathlib import Path

from core import unfinished

from . import logic

PAGE = 'song_video'


def begin(orders, look: logic.Look) -> unfinished.Work:
    """``orders``: the videos of this job, each with its pictures, its part and its fades."""
    songs = {os.fspath(order.clip.path): {'pictures': [os.fspath(one.path) for one in order.pictures if one.cover is None],
                                          'start': order.start, 'end': order.end, 'fade_in': order.fade_in, 'fade_out': order.fade_out}
             for order in orders}
    return unfinished.begin(PAGE, list(songs), {'look': asdict(look), 'songs': songs})


@dataclass(frozen=True)
class Again:
    """How one song stood in the list."""
    pictures: tuple[Path, ...] = ()
    start: float = 0.0
    end: float = 0.0
    fade_in: int = 0
    fade_out: int = 0

    def onto(self, song: logic.Song):
        """The part is put back once the song was read; one that does not fit it any more is left as it is: the whole song."""
        if 0 <= self.start < self.end <= song.seconds + 0.01:
            song.start, song.end = self.start, min(self.end, song.seconds)


@dataclass(frozen=True)
class Before:
    """What is left of an earlier start."""
    songs: dict[Path, Again]
    choice: dict                    # shape, fit, colour and fades, as logic.usable gives them
    total: int
    left: unfinished.Left

    def forget(self):
        self.left.forget()


def _again(saved) -> Again:
    saved = saved if isinstance(saved, dict) else {}
    numbers = [saved.get(name) for name in ('start', 'end')]
    start, end = numbers if all(type(one) in (int, float) for one in numbers) else (0.0, 0.0)
    listed = saved.get('pictures')
    known = logic.usable(saved)
    return Again(tuple(Path(one) for one in listed if isinstance(one, str)) if isinstance(listed, list) else (), start, end,
                 known['fade_in'], known['fade_out'])


def found() -> Before | None:
    """Another version of the app may have written it, so each part of it is looked at."""
    left = unfinished.left(PAGE)
    if left is None:
        return None
    look, songs = left.choices.get('look'), left.choices.get('songs')
    songs = songs if isinstance(songs, dict) else {}
    return Before({Path(path): _again(songs.get(path)) for path in left.files}, logic.usable(look if isinstance(look, dict) else {}),
                  left.total, left)
