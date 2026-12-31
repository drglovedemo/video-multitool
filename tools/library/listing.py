"""The list as a CSV file, for a spreadsheet. No Qt."""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from . import plays, texts
from .copies import OUTPUT
from .logic import Video

COLUMNS = ('title', 'show', 'season', 'episode', 'year', 'length', 'picture', 'codec', 'size', 'added', 'state', 'file', 'folder')
_FORMULA = '=+-@\t\r'           # a spreadsheet would work out a cell that begins with one of these


def _cell(value) -> str:
    text = '' if value is None else str(value)
    return f"'{text}" if text[:1] and text[0] in _FORMULA else text


def _length(seconds: float | None) -> str:
    whole = round(seconds or 0)
    return f'{whole // 3600}:{whole // 60 % 60:02}:{whole % 60:02}' if whole else ''


def _day(video: Video) -> str:
    try:
        return datetime.fromtimestamp(video.added / 1e9).strftime('%Y-%m-%d') if video.added else ''
    except (OSError, OverflowError, ValueError):
        return ''


def row(video: Video, state: str) -> list[str]:
    values = {'title': video.title, 'show': video.show, 'season': video.season, 'episode': video.episode, 'year': video.year,
              'length': _length(video.seconds), 'picture': f'{video.width}x{video.height}' if video.width else '',
              'codec': plays.codec_name(video.codec) if video.codec else '', 'size': video.size, 'added': _day(video), 'state': state,
              'file': video.path.name, 'folder': video.path.parent}
    return [_cell(values[name]) for name in COLUMNS]


def save(rows: list[list[str]], guard, cancel=None) -> Path:
    """A new file in the page's folder; one that is there keeps its name."""
    with guard.workspace(OUTPUT) as workspace:
        temp = workspace / 'list.csv'
        with open(temp, 'x', encoding='utf-8-sig', errors='replace', newline='') as out:        # (the mark at the front: Excel reads accents then)
            writer = csv.writer(out)
            writer.writerow([texts.CSV_COLUMNS[name] for name in COLUMNS])
            writer.writerows(rows)
        return guard.finalize(temp, guard.folder(OUTPUT), texts.CSV_NAME, kind='list', cancel=cancel)
