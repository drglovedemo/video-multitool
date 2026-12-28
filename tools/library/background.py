"""Small reads in the background for what is on the screen: a list picture, what a chosen file holds. The newest request is done
first, one that nobody waits for any more is ended, and the answer comes back on the window's thread."""
from __future__ import annotations

import threading
import weakref

from PySide6.QtCore import QCoreApplication, QObject, Qt, Signal

from core import applog
from core.errors import Cancelled, MultitoolError, any_file_problem, technical
from core.proc import CancelToken

from . import texts


class _Post(QObject):
    done = Signal(object, object)           # the request, its answer


class _Request:
    def __init__(self, key, work, answer):
        self.key, self.work, self.cancel = key, work, CancelToken()
        self.answer = weakref.WeakMethod(answer)


class Background:
    """From the window's thread only. ``answer`` is a method: ``answer(key, result)``; a result that is an exception says why."""

    def __init__(self, workers: int = 2):
        self._most, self._threads, self._closed = workers, set(), False
        self._waiting: list[_Request] = []
        self._wanted: dict[object, _Request] = {}
        self._lock = threading.Lock()
        self._post = _Post(QCoreApplication.instance())     # outlives the page: a thread may still send when that is gone
        self._post.done.connect(self._deliver, Qt.ConnectionType.QueuedConnection)

    def ask(self, key, work, answer):
        """Run ``work(cancel)``, unless this ``key`` is on its way already."""
        with self._lock:
            if self._closed or key in self._wanted:
                return
            self._wanted[key] = request = _Request(key, work, answer)
            self._waiting.append(request)
            if len(self._threads) < self._most:
                thread = threading.Thread(target=self._work, name='frames-library', daemon=True)
                self._threads.add(thread)
                thread.start()

    def forget(self, key):
        with self._lock:
            request = self._wanted.pop(key, None)
            if request in self._waiting:
                self._waiting.remove(request)
        if request is not None:
            request.cancel.cancel()

    def keep_only(self, wanted):
        """End every request whose key does not satisfy ``wanted(key)``."""
        for key in [key for key in list(self._wanted) if not wanted(key)]:
            self.forget(key)

    def busy(self) -> bool:
        return bool(self._wanted)

    def close(self, seconds: float = 3.0):
        with self._lock:
            self._closed = True
            threads = list(self._threads)
        self.keep_only(lambda key: False)
        for thread in threads:
            thread.join(seconds)

    def _work(self):
        me = threading.current_thread()
        while True:
            with self._lock:
                if not self._waiting:
                    self._threads.discard(me)
                    return
                request = self._waiting.pop()
            try:
                result = request.work(request.cancel)
            except Cancelled:
                continue
            except MultitoolError as error:
                result = error
            except OSError as error:
                result = any_file_problem(error)
            except Exception as error:          # unexpected: say it instead of waiting for ever
                result = MultitoolError(texts.WENT_WRONG, details=technical(error))
                applog.write(f'Library: {applog.without_paths(result.details)}')
            if not request.cancel.cancelled:
                self._post.done.emit(request, result)

    def _deliver(self, request: _Request, result):
        if self._wanted.get(request.key) is not request:        # not wanted any more, or asked anew since
            return
        del self._wanted[request.key]
        answer = request.answer()
        if answer is not None:
            answer(request.key, result)
