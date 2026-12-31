"""Saving edited details: into a copy, into a copy this app made before, or into the original itself, and putting an old version back. No Qt.

An original is only replaced after ``core.proof`` has compared the new file with it, and only by exactly the bytes that were
compared (``OutputGuard.replace_original(expected=...)``). The original is not touched before that last step, which keeps the old
version (Recycle Bin, or "Originals backup" in the output folder).
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .. import media, proc, proof, safety, settings
from ..errors import Cancelled, FileProblem, MediaError, MultitoolError, any_file_problem
from . import (NUMBERS, CannotHold, Details, Unusual, check_kind, family, from_clip, read, stores, texts, write)

TO_ORIGINALS = False                    # "Save to original" as a whole: off until the proof has been reviewed independently
KIND, BACK = 'details', 'undo'          # how these changes are called in the change log
_SPARE = 50_000_000                     # bytes left free on a drive
_MUXERS = {'mp4': 'mp4', 'mov': 'mov', 'mkv': 'matroska', 'webm': 'webm', 'avi': 'avi'}


@dataclass(frozen=True)
class Saved:
    path: Path
    details: Details
    replaced: safety.Replaced | None = None     # the original itself was changed: where its old version is
    rebuilt: bool = False                       # a copy that had to be put together anew
    updated: bool = False                       # a copy that was there before has the new details


class NotAsAsked(MultitoolError):
    """The new file does not say what was asked."""


class _Counted:
    """A CancelToken for ``OutputGuard``, which looks at it once per MB it reads or writes: that tells how far it is."""

    def __init__(self, token, expected: int, moved):
        self._token, self._expected, self._moved, self._looks = token, max(1, expected >> 20), moved, 0

    @property
    def cancelled(self) -> bool:
        self._looks += 1
        self._moved(min(1.0, self._looks / self._expected))
        return self._token is not None and self._token.cancelled


def _part(moved, begin: float, end: float):
    return lambda share: moved(begin + (end - begin) * min(1.0, share))


def _check_cancel(cancel):
    if cancel is not None and cancel.cancelled:
        raise Cancelled()


_PATIENCE_S = 5.0


def _held_open(path: Path) -> bool:
    """Whether another program has this file open in a way that keeps it from being moved (Windows only). Nothing is changed: the
    file is only opened with the right to move it, and closed."""
    if os.name != 'nt':
        return False
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                                   wintypes.HANDLE)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    may_move, all_others, existing = 0x00010000, 7, 3
    words = str(path)
    if len(words) > 240 and not words.startswith('\\\\'):
        words = safety.LONG_PREFIX + words
    handle = kernel.CreateFileW(words, may_move, all_others, None, existing, 0, None)
    if handle == wintypes.HANDLE(-1).value:
        return ctypes.get_last_error() == 32
    kernel.CloseHandle(handle)
    return False


def wait_until_free(path: Path, cancel):
    """A virus scanner or a preview often looks at a file for a moment. If it stays open, replacing it is refused as always."""
    end = time.monotonic() + _PATIENCE_S
    while _held_open(path) and time.monotonic() < end:
        _check_cancel(cancel)
        time.sleep(0.05)


# ----- a copy -----

@contextmanager
def _in_plain_words():
    """A full drive, a pulled plug or a refused file as a sentence for the user."""
    try:
        yield
    except OSError as error:
        raise any_file_problem(error) from error


@_in_plain_words()
def to_copy(source, changes: dict, guard, output: str, *, into=(), made_from=None, cancel=None, moved=lambda share: None) -> Saved:
    """A copy with these details in the page's output folder; the original is only read. ``changes`` as ``tags.checked``
    returns them. A file whose build does not allow it is put together anew by ffmpeg, without encoding anything. ``into``: folders inside
    the page's folder. ``made_from``: the user's own file, when ``source`` is itself a copy of it."""
    source = Path(source)
    check_kind(source, changes)
    guard.check_room(os.stat(source).st_size + _SPARE)
    with guard.workspace(output) as workspace:
        temp, details, rebuilt = _new_version(source, workspace, changes, guard, cancel, _part(moved, 0, 0.9))
        path = guard.finalize(temp, guard.folder(output, *into), source.name, source=made_from or source, kind=KIND, cancel=cancel)
    moved(1.0)
    return Saved(path, details, rebuilt=rebuilt)


def _new_version(source: Path, workspace: Path, changes: dict, guard, cancel, moved) -> tuple[Path, Details, bool]:
    """(the new file in the workspace, what it says, whether it had to be put together anew)."""
    temp = workspace / f'new{source.suffix}'
    try:
        return temp, _make(source, temp, changes, cancel, moved)[0], False
    except (Unusual, proof.Unproven, NotAsAsked):
        temp.unlink(missing_ok=True)
        guard.check_room(2 * os.stat(source).st_size + _SPARE)
        whole = workspace / f'whole{source.suffix}'
        _rebuild(source, whole, changes, cancel, _part(moved, 0, 0.45))
        try:
            return temp, _make(whole, temp, changes, cancel, _part(moved, 0.45, 1.0))[0], True
        except proof.Unproven as error:
            raise MediaError(texts.COPY_DIFFERS) from error


# ----- a copy this app made before -----

def own_copy(guard, path) -> dict | None:
    """What the list of created files says of ``path`` when it is a copy with details that this app saved; None for every other file:
    one of the user's, or one that another page made."""
    if not guard.is_own(path):
        return None
    wanted = os.path.normcase(str(safety.resolve(path)))
    return next((entry for entry in guard.entries() if entry.get('kind') == KIND
                 and os.path.normcase(str(guard.root / str(entry.get('path', '')))) == wanted), None)


