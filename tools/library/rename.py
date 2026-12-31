"""File names from the details: "Show - S01E02 - Title". No Qt.

Only files this app made (its list of created files, ``OutputGuard``) are ever renamed, in their own folder, never over another file, and
only while they are exactly as the app made them: what another program changed since is the user's own business. All others stay as
they are, and ``plan`` says why.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from core import safety
from core.errors import Cancelled, FileProblem, any_file_problem
from core.tags import save

from . import logic, texts

PATTERNS = {'episode': ('show', 'season', 'episode'), 'film': ('title', 'year'), 'title': ('title',)}      # and what each one needs
BACKUP = 'original-backup'      # copies of originals kept for safety (core/safety.py): found again by their names
CHANGED = 'changed'             # the kind a file gets on the list when somebody changed it while it was renamed
# What Windows does not allow in a name, as people write it by hand.
_PLAIN = str.maketrans({'/': '-', '\\': '-', '|': '-', ':': ' -', '"': "'", '<': '(', '>': ')', '?': '', '*': ''})


def _part(text: str) -> str:
    return ' '.join(text.translate(_PLAIN).split()).strip('. ')


def missing(video, pattern: str) -> list[str]:
    """The details the pattern needs and the video does not have."""
    return [name for name in PATTERNS[pattern] if (value := getattr(video, name)) is None or value == '' or isinstance(value, str) and not _part(value)]


def file_name(video, pattern: str) -> str:
    """The new name, with the file's ending; '' when a detail for it is missing."""
    if missing(video, pattern):
        return ''
    title = _part(video.title)
    if pattern == 'episode':
        stem = f'{_part(video.show)} - S{video.season:02}E{video.episode:02}' + (f' - {title}' if title else '')
    elif pattern == 'film':
        stem = f'{title} ({_part(video.year[:4])})'
    else:
        stem = title
    path = video.path
    longest = max(24, safety.OutputGuard.longest_name(path.parent)) - len(path.suffix)
    while len(stem.encode('utf-16-le', 'surrogatepass')) // 2 > longest:        # (an emoji counts twice)
        stem = stem[:-1]
    return safety.safe_filename(stem.rstrip('. ') + path.suffix)


@dataclass
class Look:
    """What the disk and the app's list say about these files (read beside the window)."""
    made: dict[str, dict]           # the files this app made: key -> their entry in the list
    taken: dict[str, set[str]]      # a folder's key -> the names in it, in small letters
    gone: set[str]


@dataclass
class Planned:
    video: logic.Video              # the line of the list
    name: str = ''                  # the new name; '': it stays as it is, because
    why: str = ''


def made_here(guard) -> dict[str, dict]:
    return {logic.key_of(guard.root / str(entry.get('path'))): entry for entry in guard.entries()}


def look(videos, guard) -> Look:
    made, taken, gone = made_here(guard), {}, set()
    for path in (video.now.path for video in videos):
        key, folder = logic.key_of(path), logic.key_of(path.parent)
        if key not in made:
            continue
        if not path.is_file():
            gone.add(key)
        elif folder not in taken:
            taken[folder] = {name.casefold() for name in os.listdir(path.parent)}
    return Look(made, taken, gone)


def plan(videos, pattern: str, seen: Look, edited=()) -> list[Planned]:
    """What each file would be called, in this order: a name that is taken, also by one renamed just before, gets " (1)". ``edited``: the keys
    of the files with edits that were not saved."""
    taken = {folder: set(names) for folder, names in seen.taken.items()}
    planned, done = [], set()
    for video in videos:
        file, key = video.now, logic.key_of(video.now.path)
        if key not in seen.made or key in done:                     # (two lines can mean the same copy)
            planned.append(Planned(video, why=texts.STAYS_ORIGINAL if key not in seen.made else texts.STAYS_TWICE))
        elif seen.made[key].get('kind') in (BACKUP, CHANGED):
            planned.append(Planned(video, why=texts.STAYS_BACKUP if seen.made[key].get('kind') == BACKUP else texts.STAYS_CHANGED))
        elif key in seen.gone:
            planned.append(Planned(video, why=texts.STAYS_GONE))
        elif key in edited:
            planned.append(Planned(video, why=texts.STAYS_UNSAVED))
        elif lacking := missing(file, pattern):
            names = ', '.join(texts.FIELDS[name].lower() for name in lacking)
            planned.append(Planned(video, why=texts.STAYS_MISSING.format(fields=names)))
        else:
            name = _free(file_name(file, pattern), file.path.name, taken[logic.key_of(file.path.parent)])
            planned.append(Planned(video, name) if name else Planned(video, why=texts.STAYS_NAMED))
        done.add(key)
    return planned


def _free(wanted: str, now: str, taken: set[str]) -> str:
    """The name the file gets when ``wanted`` may be taken; '' when it has it already."""
    stem, suffix = Path(wanted).stem, Path(wanted).suffix
    name, number = wanted, 0
    while name.casefold() != now.casefold() and name.casefold() in taken:
        number += 1
        name = f'{stem} ({number}){suffix}'
    if name == now or number and name.casefold() == now.casefold():         # "Tides (1)" beside "Tides": nothing better is free
        return ''
    taken.discard(now.casefold())
    taken.add(name.casefold())
    return name


def rename(path: Path, name: str, guard, cancel=None) -> Path:
    """Give one of the app's own files its new name. A MultitoolError says why it stayed as it was."""
    try:
        entry = made_here(guard).get(logic.key_of(path))
        if entry is None or not guard.is_own(path):
            raise FileProblem(texts.STAYS_ORIGINAL)
        if entry.get('kind') == BACKUP:
            raise FileProblem(texts.STAYS_BACKUP)
        if entry.get('kind') == CHANGED or not guard.unchanged_since_recorded(path, cancel):
            raise FileProblem(texts.STAYS_CHANGED)
        if cancel is not None and cancel.cancelled:
            raise Cancelled()
        save.wait_until_free(path, cancel)          # (a picture of it may just have been read)
        # The list goes on saying which file it was made from.
        new = guard.rename_own(path, name, source=entry.get('source'), kind=entry.get('kind') or '')
    except OSError as error:
        raise any_file_problem(error) from error
    if new.name == path.name:
        raise FileProblem(texts.STAYS_IN_USE)
    now = made_here(guard).get(logic.key_of(new))
    if now is not None and now.get('sha256') != entry.get('sha256'):        # changed in that very moment: not the app's work any more
        guard.record(new, source=entry.get('source'), kind=CHANGED)
    return new
