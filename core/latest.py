"""Runs one piece of slow work at a time on a thread and hands the newest answer to the window.

For work that is repeated while a person moves through a video or types: it is not a job, so it does not fill Activity. Asking
again stops what is running (ffmpeg with it). The thread never touches Qt; the window collects the answer with a timer.
"""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, QTimer

from . import proc

LOOK_EVERY = 20         # ms


class Latest(QObject):
    """``ask(what)`` runs ``work(what, cancel)``; asked again meanwhile, the running one is stopped and only the newest
    answer reaches ``done(what, answer)``. ``answer`` is the exception if the work raised one."""

    def __init__(self, work, done, parent=None):
        super().__init__(parent)
        self.work, self.done = work, done
        self.wanted = None                  # (what,) still to be answered
        self._running = None                # (what,) the thread has
        self._thread: threading.Thread | None = None
        self._cancel = None
        self._answer: list = []
        self._timer = QTimer(self)
        self._timer.setInterval(LOOK_EVERY)
        self._timer.timeout.connect(self._look)

    @property
    def busy(self) -> bool:
        return self.wanted is not None

    def ask(self, what):
        self.wanted = (what,)
        if self._cancel is not None:
            self._cancel.cancel()
        self._start()

    def forget(self):
        self.wanted = None
        if self._cancel is not None:
            self._cancel.cancel()

    def _start(self):
        if self._thread is not None or self.wanted is None:
            return
        self._running = self.wanted
        answer = self._answer = []
        cancel = self._cancel = proc.CancelToken()
        what = self._running[0]

        def run():
            try:
                answer.append(self.work(what, cancel))
            except Exception as error:      # handed over: the page says it in words
                answer.append(error)
        self._thread = threading.Thread(target=run, name='frames-latest', daemon=True)
        self._thread.start()
        self._timer.start()

    def _look(self):
        if self._thread is None or self._thread.is_alive():
            return
        self._thread = None
        self._cancel = None
        self._timer.stop()
        running, self._running = self._running, None
        if self.wanted is running:
            self.wanted = None
            self.done(running[0], self._answer[0])
        else:
            self._start()

    def stop(self):
        """The app closes: what runs is stopped and nothing more is told."""
        self.forget()
        self._timer.stop()
        if self._thread is not None:
            self._thread.join(5)
            self._thread = None
