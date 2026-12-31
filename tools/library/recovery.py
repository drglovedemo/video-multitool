"""Edits that were not saved, kept for the case of a crash or a power cut: written down a moment after each change (``Kept``) and offered at
the next start (``found``). No Qt; the list is one of core/unfinished.py's: beside the settings, on this computer only, never in the log, and
gone as soon as the edits are saved or given up. New covers lie beside it, in a folder of their own.

    entries = [Entry(str(video.path), {'title': 'as the file has it'}, {'title': 'as it was typed', 'cover': Cover or None})]
"""
from __future__ import annotations

import hashlib
import os
import re
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from core import settings, tags, unfinished

from .edits import BOXES

PAGE = 'library'
COVERS = 'library-covers-'
FORGOTTEN_AFTER = 24 * 3600         # s: covers that belong to no list any more (a crash in the moment they were written)


@dataclass(frozen=True)
class Entry:
    path: str
    was: dict           # what the file said where it was edited, in the words of the boxes
    draft: dict         # an edit, as in edits.py
    stamp: tuple[int, int] | None = None        # size and date of the file it was typed for


class Kept:
    """The page's own notes. ``write`` waits for the drive and is for a background thread; what was given out later wins."""

    def __init__(self):
        self._lock, self._work = threading.Lock(), None
        self._newest = 0
        self._covers = _folder() / f'{COVERS}{uuid.uuid4().hex[:8]}'

    def turn(self) -> int:
        """From the window's thread, for ``write``: the order in which the changes were made."""
        self._newest += 1
        return self._newest

    def write(self, turn: int, entries: list[Entry]) -> bool:
        """In place of what was written before, which goes only when the new list is on the drive. Whether this one is there now."""
        with self._lock:
            if turn != self._newest:
                return False
            new, covers = None, set()
            if entries:
                said = {}
                for entry in entries:
                    draft = dict(entry.draft)
                    if (cover := draft.get('cover')) is not None:
                        name = self._keep(cover)
                        if name:
                            draft['cover'] = name
                            covers.add(name)
                        else:
                            del draft['cover']
                    said[entry.path] = {'was': entry.was, 'draft': draft, 'file': entry.stamp}
                new = unfinished.begin(PAGE, list(said), {'edits': said, 'covers': self._covers.name})
                if not new.noted:                       # the drive is full: what was written before is better than nothing
                    return False
            old, self._work = self._work, new
            if old is not None:
                old.end()
            _empty(self._covers, keep=covers)
            return True

    def _keep(self, cover: tags.Cover) -> str:
        """The cover in a file of its own; its name, or '' when that is not possible."""
        name = hashlib.sha256(cover.data).hexdigest()[:24]
        place = self._covers / name
        try:
            if place.is_file() and place.stat().st_size == len(cover.data):
                return name
            self._covers.mkdir(parents=True, exist_ok=True)
            with open(place, 'wb') as out:
                out.write(cover.data)
                out.flush()
                os.fsync(out.fileno())
            return name
        except OSError:
            return ''

    def end(self):
        """Nothing is left to keep: saved, or given up."""
        self.turn()
        with self._lock:
            if self._work is not None:
                self._work.end()
                self._work = None
            _empty(self._covers)


@dataclass(frozen=True)
class Before:
    """What an earlier start left."""
    entries: list[Entry]
    left: unfinished.Left
    covers: Path | None

    def forget(self):
        self.left.forget()
        if self.covers is not None:
            _empty(self.covers)


def found() -> Before | None:
    """Another version of the app may have written it, so each part of it is looked at."""
    left = unfinished.left(PAGE)
    name = left.choices.get('covers') if left else None
    covers = _folder() / name if isinstance(name, str) and re.fullmatch(COVERS + '[0-9a-f]{8}', name) else None
    _sweep(spare=covers)
    if left is None:
        return None
    edits = left.choices.get('edits')
    entries = [entry for path in left.files if (entry := _entry(path, edits.get(path) if isinstance(edits, dict) else None, covers))]
    if not entries:
        left.forget()
        return None
    return Before(entries, left, covers)


def _entry(path: str, said, covers: Path | None) -> Entry | None:
    if not isinstance(said, dict) or not isinstance(said.get('was'), dict) or not isinstance(said.get('draft'), dict):
        return None
    was, draft = ({name: value[:tags.model.MOST_LETTERS] for name, value in part.items() if name in BOXES and isinstance(value, str)}
                  for part in (said['was'], said['draft']))
    if 'cover' in said['draft']:
        name = said['draft']['cover']
        if name is None:
            draft['cover'] = None
        elif isinstance(name, str) and covers is not None and re.fullmatch('[0-9a-f]{24}', name):
            try:
                draft['cover'] = tags.cover_of((covers / name).read_bytes())
            except (OSError, tags.BadDetail):
                pass                                    # the words come back without it
    stamp = said.get('file')
    good = isinstance(stamp, list) and [type(value) for value in stamp] == [int, int]
    return Entry(path, was, draft, tuple(stamp) if good else None) if draft else None


def _folder() -> Path:
    return settings.config_path().parent / unfinished.FOLDER


def _empty(folder: Path, keep=frozenset()):
    """Take out the covers nobody needs, and the folder when it is empty. Nothing else is ever in it."""
    try:
        for file in list(folder.iterdir()):
            if re.fullmatch('[0-9a-f]{24}', file.name) and file.name not in keep:
                file.unlink(missing_ok=True)
        if not keep:
            folder.rmdir()
    except OSError:
        pass


def _sweep(spare: Path | None):
    for folder in _folder().glob(COVERS + '*'):
        try:
            if folder != spare and time.time() - folder.stat().st_mtime > FORGOTTEN_AFTER:
                _empty(folder)
        except OSError:
            continue