@_in_plain_words()
def to_own(path, changes: dict, guard, output: str, *, cancel=None, moved=lambda share: None) -> Saved:
    """These details in a copy that this app saved before, in place of its old version. ``safety.ChangedMeanwhile``, and nothing is touched,
    when it is no such copy, protected, or no longer exactly what the app put there: then it is somebody else's work, and only ``to_copy`` is right."""
    path = safety.resolve(path)
    entry = own_copy(guard, path)
    if entry is None or not os.access(path, os.W_OK):           # (or somebody protected it)
        raise safety.ChangedMeanwhile(texts.NOT_OURS.format(name=path.name))
    check_kind(path, changes)
    before = os.stat(path)
    guard.check_room(before.st_size + _SPARE)
    with guard.workspace(output) as workspace:
        loaded = safety.file_sha256(path, _Counted(cancel, before.st_size, _part(moved, 0, 0.08)))
        if loaded != entry.get('sha256'):
            raise safety.ChangedMeanwhile(texts.NOT_OURS.format(name=path.name))
        temp, details, rebuilt = _new_version(path, workspace, changes, guard, cancel, _part(moved, 0.08, 0.95))
        if settings.current().get(settings.KEEP_DATE) is True:
            os.utime(temp, ns=(before.st_mtime_ns, before.st_mtime_ns))         # it got the original's date when it was made
        wait_until_free(path, cancel)
        _check_cancel(cancel)
        if _held_open(path):
            raise FileProblem(texts.COPY_OPEN.format(name=path.name))
        guard.replace_own(temp, path, loaded=loaded, source=entry.get('source'), kind=KIND)
    moved(1.0)
    return Saved(path, details, rebuilt=rebuilt, updated=True)


def _make(source: Path, temp: Path, changes: dict, cancel, moved):
    """The new file, proven and read back: (its details, the proof)."""
    size = max(1, os.stat(source).st_size)
    before, written = read(source), _part(moved, 0, 0.3)
    write(source, temp, changes, cancel=cancel, moved=lambda count: written(count / size))
    proven = proof.prove(source, temp, changes, cancel=cancel, moved=_part(moved, 0.3, 0.98))
    details = _read_back(temp, before, changes, cancel)
    moved(1.0)
    return details, proven


def _read_back(path: Path, before: Details, changes: dict, cancel) -> Details:
    """What the new file says, if that is what was asked: by this app's own reading and by ffprobe's."""
    found, want = read(path), before.with_changes(changes)
    same = all(getattr(found, name) == getattr(want, name) for name in ('title', 'year', 'show', *NUMBERS))
    same &= found.cover == want.cover
    clip = media.read(path, cancel=cancel)
    also = from_clip(clip)
    for name in changes:
        if name == 'cover':
            if changes[name] is not None:
                same &= hashlib.sha256(changes[name].data).hexdigest() in _pictures(clip, cancel)
            continue
        a, b = getattr(also, name), getattr(want, name)
        if name in NUMBERS and b is not None and family(path) == 'mp4':
            b &= 0xFF                                           # all that ffprobe reads of it there
        same &= a == b
    if not same:
        raise NotAsAsked(texts.NOT_READ_BACK)
    return found


