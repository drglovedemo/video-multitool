"""Background jobs with progress and cancel, shown in the Activity panel.

A job runs ``fn(job)`` on a worker thread. Inside, call ``job.report(...)``,
``job.log(...)`` and check ``job.token`` (a core.proc.CancelToken; pass it to
proc/encode calls so Cancel stops running programs immediately).

A job that makes a video uses the whole computer (``submit(..., heavy=True)``): one at a time runs, the next ones wait for it.
While any job runs that the user started, the computer does not go to sleep.
"""
from __future__ import annotations

import threading
import time
import traceback
from collections import deque
from datetime import datetime

from PySide6.QtCore import QObject, Qt, QTimer, Signal

from . import applog, texts
from .errors import Cancelled, MultitoolError, ProcessFailed, file_problem, plain_failure
from .awake import Awake
from .proc import CancelToken

QUEUED, RUNNING, DONE, FAILED, CANCELLED = 'Queued', 'Running', 'Done', 'Failed', 'Cancelled'
KEPT_LINES = 500         # a job keeps its last log lines for its Details window (the whole log is in Activity → Log)
KEPT_JOBS = 200          # finished jobs kept in the list; older ones leave it by themselves
_UNSET = object()
_LOOK_S = 0.2            # a waiting job looks this often whether it was cancelled


class Job(QObject):
    changed = Signal()
    logged = Signal(str)
    finished = Signal(object)      # result (None if failed or cancelled)
    failed = Signal(str)

    def __init__(self, title: str, tool: str, fn, parent=None, ask_before_close: bool = True, quiet: bool = False):
        super().__init__(parent)
        self.title = title
        # False for quick background checks that can simply be stopped when the window closes.
        self.ask_before_close = ask_before_close and not quiet
        self.quiet = quiet                      # the app does it by itself: Activity lists it, nothing else speaks of it
        self.tool = tool
        self.fn = fn
        self.token = CancelToken()
        self.state = QUEUED
        self.progress: float | None = 0.0
        self.message = ''
        self.result = None
        self.error = ''
        self.problem: Exception | None = None    # what made it fail (e.g. ToolMissing), for a fix button
        self.details = ''                        # the technical part of why it failed: only for Details and the log
        self.started_at = datetime.now()
        self._lines: deque[str] = deque(maxlen=KEPT_LINES)
        self._lines_lock = threading.Lock()
        self.thread: threading.Thread | None = None
        self.line: _Line | None = None           # where it waits its turn (heavy jobs)
        self.worked_s = 0.0                      # how long the work took, without the waiting

    @property
    def active(self) -> bool:
        return self.state in (QUEUED, RUNNING)

    @property
    def waiting(self) -> bool:
        """It waits for another job to end; ``message`` says for which. ``start_now`` ends that."""
        return self.line is not None and self.line.has_waiting(self) and not self.token.cancelled

    def start_now(self):
        """Do not wait any longer: work beside the others."""
        if self.line is not None:
            self.line.let_pass(self)

    def report(self, progress=_UNSET, message: str | None = None):
        """Thread-safe progress update. progress: 0-100, or None for 'busy'."""
        if progress is not _UNSET:
            self.progress = progress
        if message is not None:
            self.message = message
        self.changed.emit()

    def log(self, text: str):
        text = applog.without_paths(text)
        with self._lines_lock:
            self._lines.append(text)
        line = f'[{self.title}] {text}'
        applog.write(line)                  # from here, not from the window: it is in the file even if the app dies now
        self.logged.emit(line)

    def lines(self) -> list[str]:
        """What this job wrote to the log (its last ``KEPT_LINES`` lines), oldest first. Safe from any thread."""
        with self._lines_lock:
            return list(self._lines)

    def cancel(self):
        if self.active:
            self.token.cancel()
            self.message = texts.JOB_CANCELLING
            self.changed.emit()

    def start(self):
        thread = threading.Thread(target=self._run, name=f'job:{self.title}', daemon=True)
        thread.job = self                       # so the tests can wait for it (conftest.py)
        self.thread = thread
        if self.line is not None:
            self.line.join(self)
        try:
            thread.start()
        except RuntimeError as error:           # the computer gives no more threads: it failed, and nobody waits for it
            self.thread = None
            if self.line is not None:
                self.line.leave(self)
            self._unexpected(error)
            QTimer.singleShot(0, self, self._tell)      # whoever started it does not have it in hand yet

    def _run(self):
        begun = None
        try:
            if self.line is not None:
                self.line.wait(self)            # stays "Queued" meanwhile; Cancelled if it is cancelled there
            begun = time.monotonic()
            self.state = RUNNING
            self.changed.emit()
            self.token.check()                  # cancelled before it began: nothing is started
            self.result = self.fn(self)
            self.state = CANCELLED if self.token.cancelled else DONE
            if self.state == DONE:
                self.progress = 100.0
        except Cancelled:
            self.state = CANCELLED
            self.message = texts.CANCELLED
        except MultitoolError as error:
            self._fail(error)
        except Exception as error:
            problem = file_problem(error) if isinstance(error, OSError) else None
            if problem is not None:      # disk full, access denied…: a message the user can act on
                self._fail(problem)
            else:                        # unexpected: keep the app alive and log the details
                self._unexpected(error)
        finally:
            if self.line is not None:
                self.line.leave(self)
        self.worked_s = 0.0 if begun is None else time.monotonic() - begun
        self._tell()

    def _tell(self):
        """It is over."""
        self.changed.emit()
        if self.state == FAILED:
            self.failed.emit(self.error)
        self.finished.emit(self.result if self.state == DONE else None)

    def _unexpected(self, error: Exception):
        self.state = FAILED
        self.error = self.message = texts.UNEXPECTED
        self.details = applog.without_paths(f'{type(error).__name__}: {error}')
        self.log(applog.without_paths(''.join(traceback.format_exception(error))))

    def _fail(self, error: MultitoolError):
        if type(error) is ProcessFailed:         # a program's own words are for Details
            error = plain_failure(error)
        self.state = FAILED
        self.problem = error
        self.error = str(error)
        self.message = str(error).splitlines()[0] if str(error) else texts.JOB_FAILED
        self.details = applog.without_paths(error.details)
        self.log(type(error).__name__ if error.names_files else str(error))
        if self.details:
            self.log(self.details)


