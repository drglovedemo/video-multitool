"""Which copy with saved details belongs to which video, and in which folder a new one goes. No Qt.

The list of created files (``core.safety``) says from which file each copy was made, so this is right after a restart too. A copy counts only
as long as its original is the file it was made from: an original that was changed since is a new start.
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from core.tags import save

from . import logic
from .logic import Video

OUTPUT = 'Library'
LONGEST_FOLDER = 200            # characters of a whole path on Windows, so that the file's name has room behind it


def made(guard) -> dict[str, list[tuple[Path, float]]]:
    """Every file with saved copies (its key) -> the copies with the moment each was saved, the newest first."""
    found: dict[str, list[tuple[Path, float]]] = {}
    for entry in guard.entries():
        source, path = entry.get('source'), entry.get('path')
        if entry.get('kind') != save.KIND or not isinstance(source, str) or not isinstance(path, str):
            continue
        copy = guard.root / path
        if logic.key_of(copy) == logic.key_of(source):
            continue                                    # (an original of the app's own that got its details itself)
        try:
            when = datetime.fromisoformat(str(entry.get('time'))).timestamp()
        except (ValueError, OSError, OverflowError):
            continue
        found.setdefault(logic.key_of(source), []).append((copy, when))
    return found


def link(videos, copies: dict[str, list[tuple[Path, float]]], known: dict[str, Video]):
    """Give each of these videos its newest copy that is there, or none. ``known``: what was read of the copies before (by their keys); one
    that is new or changed comes back with ``ready`` false and is still to be read. Asks the disk."""
    for video in videos:
        before, video.copy = video.copy, None
        if video.away or not (mine := copies.get(video.key)):
            continue
        same = [pair for pair in mine if before is not None and pair[0] == before.path and pair[1] == mine[0][1]]
        for path, when in same + mine:                  # (two saved in the same second: the one the list had)
            if max(video.changed, video.added) / 1e9 > when + 1:
                break                                   # the original is another one since then
            try:
                stat = os.stat(path)
            except OSError:
                continue                                # deleted, moved or renamed by somebody
            old = known.get(logic.key_of(path))
            if old is not None and old.ready and not old.old and (old.size, old.changed) == (stat.st_size, stat.st_mtime_ns):
                video.copy = old
            else:
                video.copy = Video(path, stat.st_size, stat.st_mtime_ns)
            break


def folders(video: Video, places, root: Path) -> tuple[str, ...]:
    """The folders for its copy inside the page's folder: those the video lies in, from the folder in the list on. One that lies in the page's
    folder already (a copy) stays in the same place there."""
    mine = Path(root) / OUTPUT
    folder = video.now.path.parent
    if folder.is_relative_to(mine):
        return folder.relative_to(mine).parts
    parts: tuple[str, ...] = ()
    for place in map(Path, places):
        if folder.is_relative_to(place):                # (not for a file that is in the list by itself)
            parts = folder.relative_to(place.parent).parts
            break
    while parts and os.name == 'nt' and len(str(mine.joinpath(*parts))) > LONGEST_FOLDER:
        parts = parts[1:]
    return parts
