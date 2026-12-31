"""The edits that were not saved yet: per video what was typed, with undo and redo. No Qt, no file is touched.

    edits.change({key: {'title': 'Tides', 'cover': None}, ...})     # one step, also for thousands of videos
    edits.of(key)                                                   # {} when nothing is to be saved
    edits.undo(); edits.redo()                                      # the keys that changed, or None
    edits.forget(keys)                                              # saved, or off the list: undo never brings them back

An edit holds the words as they stand in the boxes, only where they differ from the file, and never changes once it is made.
"""
from __future__ import annotations

from dataclasses import replace

from core import tags
from core.history import History

from .logic import Video

BOXES = ('title', 'show', 'season', 'episode', 'year')


def words_of(video: Video, name: str) -> str:
    """What a box says of the file at the start."""
    value = getattr(video, name)
    return '' if value is None else str(value)[:10 if name == 'year' else None]


def normal(video: Video, draft: dict) -> dict:
    """The edit without what the file says already."""
    return {name: value for name, value in draft.items()
            if (value is not None or video.cover if name == 'cover' else value.strip() != words_of(video, name).strip())}


def edited(video: Video, draft: dict) -> Video:
    """What the list shows of a file with these edits."""
    if not draft:
        return video
    new = {name: value.strip() for name, value in draft.items() if name in ('title', 'show', 'year')}
    for name in tags.NUMBERS:
        if name in draft:
            text = draft[name].strip()
            new[name] = int(text) if text.isascii() and text.isdigit() and len(text) < 10 else None
    if 'cover' in draft:
        new['cover'] = draft['cover'] is not None
    return replace(video, **new, words='')


class _History(History):
    def other_keys(self, new: dict[str, str]):
        self._states = [{new.get(key, key): draft for key, draft in state.items()} for state in self._states]

    def leave_out(self, keys: set):
        """As if these had never been edited."""
        states = [{key: draft for key, draft in state.items() if key not in keys} for state in self._states]
        now, kept, at = self._at, [], 0
        for number, state in enumerate(states):
            if not kept or state != kept[-1]:
                kept.append(state)
            if number == now:
                at = len(kept) - 1
        self._states, self._at = kept, at
        self.settle()


class Edits:
    def __init__(self):
        self._history = _History({})
        self._now: dict[str, dict] = {}         # (a thread that saves may ask in any moment)
        self.about: dict[str, tuple[int, int] | None] = {}         # the size and date of the file each edit was typed for, also of those undone

    @property
    def all(self) -> dict[str, dict]:
        """Every video with edits: {key: edit}. Not to be changed."""
        return self._now

    def of(self, key: str) -> dict:
        return self.all.get(key, {})

    def __bool__(self) -> bool:
        return bool(self.all)

    def __contains__(self, key: str) -> bool:
        return key in self.all

    def change(self, new: dict[str, dict], joins=None) -> bool:
        """Other edits for these videos ({}: none any more), as one step; with ``joins`` it goes on with the step before (typing in one box)."""
        now = dict(self.all)
        for key, draft in new.items():
            if draft:
                now[key] = draft
            else:
                now.pop(key, None)
        changed = self._history.change(now, joins)
        self._now = self._history.now
        return changed

    def settle(self):
        """The next change is a step of its own."""
        self._history.settle()

    @property
    def can_undo(self) -> bool:
        return self._history.can_undo

    @property
    def can_redo(self) -> bool:
        return self._history.can_redo

    def undo(self) -> set[str] | None:
        return self._go(self._history.undo)

    def redo(self) -> set[str] | None:
        return self._go(self._history.redo)

    def _go(self, step) -> set[str] | None:
        before = self.all
        if (now := step()) is None:
            return None
        self._now = now
        return {key for key in before.keys() | now.keys() if before.get(key) != now.get(key)}

    def forget(self, keys):
        """These were saved, or are not in the list any more. (Only looks through the steps when it has to.)"""
        if keys := set(keys):
            self._history.leave_out(keys)
            self._now = self._history.now
            for key in keys:
                self.about.pop(key, None)

    def belong_to(self, videos: dict[str, Video]):
        """Note for new edits which file they were typed for."""
        for key in self.all.keys() - self.about.keys():
            if key in videos:
                self.about[key] = videos[key].now.size, videos[key].now.changed

    def not_about(self, keys):
        """It was said that these files are other ones now: from here on the edits are for them."""
        for key in keys:
            self.about[key] = None

    def renamed(self, new: dict[str, str]):
        """These videos have other keys now: {old: new}."""
        self._history.other_keys(new)
        self._now = self._history.now
        self.about = {new.get(key, key): stamp for key, stamp in self.about.items()}