class _Line:
    """The heavy jobs: one works, the others wait in the order in which they came. Each waits on its own thread, so cancelling
    one, closing the app and restarting for an update need nothing special for it."""

    def __init__(self):
        self._moved = threading.Condition()
        self._waiting: list[Job] = []
        self._working: list[Job] = []

    def join(self, job: Job):
        """From the window's thread, as the job starts: this makes the order."""
        with self._moved:
            self._waiting.append(job)

    def has_waiting(self, job: Job) -> bool:
        with self._moved:
            return job in self._waiting and bool(self._working or self._waiting[0] is not job)

    def _ahead(self, job: Job) -> Job | None:
        """The job it waits for. One that was cancelled holds nobody up, however long it takes to end."""
        working = [other for other in self._working if not other.token.cancelled]
        if working:
            return working[0]
        before = [other for other in self._waiting[:self._waiting.index(job)] if not other.token.cancelled]
        return before[0] if before else None

    def wait(self, job: Job):
        """On the job's own thread, until it is its turn."""
        while True:
            with self._moved:
                if job not in self._waiting:            # let_pass
                    return
                job.token.check()
                ahead = self._ahead(job)
                if ahead is None:
                    self._pass(job)
                    return
            message = texts.JOB_WAITING.format(title=ahead.title)
            if job.message != message:
                job.report(message=message)
            with self._moved:
                if job in self._waiting and self._ahead(job) is ahead:
                    self._moved.wait(_LOOK_S)

    def _pass(self, job: Job):
        self._waiting.remove(job)
        self._working.append(job)
        job.message = ''
        self._moved.notify_all()

    def let_pass(self, job: Job):
        with self._moved:
            if job in self._waiting:
                self._pass(job)

    def leave(self, job: Job):
        with self._moved:
            for jobs in (self._waiting, self._working):
                if job in jobs:
                    jobs.remove(job)
            self._moved.notify_all()


