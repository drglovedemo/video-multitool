"""What the page shows of the findings: dates and places as people write them, equal ones once, one kind after the other. No Qt.

The findings themselves keep the words of the file, because a copy is searched for exactly those.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import texts

_DATE = re.compile(r'(\d{4})[-:/.](\d\d)[-:/.](\d\d)(?:[T ]+(\d\d):(\d\d)(?::\d\d(?:[.,]\d+)?)?\s*(Z|UTC|[+-]\d\d:?\d\d)?)?')
_PLACE = re.compile(r'([+-]?\d{1,2}(?:\.\d+)?)(?:,\s*|(?=[+-]))([+-]?\d{1,3}(?:\.\d+)?)(?:[+-]\d+(?:\.\d+)?)?(?:CRS\w+)?/?')
_MAKERS = re.compile(r'^(com\.apple\.(quicktime|itunes|proapps)|com\.android|com)\.', re.IGNORECASE)
_ORDER = list(texts.KINDS)


@dataclass(frozen=True)
class Line:
    kind: str
    says: str
    exact: str = ''             # as the file has it, where that is something else


def date(words: str) -> str:
    """"3 February 2001, 04:05" for the ways cameras and programs write it; '' for anything else."""
    found = _DATE.fullmatch(words.strip())
    if not found or not 1 <= int(found[2]) <= 12 or not 1 <= int(found[3]) <= 31:
        return ''
    day = texts.DAY.format(day=int(found[3]), month=texts.MONTHS[int(found[2]) - 1], year=int(found[1]))
    if not found[4]:
        return day
    whole = texts.DAY_TIME.format(day=day, time=f'{found[4]}:{found[5]}')
    world = found[6] in ('Z', 'UTC') or found[6] and not found[6][1:].strip('0:')
    return texts.WORLD_TIME.format(when=whole) if world else whole


def place(words: str) -> str:
    """"12.3456, −45.6789 (where it was made)"; '' for anything else."""
    found = _PLACE.fullmatch(words.strip())
    if not found or abs(float(found[1])) > 90 or abs(float(found[2])) > 180:
        return ''
    north, east = (f'{float(number):.4f}'.replace('-', '−') for number in found.groups()[:2])
    return texts.SPOT.format(north=north, east=east)


def _other(words: str) -> str:
    key, colon, value = words.partition(': ')
    if not colon or ' ' in key:
        return words
    if key.lower() == 'handler_name':
        return texts.TRACK_NAME.format(name=value)
    return f'{re.sub(r"[._-]+", " ", _MAKERS.sub("", key)).strip()}: {value}'


def _unread(words: str) -> bool:
    head, tail = texts.UNREAD.split('{where}')
    return words.startswith(head) and words.endswith(tail)


def say(kind: str, words: str) -> str:
    if kind == 'date':
        return date(words) or words
    if kind == 'place':
        return place(words) or words
    if kind == 'other':
        return texts.UNREAD_PLAIN if _unread(words) else _other(words)
    return words


def lines(findings) -> list[Line]:
    exact: dict[tuple[str, str], list[str]] = {}
    for one in findings:
        exact.setdefault((one.kind, say(one.kind, one.says)), []).append(one.says)
    made = [Line(kind, says, '\n'.join(was) if was != [says] else '') for (kind, says), was in exact.items()]
    return sorted(made, key=lambda line: _ORDER.index(line.kind))
