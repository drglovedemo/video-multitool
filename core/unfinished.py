"""Long work that did not come to its end (a power cut, a crash): which files, with which choices, and which of them were done. A page
writes it down as its job starts, and offers the rest at the next start. Nothing ever starts by itself.

    work = unfinished.begin('convert', files, choices)      # beside settings.json; from the window's thread or the job's
    work.done(file)                                         # one is finished: from any thread
    work.end()                                              # all is over: done, failed or cancelled by the user

    left = unfinished.left('convert')                       # as the page is made: a Left, or None
    left.files, left.choices, left.total                    # those not done, in their order; how many it was in all
    left.forget()                                           # after the user's answer, whatever it is

It holds the names of the user's files, so it is on this computer only, never in the log, and gone as soon as it is not needed. Closing
the app by hand ends the job in the ordinary way and leaves nothing: the user was asked before.
"""
from __future__ import annotations

import json
import os
import re
import threading
import uuid
from pathlib import Path

from . import running, settings

FOLDER = 'unfinished'
VERSION = 1
MOST_BYTES = 20_000_000
_at_work: set[Path] = set()      # what this copy of the app writes itself


class Work:
    """What a running job still has to do. A drive that is full or a folder that cannot be written stops no job: then there is
    simply nothing to offer after a crash."""

    def __init__(self, page: str, files, choices: dict, folder: Path):
        self.path = folder / f'{page}-{uuid.uuid4().hex[:8]}.json'
        self._lock = threading.Lock()
        self._over = False
        _at_work.add(self.path)
        files = [os.fspath(file) for file in files]
        self._places: dict[str, list[int]] = {}
        for number, file in enumerate(files):
            self._places.setdefault(file, []).append(number)
        self._write(settings.as_json({'version': VERSION, 'page': page, 'copy': running.this(), 'files': files,
                                      'choices': choices}) + b'\n', new=True)

    @property
    def noted(self) -> bool:
        """Whether it is on the drive. Not when that is full: then an earlier note of the same work is worth keeping."""
        return not self._over

    def done(self, file):
        """``file`` (as it was given to ``begin``) needs nothing more. The same file twice in the list: one of them."""
        with self._lock:
            places = self._places.get(os.fspath(file))
            if self._over or not places:
                return
            number = places.pop(0)
        self._write(b'%d\n' % number)

    def end(self):
        """Nothing is left to do or to offer. More than once does no harm."""
        with self._lock:
            self._over = True
            _delete(self.path)
            _at_work.discard(self.path)

    def _write(self, line: bytes, new: bool = False):
        with self._lock:
            if self._over:
                return
            try:
                if new:
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.path, 'xb' if new else 'ab') as out:     # only added to: a power cut cannot damage what is there
                    out.write(line)
                    out.flush()
                    os.fsync(out.fileno())
            except OSError:
                self._over = True
                _delete(self.path)              # half of the truth would offer files that are done


class Left:
    """What an earlier copy of the app did not finish."""

    def __init__(self, path: Path, files: list[str], choices: dict, total: int):
        self.path, self.files, self.choices, self.total = path, files, choices, total

    def forget(self):
        _delete(self.path)


def begin(page: str, files, choices: dict | None = None) -> Work:
    """``page``: a short name of its own (letters, digits, "_"). ``choices``: whatever JSON can hold; the page checks it when it gets it
    back, because an older or newer version may have written it."""
    if not re.fullmatch(r'\w+', page):
        raise ValueError(f'not a name for a page: {page!r}')
    return Work(page, files, choices or {}, _folder())


def left(page: str) -> Left | None:
    """The newest work of ``page`` that was cut off; older ones are dropped. None: nothing to offer. What a running copy of the app
    works on, this one too, is never in it."""
    found = None
    config = _folder().parent
    for path in sorted(_folder().glob(f'{page}-*.json'), key=_age, reverse=True):
        try:
            one = _read(path, page, config)
        except _InUse:
            continue
        if one is None or found is not None:
            _delete(path)
        else:
            found = one
    return found


class _InUse(Exception):
    """A running copy of the app is at it, or another program holds it for a moment: not to be touched."""


def _read(path: Path, page: str, config: Path) -> Left | None:
    if path in _at_work:
        raise _InUse
    try:
        if path.stat().st_size > MOST_BYTES:
            return None
        first, *lines = path.read_bytes().split(b'\n')
        data = json.loads(first)
        files, choices, copy = data['files'], data['choices'], data['copy']
        if data['version'] != VERSION or data['page'] != page or not isinstance(choices, dict) \
                or not isinstance(files, list) or not all(isinstance(file, str) for file in files):
            return None
    except OSError as error:            # a virus scanner, a backup: offered at the next start
        raise _InUse from error
    except (ValueError, KeyError, TypeError, RecursionError):
        return None
    if isinstance(copy, str) and re.fullmatch('[0-9a-f]+', copy) and running.is_running(config, copy):
        raise _InUse
    done = {int(line) for line in lines[:-1] if line.isdigit()}         # the last one: cut off by the power cut, or empty
    rest = [file for number, file in enumerate(files) if number not in done]
    return Left(path, rest, choices, len(files)) if rest else None


def _folder() -> Path:
    return settings.config_path().parent / FOLDER


def _age(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def _delete(path: Path):
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass
