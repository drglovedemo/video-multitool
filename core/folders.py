"""Sorting files the way people number them. No Qt."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path


def _counted(name: str) -> list:
    """A name in pieces, its numbers as numbers: "Clip 10" comes after "Clip 2"."""
    return [int(part) if part.isdecimal() else part for part in re.split(r'(\d+)', name.casefold())]


@lru_cache(maxsize=4096)            # the files of one folder ask for the same one
def _folder_key(folder: str) -> tuple:
    return tuple(tuple(_counted(part)) for part in Path(folder).parts)


def natural_key(path) -> tuple:
    """Sort key: folder, then file name, both with numbers compared as numbers ("2 clip" before "10 clip", "Season 2" before
    "Season 10"), case ignored; "holiday" before "holiday2", whatever their endings. A folder's own files stay together, before those of
    the folders inside it."""
    path = Path(path)
    return _folder_key(str(path.parent)), (_counted(path.stem), path.suffix.casefold())


def in_order(paths) -> list:
    """The paths in this order, as they are (a file that is there twice stays twice)."""
    return sorted(paths, key=natural_key)


def put_among(listed, group, late, path_of=lambda item: item) -> list:
    """A new list with ``late`` at their places among ``group``, items that arrived together and were sorted: Episode 2 that comes a
    moment after 1 and 10 goes between them. All others stay where they are. ``path_of(item)``: the file of an item."""
    result, together = list(listed), list(group)
    for item in sorted(late, key=lambda one: natural_key(path_of(one))):
        key = natural_key(path_of(item))
        places = [(number, natural_key(path_of(there))) for number, there in enumerate(result) if any(there is one for one in together)]
        after = [number for number, other in places if other > key]
        result.insert(after[0] if after else places[-1][0] + 1 if places else len(result), item)
        together.append(item)
    return result
