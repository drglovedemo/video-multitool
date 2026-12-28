"""What a crash or a power cut left undone in Convert: written down while videos are converted (``Notes``) and offered at the next start
(``found``). No Qt; the files are core/unfinished.py's."""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass

from core import unfinished

from . import logic

PAGE = 'convert'


class Notes:
    """The videos of one queue that are still to be made. All of it may be called from any thread; ``write`` and ``done`` wait for the
    drive, so they are not for the window's thread. ``choice``: the page's choices they are made with."""

    def __init__(self, choice: dict):
        self.choice = dict(choice)
        self._lock, self._one_at_a_time = threading.Lock(), threading.Lock()
        self._rest: dict[int, tuple[str, tuple[str, ...]]] = {}      # a row's key -> its file, the folders it came in
        self._total = 0
        self._work: unfinished.Work | None = None
        self._over = False

    def put(self, key: int, path, into: tuple[str, ...] = ()):
        with self._lock:
            self._total += key not in self._rest
            self._rest[key] = os.fspath(path), tuple(into)

    def drop(self, key: int):
        """Taken off the list: it was never to be made. ``write`` afterwards."""
        with self._lock:
            self._total -= self._rest.pop(key, None) is not None

    def done(self, key: int):
        """Made, or found to be impossible."""
        with self._lock:
            found, work = self._rest.pop(key, None), self._work
        if found and work:
            work.done(found[0])

    def write(self):
        """Put on the drive what is there now, in place of what was written before."""
        with self._one_at_a_time:
            with self._lock:
                rest, total, over = dict(self._rest), self._total, self._over
            if over:
                return
            new = None
            if rest:
                new = unfinished.begin(PAGE, [path for path, _ in rest.values()], {
                    'choice': self.choice, 'total': total, 'folders': {path: list(into) for path, into in rest.values() if into}})
                if not new.noted:                   # the drive is full: what was written before is better than nothing
                    return
            with self._lock:
                old, self._work = self._work, new
                gone = [rest[key][0] for key in rest.keys() - self._rest.keys()]        # over while it was being written
            if new:
                for path in gone:
                    new.done(path)
            if old:
                old.end()

    def end(self):
        """The job is over, however it ended: there is nothing to offer."""
        with self._lock:
            self._over = True
        with self._one_at_a_time:
            if self._work:
                self._work.end()


@dataclass(frozen=True)
class Before:
    """What is left of an earlier start."""
    files: list[str]
    folders: dict[str, tuple[str, ...]]
    choice: dict
    total: int
    left: unfinished.Left

    def forget(self):
        self.left.forget()


def found() -> Before | None:
    """Another version of the app may have written it, so each part of it is looked at."""
    left = unfinished.left(PAGE)
    if left is None:
        return None
    choice, folders, total = (left.choices.get(name) for name in ('choice', 'folders', 'total'))
    folders = folders if isinstance(folders, dict) else {}
    good = {path: tuple(names) for path, names in folders.items()
            if isinstance(names, list) and all(isinstance(name, str) for name in names)}
    whole = total if isinstance(total, int) and not isinstance(total, bool) else 0
    return Before(left.files, good, logic.usable(choice if isinstance(choice, dict) else {}), max(whole, len(left.files)), left)
