"""Runs one piece of slow work at a time on a thread and hands the newest answer to the window.

For work that is repeated while a person types (the preview): it is not a job, so it does not fill Activity. The thread never
touches Qt; the window's thread collects its answer with a timer.
"""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, QTimer

LOOK_EVERY = 20         # ms


class Latest(QObject):
    """``ask(what)`` runs ``work(what)``; asked again meanwhile, only the newest ``what`` is worked on next and only its
    answer reaches ``done(what, answer)``. ``answer`` is the exception if the work raised one."""

    def __init__(self, work, done, parent=None):
        super().__init__(parent)
        self.work, self.done = work, done
        self.wanted = None                  # (what,) still to be answered
        self._running = None                # (what,) the thread has
        self._thread: threading.Thread | None = None
        self._answer: list = []
        self._timer = QTimer(self)
        self._timer.setInterval(LOOK_EVERY)
        self._timer.timeout.connect(self._look)

    def ask(self, what):
        self.wanted = (what,)
        self._start()

    def forget(self):
        self.wanted = None

    @property
    def busy(self) -> bool:
        return self.wanted is not None

    def _start(self):
        if self._thread is not None or self.wanted is None:
            return
        self._running = self.wanted
        answer = self._answer = []
        what = self._running[0]

        def run():
            try:
                answer.append(self.work(what))
            except Exception as error:      # handed over: the page says it in words
                answer.append(error)
        self._thread = threading.Thread(target=run, name='qr-work', daemon=True)
        self._thread.start()
        self._timer.start()

    def _look(self):
        if self._thread is None or self._thread.is_alive():
            return
        self._thread = None
        self._timer.stop()
        running, self._running = self._running, None
        if self.wanted is running:
            self.wanted = None
            self.done(running[0], self._answer[0])
        else:
            self._start()

    def stop(self):
        """The app closes: nothing more is told."""
        self.wanted = None
        self._timer.stop()
        if self._thread is not None:
            self._thread.join(5)
            self._thread = None
