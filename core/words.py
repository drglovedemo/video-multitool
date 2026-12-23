"""Sizes, times and time left, written the same way on every page. No Qt."""
from __future__ import annotations

from . import words_texts as texts


def size(count: float) -> str:
    """"812 MB", "96.4 MB", "4.72 GB": three figures, in thousands as drives and upload limits count."""
    for unit, name in ((1e9, 'GB'), (1e6, 'MB')):
        if count >= unit * 0.9995:
            return f'{_three(count / unit)} {name}'
    return f'{max(1, round(count / 1000))} KB' if count else '0 KB'


def _three(value: float) -> str:
    digits = 0 if value >= 99.95 else 1 if value >= 9.995 else 2
    text = f'{value:.{digits}f}'
    return text.rstrip('0').rstrip('.') if '.' in text else text


def clock(seconds: float, digits: int = 0) -> str:
    """"2:10", "1:02:03"; with ``digits`` 1 "2:10.4". Cut, not rounded: never shows a time that is not reached yet."""
    step = 10 ** digits
    units = int(max(0.0, seconds) * step + 1e-6)
    whole, rest = divmod(units, step)
    minutes, part = divmod(whole, 60)
    hours, minutes = divmod(minutes, 60)
    text = f'{hours}:{minutes:02d}:{part:02d}' if hours else f'{minutes}:{part:02d}'
    return f'{text}.{rest:0{digits}d}' if digits else text


def _left(seconds: float) -> tuple[str, dict]:
    """Which wording fits, and its numbers. Rounded up, coarser the longer it is: an estimate should not look exact."""
    if seconds < 55:
        whole = max(1, round(seconds)) if seconds < 10 else 5 * round(seconds / 5)
        return 'seconds', {'count': whole}
    minutes = max(1, round(seconds / 60))
    if minutes < 60:
        return 'minutes', {'count': minutes}
    hours, rest = divmod(5 * round(minutes / 5), 60)
    return ('hours', {'count': hours}) if not rest else ('both', {'hours': hours, 'minutes': rest})


def short_left(seconds: float | None) -> str:
    """"20 s left", for a narrow place; '' while unknown."""
    if seconds is None:
        return ''
    kind, numbers = _left(seconds)
    return texts.SHORT_LEFT[kind].format(**numbers)


def about_left(seconds: float | None) -> str:
    """"About 4 minutes left." as a sentence; '' while unknown."""
    if seconds is None:
        return ''
    kind, numbers = _left(seconds)
    return texts.ABOUT_LEFT[kind].format(**numbers)


def shorter(before: float, after: float) -> str:
    """"88% smaller", "12% bigger", "same size"."""
    if not before:
        return ''
    change = round((after / before - 1) * 100)
    if not change:
        return texts.SAME_SIZE
    return (texts.SMALLER if change < 0 else texts.BIGGER).format(percent=min(99, -change) if change < 0 else change)
