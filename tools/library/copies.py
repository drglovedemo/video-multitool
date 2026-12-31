"""Which copy with saved details belongs to which video, and in which folder a new one goes. No Qt.

``library-copies.json`` beside the settings says of every copy the page saved which file it was made from, down to its size and date: names change
hands (an episode is renamed to another one's name), so a name alone says nothing. A video that is not exactly that file has no copy, and saving
makes a new one. Without this file all lines mean their originals. Whether a copy may be replaced is not decided here but by ``core.tags.save``.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path

from core import safety, settings

from . import logic
from .logic import Video

OUTPUT = 'Library'
FILE = 'library-copies.json'
LONGEST_FOLDER = 200            # characters of a whole path on Windows, so that the file's name has room behind it
BLOCK = 65_536                  # bytes: three such pieces of a file tell it from every other one
WAIT = 1.0                      # s: while another program has the file open


@dataclass(frozen=True)
class Made:
    """One copy. ``size`` and ``changed``: the original's, when it was copied."""
    path: str
    source: str
    size: int
    changed: int
    sha: str                    # of the copy, as the app wrote it
    when: int                   # ns
    mark: str                   # ``mark_of`` the original


def mark_of(path) -> str:
    """Of its beginning, middle and end. Size and date can be the same by chance or by a program that sets them; looked at before a save."""
    digest = hashlib.sha256()
    with open(path, 'rb') as file:
        size = os.fstat(file.fileno()).st_size
        for place in (0, max(0, size // 2 - BLOCK // 2), max(0, size - BLOCK)):
            file.seek(place)
            digest.update(file.read(BLOCK))
    return digest.hexdigest()


def _patiently(action):
    """``action()``, tried again for a moment while another program has the file."""
    end = time.monotonic() + WAIT
    while True:
        try:
            return action()
        except FileNotFoundError:
            raise
        except OSError:
            if time.monotonic() > end:
                raise
        time.sleep(0.02)


class Copies:
    """Read and written in the background only. What could not be written counts all the same, and is written with the next change."""
    _lock = threading.RLock()

    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else settings.current().path.with_name(FILE)
        self._late: list = []

    def load(self) -> dict[str, Made]:
        """All of them by the copy's key. OSError when the file is there and cannot be read just now: that is not "no copies"."""
        with self._lock:
            found = self._read()[0]
            for change in self._late:
                change(found)
            return found

    def _read(self) -> tuple[dict[str, Made], bool]:
        """(what the file says, whether it is damaged)."""
        try:
            saved = json.loads(_patiently(lambda: self.path.read_text('utf-8')))
        except FileNotFoundError:
            return {}, False
        except ValueError:
            return {}, True
        found = {}
        for values in saved if isinstance(saved, list) else []:
            if isinstance(values, list) and [type(value) for value in values] == [str, str, int, int, str, int, str]:
                found[logic.key_of(values[0])] = Made(*values)
        return found, not isinstance(saved, list)

    def _change(self, change) -> bool:
        """A drive that is full stops nothing: the video is saved, only the next start may not know the copy."""
        with self._lock:
            self._late.append(change)
            temp = self.path.with_name(f'{self.path.stem}.{os.urandom(4).hex()}.tmp')
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self._alone():
                    now, damaged = self._read()
                    if damaged:                     # nobody can read it, but it is not thrown away
                        os.replace(self.path, self.path.with_name(f'{self.path.stem}.broken-{time.time_ns()}.json'))
                    for each in self._late:
                        each(now)
                    with open(temp, 'xb') as out:   # (plain letters: a name may hold half a character)
                        out.write(json.dumps([list(vars(made).values()) for made in now.values()]).encode('ascii'))
                        out.flush()
                        os.fsync(out.fileno())
                    _patiently(lambda: os.replace(temp, self.path))
                self._late.clear()
                return True
            except OSError:
                return False
            finally:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    pass

    @contextmanager
    def _alone(self):
        """One copy of the app at a time; on without it where a drive has no locks or it takes too long."""
        handle, held = None, False
        try:
            try:
                handle = os.open(self.path.with_suffix('.lock'), os.O_RDWR | os.O_CREAT, 0o666)

                def take():
                    if not safety._lock_file(handle):
                        raise BlockingIOError
                    return True
                held = _patiently(take)
            except OSError:
                pass
            yield
        finally:
            if handle is not None:
                if held:
                    safety._unlock_file(handle)
                os.close(handle)

    def put(self, path, source, size: int, changed: int, sha: str) -> bool:
        try:
            made = Made(str(path), str(source), size, changed, sha, time.time_ns(), mark_of(source))
        except OSError:                             # the copy is finished all the same
            return False
        return self._change(lambda now: now.__setitem__(logic.key_of(path), made))

    def updated(self, path, sha: str) -> bool:
        """The copy has new details; it was still made from the same file."""
        def change(now):
            if (made := now.get(logic.key_of(path))) is not None:
                now[logic.key_of(path)] = replace(made, sha=sha, when=time.time_ns())
        return self._change(change)

    def forget(self, path) -> bool:
        """It is no copy of the file it seemed to be made from."""
        return self._change(lambda now: now.pop(logic.key_of(path), None))

    def moved(self, old, new) -> bool:
        """A copy has another name, or the file that copies were made from has."""
        def change(now):
            if (made := now.pop(logic.key_of(old), None)) is not None:
                now[logic.key_of(new)] = replace(made, path=str(new))
            for key, made in list(now.items()):
                if logic.key_of(made.source) == logic.key_of(old):
                    now[key] = replace(made, source=str(new))
        return self._change(change)


def _of(video: Video, made: dict[str, list[Made]]) -> list[Made]:
    """The copies of exactly this file, the newest first."""
    return sorted((one for one in made.get(video.key, ()) if (one.size, one.changed) == (video.size, video.changed)
                   and logic.key_of(one.path) != video.key), key=lambda one: -one.when)


def _by_source(made: dict[str, Made]) -> dict[str, list[Made]]:
    found: dict[str, list[Made]] = {}
    for one in made.values():
        found.setdefault(logic.key_of(one.source), []).append(one)
    return found


def _drive_is_there(path: Path) -> bool:
    top = Path(*path.parts[:3]) if path.parts[1:2] == ('Volumes',) else Path(path.anchor)       # (a Mac's drives are folders)
    return os.path.exists(top)


def link(videos, made: dict[str, Made], known: dict[str, Video]):
    """Give each of these videos its newest copy that is there, or none. ``known``: what was read of the copies before (by their keys); one
    that is new or changed comes back with ``ready`` false and is still to be read. Asks the disk."""
    sources = _by_source(made)
    for video in videos:
        video.copy, video.copy_away = None, False
        if video.away:
            continue
        for one in _of(video, sources):
            path = Path(one.path)
            try:
                stat = os.stat(path)
            except OSError as error:
                if not isinstance(error, FileNotFoundError) or not _drive_is_there(path):
                    video.copy_away = True          # it may be back in a moment
                    break
                continue                            # deleted, moved or renamed by somebody
            old = known.get(logic.key_of(path))
            if old is not None and old.ready and not old.old and (old.size, old.changed, old.sha) == (stat.st_size, stat.st_mtime_ns, one.sha):
                video.copy = old
            else:
                video.copy = Video(path, stat.st_size, stat.st_mtime_ns, sha=one.sha)
            break


def there_is_one(video: Video, made: dict[str, Made]) -> bool:
    """Whether this original has a copy after all, though its line does not say so (its drive was off when the page looked)."""
    return any(os.path.exists(one.path) for one in _of(video, _by_source(made)))


def folders(video: Video, places, root: Path) -> tuple[str, ...]:
    """The folders for its copy inside the page's folder: those the video lies in, from the folder in the list on. One that lies in the page's
    folder already (a copy) stays in the same place there."""
    mine = Path(root) / OUTPUT
    if video.now.path.parent.is_relative_to(mine):
        return video.now.path.parent.relative_to(mine).parts
    folder, parts = video.path.parent, ()
    for place in map(Path, places):
        if folder.is_relative_to(place):                # (not for a file that is in the list by itself)
            parts = folder.relative_to(place.parent).parts
            break
    while parts and os.name == 'nt' and len(str(mine.joinpath(*parts))) > LONGEST_FOLDER:
        parts = parts[1:]
    return parts
