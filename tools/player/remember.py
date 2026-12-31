"""The queue between two starts: ``player-list.json`` beside the settings, one line per file. No Qt.

Until v.0.9.2 the queue stood in ``settings.json``. It moves over once: the new file is written first, and only when it is safely there is the
old list taken out of the settings. If something goes wrong on the way, or the new file is damaged while the old list is still there, the old
one counts again. A damaged file is kept beside it under another name.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from core.settings import PLAYER_LIST, as_json

VERSION = 1
NAME = PLAYER_LIST
TRIES, AGAIN_S = 5, 0.05            # a file that is busy for a moment (a virus scanner, a backup)


class ListFile:
    """Written on a thread of its own; only the newest list counts."""

    def __init__(self, path: Path, log=lambda _text: None):
        self.path, self._log = Path(path), log
        self._lock = threading.Lock()
        self._asked = self._written = 0         # which saving is the newest
        self._hold = False                      # it is there and could not be read: do not write over it in this run

    # ----- reading, at the start -----
    def load(self, settings) -> dict:
        """The queue of the last time as ``logic.Queue.restore`` takes it: {'queue': [...], 'current': ...}."""
        old = settings.section('player')
        old = {'queue': old.get('queue'), 'current': old.get('current')}
        saved = self._read()
        moving = bool(isinstance(old['queue'], list) and old['queue'])
        if saved is None:
            if not moving:
                return {}
            saved = old
            if not self._hold:
                self.save(old, then=lambda: _forget_old(settings))
        elif moving:                            # the new file was written, and then the power went
            _forget_old(settings)
        return saved

    def _read(self) -> dict | None:
        """None: there is none, or it is of no use."""
        try:
            raw = _patiently(self.path.read_bytes)
        except FileNotFoundError:
            return None
        except OSError as error:
            self._hold = True
            self._log(f'The list of the Player could not be read ({type(error).__name__}).')
            return None
        try:
            saved = json.loads(raw)
            if saved['version'] != VERSION or not isinstance(saved['files'], list):
                raise ValueError('another kind of list')
            return {'queue': saved['files'], 'current': saved.get('current')}
        except (ValueError, KeyError, TypeError, RecursionError):
            self._put_aside()
            return None

    def _put_aside(self):
        aside = self.path.with_name(f'{self.path.stem}.broken-{time.strftime("%Y%m%d-%H%M%S")}{self.path.suffix}')
        try:
            os.replace(self.path, aside)
            self._log('The list of the Player was damaged. It was kept under another name.')
        except OSError:
            self._hold = True

    # ----- writing -----
    def save(self, queue: dict, wait: bool = False, then=None):
        """``queue``: as ``logic.Queue.saved`` gives it. ``wait``: the app closes. ``then``: called on the thread once it is safely written."""
        if self._hold:
            return
        self._asked += 1
        work = lambda number=self._asked: self._write(queue, number, then)         # noqa: E731
        if wait:
            work()
        else:
            threading.Thread(target=work, name='player-list', daemon=True).start()

    def _write(self, queue: dict, number: int, then):
        with self._lock:
            if number < self._written:              # a newer one was quicker
                return
            head = as_json({'version': VERSION, 'current': queue.get('current')})
            lines = b',\n'.join(map(as_json, queue.get('queue') or ()))        # one by one: a long list in one go would hold up everything else
            temp = self.path.with_suffix('.tmp')
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with open(temp, 'wb') as out:
                    out.write(head[:-1] + b', "files": [\n' + lines + b'\n]}\n')
                    out.flush()
                    os.fsync(out.fileno())          # else a power cut can leave an empty file under the real name
                _patiently(lambda: os.replace(temp, self.path))
            except (OSError, ValueError) as error:
                self._log(f'The list of the Player could not be saved ({type(error).__name__}).')
                return
            self._written = number
            if then is not None:
                then()


def _forget_old(settings):
    settings.update_section('player', queue=[], current=-1)


def _patiently(action):
    for _ in range(TRIES - 1):
        try:
            return action()
        except PermissionError:
            time.sleep(AGAIN_S)
    return action()
