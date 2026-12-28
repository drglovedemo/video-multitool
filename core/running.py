"""Which copies of the app are running, and what belongs to each: so the next start knows at once what a copy that crashed, or lost
its power, has left behind, and never touches what a running one works on.

Every running copy holds ``running/<id>.lock`` beside settings.json. The system drops that lock when the copy ends, however it
ends. Beside it, ``<id>.txt`` names its temporary folders, wherever they are. All of this is on this computer, so a network drive that
has no locks, or another computer that uses the same output folder, changes nothing.

``start`` is called by the real app only (``app.main``). Without it (tests, tools) nothing is written and nothing counts as left
behind; the clean-up by age (``core.safety``) works either way.
"""
from __future__ import annotations

import os
import threading
import uuid
from pathlib import Path

FOLDER = 'running'
_lock = threading.Lock()
_current: _Copy | None = None


class _Copy:
    def __init__(self, folder: Path):
        self.folder, self.id = folder, uuid.uuid4().hex[:12]
        folder.mkdir(parents=True, exist_ok=True)
        self.handle = os.open(folder / f'{self.id}.lock', os.O_RDWR | os.O_CREAT | getattr(os, 'O_NOINHERIT', 0))
        try:
            held = _hold(self.handle)
        except OSError:
            held = False
        if not held:                            # no locks here: then nobody could tell this copy from a dead one
            os.close(self.handle)
            (folder / f'{self.id}.lock').unlink(missing_ok=True)
            raise OSError('this drive has no locks')


def _hold(handle: int) -> bool:
    from .safety import _lock_file
    return _lock_file(handle)


def start(folder: Path) -> bool:
    """This copy runs from now on. ``folder``: where settings.json is. False: it cannot be noted (the clean-up by age still works)."""
    global _current
    with _lock:
        if _current is None:
            try:
                _current = _Copy(Path(folder) / FOLDER)
            except OSError:
                return False
        return True


def stop():
    """This copy ends in the ordinary way: nothing is left behind."""
    global _current
    with _lock:
        copy, _current = _current, None
        if copy is not None:
            os.close(copy.handle)
            _forget(copy.folder, copy.id)


def this() -> str | None:
    """The id of this running copy; None when it is not noted."""
    return _current.id if _current is not None else None


def uses(path):
    """A temporary folder this copy has just made. Written to the disk at once: a power cut may follow."""
    with _lock:
        if _current is None:
            return
        try:
            with open(_current.folder / f'{_current.id}.txt', 'ab') as names:
                names.write(os.fspath(path).encode('utf-8', 'surrogatepass') + b'\n')
                names.flush()
                os.fsync(names.fileno())
        except OSError:                         # then the folder goes by its age
            pass


def dead(folder: Path) -> dict[str, list[Path]]:
    """The copies that ended without ``stop``: {id: their temporary folders}. A copy that still runs is never in it. After dealing
    with one, ``forget`` it."""
    return {lock.stem: _named(lock) for lock in _locks(folder) if lock.stem != this() and not is_running(folder, lock.stem)}


def in_use(folder: Path) -> set[Path]:
    """The temporary folders of every copy that runs now, this one too."""
    return {path for lock in _locks(folder) if is_running(folder, lock.stem) for path in _named(lock)}


def _locks(folder: Path) -> list[Path]:
    return sorted((Path(folder) / FOLDER).glob('*.lock'))


def _named(lock: Path) -> list[Path]:
    try:
        names = lock.with_suffix('.txt').read_bytes().split(b'\n')
    except OSError:
        return []
    return [Path(name.decode('utf-8', 'surrogatepass')) for name in names if name]


def is_running(folder: Path, copy_id: str) -> bool:
    """Whether that copy still runs. In doubt, yes: what is taken for its own is then left alone."""
    if copy_id == this():
        return True
    try:
        handle = os.open(Path(folder) / FOLDER / f'{copy_id}.lock', os.O_RDWR)
    except FileNotFoundError:
        return False
    except OSError:
        return True
    try:
        return not _hold(handle)
    except OSError:
        return True
    finally:
        os.close(handle)


def forget(folder: Path, copy_id: str):
    _forget(Path(folder) / FOLDER, copy_id)


def _forget(folder: Path, copy_id: str):
    for ending in ('.txt', '.lock'):            # the lock last: as long as it is there, the names are looked at again
        try:
            (folder / f'{copy_id}{ending}').unlink(missing_ok=True)
        except OSError:
            return
