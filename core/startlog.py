"""Start-up timing log of a start with a video. Notes how long each step took, up to the video's first picture in the window (or ``LIMIT_S``, when none
comes: a song has none), and adds one line to ``startup-times.log`` next to settings.json (the last 30 starts are kept). After a slow start, that
line says which step was slow. Thread-safe. Never raises: a log that cannot be written is skipped."""
from __future__ import annotations

import threading
import time

from . import system

KEEP = 30                   # lines kept in the log
LIMIT_S = 60                # after the window is up: then the line is written without a picture
FILE_NAME = 'startup-times.log'

_lock = threading.Lock()
_started: float | None = None
_steps: list[tuple[str, float]] = []
_done = False
_waiting: list = []


def begin():
    """Start noting steps (only ``app.main`` calls this)."""
    global _started
    _started = system.process_started()
    note('Python running')


def note(step: str):
    with _lock:
        if _started is not None and not _done and all(name != step for name, _ in _steps):
            _steps.append((step, time.time() - _started))


def line() -> str:
    with _lock:
        steps = sorted(_steps, key=lambda s: s[1])
    return time.strftime('%Y-%m-%d %H:%M') + '  ' + ' | '.join(f'{name} {seconds:.2f} s' for name, seconds in steps)


def when_finished(callback) -> bool:
    """Call ``callback()`` once, at ``finish()``: what can wait until the first picture is there. It is called while the window is painted, so it
    may only ask for something. False: nothing is being noted, and it will never be called."""
    with _lock:
        if _started is None or _done:
            return False
        _waiting.append(callback)
        return True


def finish(step: str) -> threading.Thread | None:
    """Note the last step and write the line, on a thread of its own: this is called while the window is painted. Only the first call does anything."""
    global _done
    if _started is None or _done:
        return None
    note(step)
    with _lock:
        _done = True
        waiting = _waiting[:]
        _waiting.clear()
    for callback in waiting:
        try:
            callback()
        except RuntimeError:            # the window is gone
            pass
    writer = threading.Thread(target=_write, name='startlog')
    writer.start()
    return writer


def _write():
    try:
        from .settings import config_path
        path = config_path().parent / FILE_NAME
        old = path.read_bytes().decode('utf-8', 'replace').splitlines() if path.is_file() else []
        lines = (old + [line()])[-KEEP:]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(('\n'.join(lines) + '\n').encode('utf-8'))
    except OSError:
        pass
