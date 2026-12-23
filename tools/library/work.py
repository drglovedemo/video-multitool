"""Saving one video's details, and what the page remembers of it. No widgets."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from core import media, tags
from core.errors import Cancelled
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
class Outcome:
    """How saving ended, said in the panel until something else is done with that file."""
    kind: str                       # COPY, ORIGINAL, BACK
    saved: object = None            # core.tags.save.Saved, or core.safety.Replaced after BACK
    problem: Exception | None = None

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
