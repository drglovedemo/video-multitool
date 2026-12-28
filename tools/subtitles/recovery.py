"""Lines that are in no file yet, kept for the case of a crash or a power cut: written down a moment after each change (``Kept``) and
offered at the next start (``found``). No Qt; the files are core/unfinished.py's: beside the settings, on this computer only, never in
the log. They are gone as soon as the lines are saved or given up."""
from __future__ import annotations

import re
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path

from core import settings, unfinished
from core.subtitles.cues import Cue

PAGE = 'subtitles'
MOST_LINES = 100_000


@dataclass(frozen=True)
class Draft:
    """One list of lines. ``name``: what it is called on the page."""
    name: str
    language: str
    cues: tuple[Cue, ...]


class Kept:
    """The page's own notes. ``write`` waits for the drive and is for a background thread; what was given out later wins."""

    def __init__(self):
        self._lock, self._work = threading.Lock(), None
        self._newest = 0

    def turn(self) -> int:
        """From the window's thread, for ``write``: the order in which the changes were made."""
        self._newest += 1
        return self._newest

    def write(self, turn: int, video: Path, drafts: tuple[Draft, ...]):
        """In place of what was written before, which goes only when the new one is on the drive."""
        with self._lock:
            if turn != self._newest:
                return
            old, new = self._work, unfinished.begin(f'{PAGE}_{uuid.uuid4().hex[:8]}', [video], {'lists': [
                {'name': draft.name, 'language': draft.language, 'lines': [[cue.start, cue.end, cue.text] for cue in draft.cues]}
                for draft in drafts]}) if drafts else None
            if new is not None and not new.noted:           # the drive is full
                return
            self._work = new
            if old is not None:
                old.end()

    def end(self):
        """Nothing is left to keep."""
        self.turn()
        with self._lock:
            if self._work is not None:
                self._work.end()
                self._work = None


@dataclass(frozen=True)
class Before:
    """What an earlier start left: the lines for one video."""
    video: Path
    drafts: tuple[Draft, ...]
    left: unfinished.Left

    def forget(self):
        self.left.forget()


def found() -> list[Before]:
    """The newest first. Lines that nobody could read are dropped."""
    folder = settings.config_path().parent / unfinished.FOLDER
    names = {}
    for path in folder.glob(f'{PAGE}_*-*.json'):
        try:
            names[path.stem.rpartition('-')[0]] = path.stat().st_mtime
        except OSError:
            continue
    some = []
    for name in sorted(names, key=names.get, reverse=True):
        left = unfinished.left(name) if re.fullmatch(r'\w+', name) else None
        if left is None:
            continue
        lists = left.choices.get('lists')
        drafts = tuple(filter(None, map(_draft, lists if isinstance(lists, list) else ())))
        if drafts:
            some.append(Before(Path(left.files[0]), drafts, left))
        else:
            left.forget()
    return some


def _draft(data) -> Draft | None:
    """Another version of the app may have written it, so each part of it is looked at."""
    if not isinstance(data, dict) or not isinstance(data.get('lines'), list):
        return None
    cues = []
    for line in data['lines'][:MOST_LINES]:
        if not isinstance(line, list) or len(line) != 3:
            continue
        start, end, text = line
        if all(isinstance(moment, (int, float)) and not isinstance(moment, bool) for moment in (start, end)) \
                and 0 <= start < end < 1e7 and isinstance(text, str) and text.strip():
            cues.append(Cue(float(start), float(end), text))
    name, language = (value if isinstance(value, str) else '' for value in (data.get('name'), data.get('language')))
    return Draft(name[:300], language, tuple(sorted(cues, key=lambda cue: cue.start))) if cues else None
