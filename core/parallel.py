"""Running one step for many files at the same time.

``run_all`` keeps every guarantee of a plain loop: results come back in the
original order, one failing item never stops the others, Cancel stops items that
have not started yet (and the CancelToken kills the programs of those that
have), and an unexpected bug is re-raised to the caller instead of being lost. A problem with a file or drive is
never a bug of the whole batch: only its item fails.

How many run at once comes from Settings ("parallel_files"; 0 means automatic).
"""
from __future__ import annotations

import os
import threading
import traceback
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager

from . import applog, safety, settings
from .errors import MultitoolError, any_file_problem, file_problem

NOT_RUN = object()      # outcome of an item that never started (the batch was cancelled first)
MAX_WORKERS = 32
MOST_FILES = 2          # videos at once at most: graphics cards also allow only a few encodes together


def auto_files() -> int:
    """Videos at once when Settings says 0: one. A video encoder uses every core by itself; more at once is not faster
    and makes the computer harder to use. Settings allows ``MOST_FILES``."""
    return 1


def _setting(key: str, automatic: int) -> int:
    try:
        value = int(settings.current().get(key) or 0)
    except (TypeError, ValueError):
        value = 0
    return max(1, min(MAX_WORKERS, value if value > 0 else automatic))


def file_workers() -> int:
    """How many videos to work on at the same time."""
    return min(MOST_FILES, _setting('parallel_files', auto_files()))


def run_all(fn, items, *, workers: int, cancel=None) -> list:
    """Call ``fn(index, item)`` for every item, at most ``workers`` at a time.

    Returns one outcome per item, in the original order: the return value, the
    MultitoolError it raised (Cancelled included), or NOT_RUN if the batch was
    cancelled before it started. A file problem (OSError: disk full, access denied, file in use, drive
    unplugged…) becomes a FileProblem for that item only; one the app has no words for is also written to the
    log in full. Any other exception is raised after the items already running have finished.
    """
    items = list(items)
    outcomes = [NOT_RUN] * len(items)
    workers = max(1, min(int(workers or 1), len(items) or 1))

    def stopped():
        return cancel is not None and cancel.cancelled

    if workers == 1:
        for index, item in enumerate(items):
            if stopped():
                break
            try:
                outcomes[index] = fn(index, item)
            except MultitoolError as error:
                outcomes[index] = error
            except OSError as error:            # disk full, access denied…: only this item fails
                outcomes[index] = _problem(error)
        return outcomes

    failure: BaseException | None = None
    queue = iter(enumerate(items))
    running = {}
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix='multitool-worker') as pool:
        def submit_next() -> bool:
            if failure is not None or stopped():
                return False
            nxt = next(queue, None)
            if nxt is None:
                return False
            running[pool.submit(fn, *nxt)] = nxt[0]
            return True

        for _ in range(workers):
            if not submit_next():
                break
        while running:
            finished, _ = wait(running, return_when=FIRST_COMPLETED)
            for future in finished:
                index = running.pop(future)
                try:
                    outcomes[index] = future.result()
                except MultitoolError as error:
                    outcomes[index] = error
                except OSError as error:            # disk full, access denied…: only this item fails
                    outcomes[index] = _problem(error)
                except BaseException as error:
                    if failure is None:             # a bug: report it, after the others finish
                        failure = error
                submit_next()
    if failure is not None:
        raise failure
    return outcomes


def _problem(error: OSError) -> MultitoolError:
    """The FileProblem for an OSError. The log gets the details of one that is not among the expected ones."""
    if file_problem(error) is None:
        safety.note(applog.without_paths(''.join(traceback.format_exception(error))))
    return any_file_problem(error)


class Progress:
    """Overall percentage of a batch whose items progress at the same time (thread-safe enough:
    each item only writes its own slot)."""

    def __init__(self, total: int, report):
        self.parts = [0.0] * max(1, total)
        self.report = report

    def set(self, index: int, percent):
        if percent is None:
            return
        self.parts[index] = max(0.0, min(100.0, float(percent)))
        self.report(sum(self.parts) / len(self.parts))


class NameOrder:
    """Keeps file naming exactly as it is when files are done one at a time.

    Two items that publish the same file name (``clip.mov`` and ``clip.mkv`` both becoming
    ``clip.mp4``) get "clip.mp4" and "clip (1).mp4" in list order, not in whichever order
    they happen to finish. Only same-named items wait for each other; the rest never wait.
    Items start in list order, so an item only ever waits for one that is already running.

    Use ``with order.turn(index):`` around publishing, and call ``order.finish(index)`` when the
    item is over, however it ended.
    """

    def __init__(self, names):
        self._earlier: list[list[int]] = []
        seen: dict[str, list[int]] = {}
        for index, name in enumerate(names):
            key = os.path.normcase(str(name))
            self._earlier.append(list(seen.get(key, [])))
            seen.setdefault(key, []).append(index)
        self._done: set[int] = set()
        self._cond = threading.Condition()

    @contextmanager
    def turn(self, index: int):
        with self._cond:
            self._cond.wait_for(lambda: all(j in self._done for j in self._earlier[index]))
        yield

    def finish(self, index: int):
        with self._cond:
            self._done.add(index)
            self._cond.notify_all()
