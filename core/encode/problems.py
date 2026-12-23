"""What can go wrong while a video is made, with the numbers a page may want to show."""
from __future__ import annotations

import math
from functools import wraps

from ..errors import ConversionError, any_file_problem
from . import texts


def clock(seconds: float) -> str:
    """0:54, 12:03, 1:02:03."""
    whole = int(max(0.0, seconds))
    minutes, rest = divmod(whole, 60)
    hours, minutes = divmod(minutes, 60)
    return f'{hours}:{minutes:02d}:{rest:02d}' if hours else f'{minutes}:{rest:02d}'


def megabytes(size: float, *, up: bool = False) -> str:
    """1.5 MB, 48 MB, 1.2 GB; in thousands, as drives and upload limits count. ``up``: never less than it really is."""
    unit, name = (1e9, 'GB') if size >= 999.5e6 else (1e6, 'MB')
    digits = 0 if name == 'MB' and size >= 9.95e6 else 1
    amount = size / unit * 10 ** digits
    amount = (math.ceil(amount) if up else round(amount)) / 10 ** digits
    return f'{amount:.{digits}f} {name}'


class CannotFit(ConversionError):
    """The wanted size is too small for the length. ``smallest``: bytes that would work."""

    def __init__(self, wanted: int, seconds: float, smallest: int):
        super().__init__(texts.CANNOT_FIT.format(length=clock(seconds), wanted=megabytes(wanted),
                                                 smallest=megabytes(smallest, up=True)))
        self.smallest = smallest


class Damaged(ConversionError):
    """The source cannot be read from ``at`` on (seconds from its start)."""

    def __init__(self, at: float):
        super().__init__(texts.DAMAGED_AT.format(time=clock(at)))
        self.at = at


class TooShort(ConversionError):
    """The result ends too early, after ``made`` seconds."""

    def __init__(self, made: float, wanted: float):
        super().__init__(texts.TOO_SHORT.format(made=clock(made), wanted=clock(wanted)))
        self.made = made


def in_words(work):
    """A drive or folder that fails in the middle of ``work`` also becomes a sentence (FileProblem), not an OSError."""
    @wraps(work)
    def with_words(*args, **options):
        try:
            return work(*args, **options)
        except OSError as error:
            raise any_file_problem(error) from error
    return with_words