class JobManager(QObject):
    added = Signal(object)
    ended = Signal(object)          # a job is over (its ``state`` says how), after its own listeners were told
    _told = Signal(object)
    removed = Signal(object)        # an old finished job left the list by itself (KEPT_JOBS)

    def __init__(self, log=None, parent=None):
        super().__init__(parent)
        self.jobs: list[Job] = []
        self.stopping = False                   # stop() was called: the app is closing
        self._log = log
        self._told.connect(self._forget, Qt.ConnectionType.QueuedConnection)
        self._line = _Line()
        self._awake = Awake(screen=False)

    def submit(self, title: str, tool: str, fn, *, on_done=None, on_failed=None, start=True,
               ask_before_close: bool = True, heavy: bool = False, quiet: bool = False) -> Job:
        """Create and start a job. Call from the GUI thread.

        ask_before_close=False: closing the window stops this job without asking (for quick checks).
        heavy=True: it makes a video. While another such job works it waits (``job.waiting``, ``job.message``).
        quiet=True: nobody asked for it (a new version is fetched). It stands in Activity, and nowhere else: not in the bottom bar, no
        question when the window closes, no sign when it is done, and the computer may go to sleep over it.
        """
        if quiet and heavy:
            raise ValueError('what makes a video is never quiet')
        job = Job(title, tool, fn, parent=self, ask_before_close=ask_before_close, quiet=quiet)
        job.line = self._line if heavy else None
        job.changed.connect(self._stay_awake)
        if self._log:
            job.logged.connect(self._log)
        if on_done:
            job.finished.connect(on_done)
        if on_failed:
            job.failed.connect(on_failed)
        if self.stopping:
            job.token.cancel()
        job.finished.connect(lambda _result, job=job: QTimer.singleShot(0, self, lambda: self._let_go(job)))
        self.jobs.append(job)
        self.added.emit(job)
        if start:
            job.start()
        return job

    def _let_go(self, job: Job):
        """After everyone has had a finished job's answer: forget its work and its result, which can hold a
        whole library, and take the oldest finished jobs off a long list. Its title, state and log lines stay."""
        if job.thread is not None and job.thread.is_alive():        # still telling the others that it finished
            QTimer.singleShot(20, self, lambda: self._let_go(job))
            return
        self._told.emit(job)            # its answers wait in the window's queue: this one stands behind them

    def _forget(self, job: Job):
        self.ended.emit(job)
        job.fn = job.result = None
        finished = [j for j in self.jobs if not j.active]
        for old in finished[:-KEPT_JOBS]:
            self.jobs.remove(old)
            self.removed.emit(old)

    def _stay_awake(self):
        """The computer must not go to sleep over the user's work; a quick check of the app's own is no reason to stay awake."""
        self._awake.keep(not self.stopping and any(job.ask_before_close and job.thread is not None for job in self.active()))

    def active(self, tool: str | None = None) -> list[Job]:
        return [j for j in self.jobs if j.active and (tool is None or j.tool == tool)]

    def at_work(self) -> list[Job]:
        """The active ones somebody should hear of: without the quiet ones."""
        return [job for job in self.active() if not job.quiet]

    def cancel_all(self):
        """Also the quiet ones: the app is closing."""
        for job in self.active():
            job.cancel()

    def cancel_work(self):
        """Everything somebody asked for (Cancel all in Activity)."""
        for job in self.at_work():
            job.cancel()

    def stop(self, seconds: float, longer: float = 0.0, busy=lambda: False) -> bool:
        """The app is closing: cancel every job, start nothing new, and wait for the job threads to end, so none is cut
        off in the middle of a file. Waits ``seconds`` at most, or ``longer`` while ``busy()`` says something
        must not be interrupted. False: a job is still running after that.

        The jobs' signals are off from here on: an answer arriving now would open its message box in a window that is
        gone, and the app would wait for that box."""
        if self.stopping:                       # already waited for them
            return not self._threads()
        self.stopping = True
        for job in self.jobs:                   # before they are cancelled: one that ends at once would still answer
            job.blockSignals(True)
        self.cancel_all()
        begun = time.monotonic()
        while threads := self._threads():
            if time.monotonic() - begun >= (max(seconds, longer) if busy() else seconds):
                return False
            threads[0].join(0.05)
        self._stay_awake()
        return True

    def _threads(self) -> list[threading.Thread]:
        return [job.thread for job in self.jobs if job.thread is not None and job.thread.is_alive()]

    def clear_finished(self):
        self.jobs = [j for j in self.jobs if j.active]
