"""Saving the details of one video, or of several one after another, renaming, and what the page remembers of it. No widgets."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from core import media, safety, tags
from core.errors import Cancelled, FileProblem, MultitoolError, any_file_problem
from core.proof import Unproven
from core.tags import save

from . import copies, logic, rename, texts
from .copies import OUTPUT

COPY, ORIGINAL, BACK, RENAME = 'copy', 'original', 'back', 'rename'


@dataclass
class Opened:
    """A chosen file, read for the panel."""
    video: logic.Video              # the file itself: ``now`` of the list's line
    clip: object
    details: tags.Details
    kind: str                       # core.tags.family
    holds: frozenset
    change: dict | None             # this app's last change to it, while its old version is still there
    cover: object = None            # QImage
    pictures: int = 0               # cover pictures in it, which all go when the cover is changed
    names: int = 1                  # how many names this file has on its drive (hard links)
    key: str = ''                   # of the list's line

    @property
    def path(self) -> Path:
        return self.video.path


def open_video(video, guard, picture, cancel=None) -> Opened:
    """Everything the panel says about a file. ``picture``: makes the shown picture of a cover."""
    clip = media.read(video.path, cancel=cancel)
    details = logic.details_of(clip)[0]
    kind = tags.family(video.path)
    return Opened(video, clip, details, kind, tags.stores(kind), save.change_of(guard, video.path), picture(details.cover),
                  tags.cover_pictures(clip), os.stat(video.path).st_nlink, video.key)


class OtherFile(FileProblem):
    """The file is not the one the edits were typed for. Nothing was saved; after a look at it they can be."""


@dataclass
class Several:
    """What became of several videos."""
    count: int
    done: list = field(default_factory=list)            # core.tags.save.Saved
    same: int = 0                                       # those that had these details already
    failed: list = field(default_factory=list)          # (file name, why)
    fresh: list = field(default_factory=list)           # the lines of the list whose file is another one now
    good: dict = field(default_factory=dict)            # the keys of what was saved -> the changes that are in the file now
    bad: set = field(default_factory=set)               # the keys of what was not,
    other: set = field(default_factory=set)             # and of those because the file is another one now
    moves: list = field(default_factory=list)           # renamed: (the file before, the file now)
    names: int = 0                                      # changed originals that have another name on their drive
    stopped: bool = False


@dataclass
class Outcome:
    """How saving ended, said in the panel until something else is done with that file."""
    kind: str                       # COPY, ORIGINAL, BACK, RENAME
    saved: object = None            # core.tags.save.Saved, or core.safety.Replaced after BACK
    problem: Exception | None = None
    several: Several | None = None  # when it was more than one video

    @property
    def stopped(self) -> bool:
        return isinstance(self.problem, Cancelled)


def run(kind: str, video, given, guard, *, known, into=(), about=None, cancel, moved, log=lambda text: None):
    """``video``: the list's line. ``given``: the changes, or for BACK the change to take back. ``known``: ``copies.Copies``. ``into``: the folders for
    a new copy. ``about``: size and date of the file the changes were typed for. ``log`` gets the technical reason of a refusal."""
    try:
        if kind == COPY:
            return _copy(video, given, guard, known, into, about, cancel, moved)
        if kind == ORIGINAL:
            return save.to_original(video.now.path, given, guard, OUTPUT, cancel=cancel, moved=moved)
        return save.put_back(given, guard, cancel=cancel, moved=moved)
    except (Unproven, tags.Unusual) as error:
        if error.why:
            log(f'Refused: {error.why}')
        raise


def _stamp(path) -> tuple[int, int]:
    stat = os.stat(path)
    return stat.st_size, stat.st_mtime_ns


def _copy(video, given, guard, known, into, about, cancel, moved):
    """The copy this app made before gets the new details; without one, or when somebody else changed it since, there is a new copy."""
    path = video.now.path
    if video.now is not video and os.path.exists(video.path):
        made = known.load().get(logic.key_of(path))
        if made is not None and made.mark != copies.mark_of(video.path):    # another video has this name now
            if (made.size, made.changed) == _stamp(video.path):             # (else the next look sees that by itself)
                known.forget(path)
            raise OtherFile(texts.OTHER_FILE.format(name=video.path.name))
    if save.own_copy(guard, path) is not None:
        try:
            saved = save.to_own(path, given, guard, OUTPUT, cancel=cancel, moved=moved)
            known.updated(path, _sha(guard, path))
            return saved
        except safety.ChangedMeanwhile:
            pass
    if video.now is video:
        if about is not None and _stamp(path) != about:
            raise OtherFile(texts.OTHER_FILE.format(name=path.name))
        if video.copy_away and about is not None:
            raise OtherFile(texts.COPY_AWAY.format(name=path.name))
        if video.copy is None and copies.there_is_one(video, known.load()):
            raise OtherFile(texts.HAS_COPY.format(name=path.name))
    try:
        before = _stamp(video.path)
    except OSError:                                     # (a copy of an original that is gone)
        before = None
    saved = save.to_copy(path, given, guard, OUTPUT, into=into, made_from=video.path, cancel=cancel, moved=moved)
    if before is not None and os.path.exists(video.path) and _stamp(video.path) == before:
        known.put(saved.path, video.path, *before, _sha(guard, saved.path))
    return saved


def _sha(guard, path) -> str:
    entry = save.own_copy(guard, path)
    return str(entry.get('sha256') or '') if entry else ''


def line_after(video, kind: str, saved, guard, cancel=None):
    """The list's line once its file was saved."""
    if kind != COPY:
        return logic.renewed(video, logic.read_video(video.now.path, cancel))
    fresh = logic.replace(logic.read_video(saved.path, cancel), sha=_sha(guard, saved.path))
    if logic.key_of(saved.path) == video.key:           # the line is such a copy itself
        return fresh
    return logic.replace(video, copy=fresh, copy_away=False, as_it_was=False)


