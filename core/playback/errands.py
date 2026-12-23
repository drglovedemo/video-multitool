"""Small jobs a player hands to a background thread: an exact picture, the times of the frames around a moment.

Of each kind only the newest one matters: a newer one ends the older. The answer comes back on the window's thread, and
only if the player that asked is still there.
"""
from __future__ import annotations

import atexit
import itertools
import threading
import weakref

from PySide6.QtCore import QCoreApplication, QObject, Qt, Signal

from core.errors import Cancelled, MultitoolError
from core.proc import CancelToken


class _Post(QObject):
    """Carries answers to the window's thread. It is never deleted, so a thread never signals an object that is gone."""
    done = Signal(int, object)

    def __init__(self):
        super().__init__()
        self.waiting = {}                           # number: (the player's method, weakly held)
        self.done.connect(self._deliver, Qt.ConnectionType.QueuedConnection)

    def _deliver(self, number: int, answer):
        method = self.waiting.pop(number, lambda: None)()
        if method is not None:
            method(answer)


_post: _Post | None = None
_numbers = itertools.count(1)
_running: set[tuple[threading.Thread, CancelToken]] = set()
_lock = threading.Lock()


class Errands:
    """One player's errands. From the window's thread only."""

    def __init__(self):
        self._newest: dict[str, tuple[int, CancelToken]] = {}

    def send(self, kind: str, work, answer):
        """Run ``work(cancel)`` in the background, then ``answer(result)`` (a method). None: it failed."""
        global _post
        if _post is None:
            _post = _Post()
            QCoreApplication.instance().aboutToQuit.connect(close)
        self.forget(kind)
        number, cancel, post = next(_numbers), CancelToken(), _post
        post.waiting[number] = weakref.WeakMethod(answer)
        self._newest[kind] = number, cancel

        def run():
            result = None
            try:
                result = work(cancel)
            except (Cancelled, MultitoolError, OSError):
                pass
            finally:
                with _lock:
                    _running.discard(entry)
                if not cancel.cancelled:
                    post.done.emit(number, result)
        thread = threading.Thread(target=run, name=f'frames-{kind}', daemon=True)
        entry = thread, cancel
        with _lock:
            _running.add(entry)
        thread.start()

    def busy(self) -> bool:
        return any(number in _post.waiting for number, _ in self._newest.values())

    def forget(self, kind: str):
        number, cancel = self._newest.pop(kind, (0, None))
        if cancel is not None:
            _post.waiting.pop(number, None)
            cancel.cancel()

    def forget_all(self):
        for kind in list(self._newest):
            self.forget(kind)


def close(seconds: float = 3.0):
    """The app closes: end the programs and wait for the threads."""
    with _lock:
        running = list(_running)
    for _, cancel in running:
        cancel.cancel()
    for thread, _ in running:
        thread.join(seconds)


atexit.register(close)
