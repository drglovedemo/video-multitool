"""Saving the details of one video, or of several one after another, and what the page remembers of it. No widgets."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from core import media, tags
from core.errors import Cancelled, MultitoolError, any_file_problem
from core.proof import Unproven
from core.tags import save

from . import logic

COPY, ORIGINAL, BACK = 'copy', 'original', 'back'
OUTPUT = 'Library'


@dataclass
class Opened:
    """A chosen file, read for the panel."""
    video: logic.Video
    clip: object
    details: tags.Details
    kind: str                       # core.tags.family
    holds: frozenset
    change: dict | None             # this app's last change to it, while its old version is still there
    cover: object = None            # QImage
    pictures: int = 0               # cover pictures in it, which all go when the cover is changed
    names: int = 1                  # how many names this file has on its drive (hard links)

    @property
    def path(self) -> Path:
        return self.video.path


def open_video(video, guard, picture, cancel=None) -> Opened:
    """Everything the panel says about a file. ``picture``: makes the shown picture of a cover."""
    clip = media.read(video.path, cancel=cancel)
    details = logic.details_of(clip)[0]
    kind = tags.family(video.path)
    return Opened(video, clip, details, kind, tags.stores(kind), save.change_of(guard, video.path), picture(details.cover),
                  tags.cover_pictures(clip), os.stat(video.path).st_nlink)


@dataclass
class Several:
    """What became of the videos that were to get the same details."""
    count: int
    done: list = field(default_factory=list)            # core.tags.save.Saved
    same: int = 0                                       # originals that had these details already
    failed: list = field(default_factory=list)          # (file name, why)
    fresh: list = field(default_factory=list)           # the changed originals, read anew
    names: int = 0                                      # changed originals that have another name on their drive
    stopped: bool = False


@dataclass
class Outcome:
    """How saving ended, said in the panel until something else is done with that file."""
    kind: str                       # COPY, ORIGINAL, BACK
    saved: object = None            # core.tags.save.Saved, or core.safety.Replaced after BACK
    problem: Exception | None = None
    several: Several | None = None  # when it was more than one video

    @property
    def stopped(self) -> bool:
        return isinstance(self.problem, Cancelled)


def run(kind: str, path, given, guard, *, cancel, moved, log=lambda text: None):
    """``given``: the changes, or for BACK the change to take back. ``log`` gets the technical reason of a refusal."""
    try:
        return _run(kind, path, given, guard, cancel, moved)
    except (Unproven, tags.Unusual) as error:
        if error.why:
            log(f'Refused: {error.why}')
        raise


def _run(kind: str, path, given, guard, cancel, moved):
    if kind == COPY:
        return save.to_copy(path, given, guard, OUTPUT, cancel=cancel, moved=moved)
    if kind == ORIGINAL:
        return save.to_original(path, given, guard, OUTPUT, cancel=cancel, moved=moved)
    return save.put_back(given, guard, cancel=cancel, moved=moved)


def run_several(result: Several, kind: str, videos, given: dict, guard, *, cancel, moved, log=lambda text: None):
    """The same changes for one video after another. One that fails does not keep the others from being saved; ``result`` is filled
    as it goes. ``moved(number, share)``: which one it is at, and how far that one is."""
    for number, video in enumerate(videos, 1):
        moved(number, 0.0)
        try:
            cancel.check()
            if kind == ORIGINAL and _has_them(video.path, given):
                result.same += 1
                continue
            names = os.stat(video.path).st_nlink
            result.done.append(run(kind, video.path, given, guard, cancel=cancel, moved=lambda share, at=number: moved(at, share), log=log))
        except Cancelled:
            result.stopped = True
            return
        except MultitoolError as error:
            result.failed.append((video.path.name, str(error)))
        except OSError as error:
            result.failed.append((video.path.name, str(any_file_problem(error))))
        else:
            if kind == ORIGINAL:
                result.names += names > 1
                result.fresh.append(logic.read_video(video.path))


def _has_them(path, given: dict) -> bool:
    try:
        before = tags.read(path)
    except tags.Unusual:                        # saving says what is wrong with it
        return False
    return before.with_changes(given) == before