def _pictures(clip, cancel) -> set[str]:
    """SHA-256 of the cover pictures as ffprobe finds them."""
    found = set()
    for index in clip.covers:
        result = proc.run([proc.exe('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe', '-select_streams', str(index),
                           '-read_intervals', '%+#1', '-show_data_hash', 'sha256', '-show_entries', 'packet=data_hash', '-of',
                           'csv=p=0', str(clip.path)], cancel=cancel, check=False)
        found |= {value.lower() for value in re.findall(r'SHA256:([0-9a-fA-F]{64})', result.stdout)}
    return found


def _rebuild(source: Path, target: Path, changes: dict, cancel, moved):
    """The same tracks in a newly written file of the same kind, with room for the ``changes``; every track's stored data has to
    come out the same."""
    said, size = [], max(1, os.stat(source).st_size)

    def told(line: str):
        name, _, value = line.partition('=')
        if name == 'total_size' and value.strip().isdigit():
            moved(0.5 * min(1.0, int(value) / size))
    muxer = _MUXERS[family(source)]
    room = []
    if muxer in ('matroska', 'webm', 'avi') and changes.get('title'):
        # A title as long as the new one keeps the place for it. (Not ffmpeg's -reserve_index_space: the index has to fit into that
        # too, and with a long video ffmpeg gives up.)
        room = ['-metadata', 'title=' + 'x' * len(changes['title'].encode('utf-8'))]
    code = proc.stream([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', str(source), '-map',
                        '0', '-c', 'copy', '-copy_unknown', '-map_metadata', '0', '-map_chapters', '0', *room,
                        '-progress', 'pipe:1', '-f', muxer, '-n', str(target)], on_stdout=told, on_stderr=said.append, cancel=cancel,
                       gentle=True)
    if code or not target.is_file():
        raise Unusual('ffmpeg cannot write it anew')
    a, b = media.read(source, cancel=cancel), media.read(target, cancel=cancel)

    def tracks(clip):
        return ([(track.codec, track.language, track.title, track.default) for track in (*clip.audio, *clip.subtitles)],
                clip.video and (clip.video.codec, clip.video.width, clip.video.height, clip.video.rotation, clip.video.hdr,
                                clip.video.bits), clip.chapters, len(clip.covers))
    stored = []
    for clip in (a, b):
        stored.append(list(media.stream_hashes(clip.path, cancel=cancel).values()))
        moved(0.5 + 0.25 * len(stored))
    if tracks(a) != tracks(b) or stored[0] != stored[1] or abs((a.seconds or 0) - (b.seconds or 0)) > 0.5:
        raise MediaError(texts.COPY_DIFFERS)


# ----- the original itself -----

def why_not(source, changes: dict | None = None) -> str:
    """Why this original cannot be changed, as far as that can be told at once; '' when it can be tried."""
    source = Path(source)
    try:
        if changes is not None:
            check_kind(source, changes)
        elif not stores(source):
            return texts.NO_PLACE
        if not os.access(source, os.W_OK) or not os.access(source.parent, os.W_OK):
            return texts.READ_ONLY.format(name=source.name)
        with open(source, 'r+b'):               # nothing is written: it only asks whether another program holds the file
            pass
    except CannotHold as error:
        return str(error)
    except PermissionError:
        return texts.OPEN_ELSEWHERE.format(name=source.name)
    except OSError as error:
        return str(any_file_problem(error))
    return ''


def _room(guard, original: Path, old_size: int, new_size: int):
    """The way there needs the new version and a copy of the old one in the output folder, and the new one beside the original."""
    def there(place: Path):
        while not place.exists() and place != place.parent:
            place = place.parent
        return place
    needs = {}
    for place, size in ((there(guard.root), old_size + new_size), (original.parent, new_size)):
        drive = os.stat(place).st_dev
        needs[drive] = place, needs.get(drive, (place, 0))[1] + size
    for place, size in needs.values():
        try:
            free = shutil.disk_usage(place).free
        except OSError:                         # a drive that does not say: writing will tell, before anything is changed
            continue
        if free < size + _SPARE:
            raise FileProblem(texts.NO_ROOM.format(needed=f'{(size + _SPARE) / 1e9 + 0.05:.1f}', free=f'{free / 1e9:.1f}'))


@_in_plain_words()
def to_original(source, changes: dict, guard, output: str, *, cancel=None, moved=lambda share: None, trash=None) -> Saved:
    """These details in the file itself. Refused (and the file untouched) unless the new version is proven to hold the same
    picture and sound; the old version is kept."""
    if not TO_ORIGINALS:
        raise FileProblem(texts.SWITCHED_OFF)
    source = safety.resolve(source)
    check_kind(source, changes)
    if why := why_not(source, changes):
        raise FileProblem(why)
    size, ours = os.stat(source).st_size, guard.is_own(source)
    _room(guard, source, size, size + sum(len(value.data) for name, value in changes.items() if name == 'cover' and value))
    with guard.workspace(output) as workspace:
        stamp = guard.stamp_original(source, _Counted(cancel, size, _part(moved, 0, 0.08)))
        temp = workspace / f'new{source.suffix}'
        try:
            details, proven = _make(source, temp, changes, cancel, _part(moved, 0.08, 0.65))
        except Unusual as error:
            raise proof.Unproven('build', error.why) from error
        if proven.before != stamp.sha256:
            raise FileProblem(texts.CHANGED_SINCE.format(name=source.name))
        _check_cancel(cancel)
        wait_until_free(source, cancel)
        counted = _Counted(cancel, 3 * size + 3 * os.stat(temp).st_size, _part(moved, 0.65, 0.99))
        replaced = guard.replace_original(temp, stamp, kind=KIND, cancel=counted, trash=trash, expected=proven.after)
    if ours:
        guard.record(replaced.path, source=source, kind=KIND)
    moved(1.0)
    return Saved(replaced.path, details, replaced)


# ----- the way back -----

def change_of(guard, path) -> dict | None:
    """The last change this app made to this original, if its old version is still there to be put back."""
    wanted, last = os.path.normcase(str(safety.resolve(path))), None
    for entry in guard.changes():               # newest first, but two of the same second stand oldest first
        if os.path.normcase(str(entry.get('path', ''))) == wanted and entry.get('step') == 'done':
            if last is None or str(entry.get('time', '')) >= str(last.get('time', '')):
                last = entry
    if last and last.get('kind') == KIND and last.get('old_version') and os.path.isfile(last['old_version']):
        return last
    return None


@_in_plain_words()
def put_back(change: dict, guard, *, cancel=None, moved=lambda share: None, trash=None) -> safety.Replaced:
    """The old version of a changed original back in its place, the same careful way; the version that stood there goes where
    old versions go. Refused when the file was changed again since."""
    original, old = Path(change['path']), Path(change['old_version'])
    if not old.is_file():
        raise FileProblem(texts.OLD_VERSION_GONE.format(name=original.name))
    if why := why_not(original, {}) if original.is_file() else '':
        raise FileProblem(why)
    size = os.stat(old).st_size
    if original.is_file():
        _room(guard, original, os.stat(original).st_size, size)
    with guard.workspace(safety.ORIGINALS) as workspace:
        stamp = guard.stamp_original(original, _Counted(cancel, size, _part(moved, 0, 0.15)))
        if stamp.sha256 != change['sha256_after']:
            raise FileProblem(texts.CHANGED_SINCE.format(name=original.name))
        temp = guard.copy_in(old, workspace, _Counted(cancel, size, _part(moved, 0.15, 0.3)))
        _check_cancel(cancel)
        wait_until_free(original, cancel)
        try:
            replaced = guard.replace_original(temp, stamp, kind=BACK, trash=trash, expected=change['sha256_before'],
                                              cancel=_Counted(cancel, 6 * size, _part(moved, 0.3, 0.99)))
        except FileProblem:
            if safety.file_sha256(temp) != change['sha256_before']:         # not the old version any more
                raise FileProblem(texts.OLD_VERSION_GONE.format(name=original.name)) from None
            raise
    try:
        os.utime(original, ns=(os.stat(original).st_atime_ns, os.stat(old).st_mtime_ns))    # its date comes back too
        if not change.get('in_recycle_bin'):
            guard.forget_backup(old, original)
    except (OSError, MultitoolError):
        pass                                    # the file is back; only its date or a spare copy is not as nice
    if guard.is_own(original):
        guard.record(original, kind=KIND)
    moved(1.0)
    return replaced
