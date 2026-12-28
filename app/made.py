"""Which files a job has made, so that Activity can show them, whatever page it belongs to.

Everything the app makes goes through the output folder's guard (``core.safety``). Pages get theirs from ``guard`` here: it is the same
guard, sharing all it knows, that also notes for the job at work what it put in its place.
"""
from __future__ import annotations

import threading
from pathlib import Path
from weakref import WeakKeyDictionary

from core import safety
from core.jobs import Job

BACKUP = 'original-backup'          # the kind of the copy that ``core.safety`` keeps of an original: nothing the user asked for
_made: WeakKeyDictionary[Job, dict[Path, None]] = WeakKeyDictionary()       # (a dict keeps their order and has each only once)
_lock = threading.Lock()


def files(job: Job) -> list[Path]:
    """What this job made, in the order it was made."""
    with _lock:
        return list(_made.get(job, ()))


def guard(root=None) -> safety.OutputGuard:
    """``safety.current_guard``, for the pages (``Context.guard``)."""
    known = safety.current_guard(root)
    noting = object.__new__(_Noting)
    noting.__dict__ = known.__dict__            # one guard for each folder: its list, its locks and what it has read are shared
    noting.job = _job_here()
    return noting


def _job_here() -> Job | None:
    return getattr(threading.current_thread(), 'job', None)


class _Noting(safety.OutputGuard):
    __slots__ = ('job',)            # beside what is shared; None when it was asked for outside a job

    def _note(self, path: Path, instead_of: Path | None = None) -> Path:
        job = self.job or _job_here()
        if job is not None:
            with _lock:
                mine = _made.setdefault(job, {})
                mine.pop(instead_of, None)
                mine[path] = None
        return path

    def finalize(self, *args, kind: str = '', **named) -> Path:
        path = super().finalize(*args, kind=kind, **named)
        return path if kind == BACKUP else self._note(path)

    def replace_own(self, *args, **named) -> Path:
        return self._note(super().replace_own(*args, **named))

    def publish_beside(self, *args, **named) -> Path:
        return self._note(super().publish_beside(*args, **named))

    def rename_own(self, path, *args, **named) -> Path:
        return self._note(super().rename_own(path, *args, **named), instead_of=Path(path))

    def replace_original(self, *args, **named) -> safety.Replaced:
        replaced = super().replace_original(*args, **named)
        self._note(replaced.path)
        return replaced