def run_several(result: Several, kind: str, items, guard, *, known, places=None, typed=None, about=None, cancel, moved, log=lambda text: None):
    """``items``: (the list's line, what was typed for it), one after another. One that fails does not keep the others from being saved;
    ``result`` is filled as it goes. ``typed(key)``: what is typed for it when its turn comes, ``about``: see ``run``. ``places``: the folders of
    the list, when a copy goes into the same folders. ``moved(number, share)``: which one it is at, and how far that one is."""
    before: dict[str, dict] = {}                        # what other lines have put into the same file
    for number, (video, first) in enumerate(items, 1):
        moved(number, 0.0)
        name, file = video.now.path.name, logic.key_of(video.now.path)
        try:
            cancel.check()
            now = typed(video.key) if typed is not None else first
            if first and not now:                       # taken back meanwhile
                result.count -= 1
                continue
            given = tags.checked(now)
            if any(field in before.get(file, {}) and before[file][field] != value for field, value in given.items()):
                raise FileProblem(texts.TWO_LINES)
            before[file] = {**before.get(file, {}), **given}
            if _nothing_new(kind, video, given, guard):
                result.same += 1
                result.good[video.key] = given
                continue
            names = os.stat(video.now.path).st_nlink
            into = copies.folders(video, places or (), guard.root)
            saved = run(kind, video, given, guard, known=known, into=into, about=(about or {}).get(video.key) if first else None, cancel=cancel,
                        moved=lambda share, at=number: moved(at, share), log=log)
        except Cancelled:
            result.stopped = True
            return
        except MultitoolError as error:
            result.failed.append((name, str(error)))
            result.bad.add(video.key)
            if isinstance(error, OtherFile):
                result.other.add(video.key)
        except OSError as error:
            result.failed.append((name, str(any_file_problem(error))))
            result.bad.add(video.key)
        else:
            result.done.append(saved)
            result.good[video.key] = given
            result.names += kind == ORIGINAL and names > 1
            result.fresh.append(line_after(video, kind, saved, guard))


def _nothing_new(kind: str, video, given: dict, guard) -> bool:
    """Whether the file has all of this already. For a copy that counts only once there is one."""
    if kind == COPY:
        return not given and save.own_copy(guard, video.now.path) is not None
    try:
        before = tags.read(video.now.path)
    except tags.Unusual:                        # saving says what is wrong with it
        return False
    return before.with_changes(given) == before


def rename_several(result: Several, items, guard, *, known, cancel, moved):
    """``items``: (the list's line, its file's new name)."""
    for number, (video, name) in enumerate(items, 1):
        moved(number, 0.0)
        path = video.now.path
        try:
            cancel.check()
            new = rename.rename(path, name, guard, cancel)
        except Cancelled:
            result.stopped = True
            return
        except MultitoolError as error:
            result.failed.append((path.name, str(error)))
            continue
        result.done.append(save.Saved(new, None))
        result.moves.append((path, new))
        known.moved(path, new)
        result.good[video.key] = {}
        if os.path.lexists(path) and path.name.casefold() != new.name.casefold():
            result.failed.append((path.name, texts.STAYS_BOTH))
        if video.now is not video:
            result.fresh.append(logic.replace(video, copy=logic.replace(video.copy, path=new, words='')))
