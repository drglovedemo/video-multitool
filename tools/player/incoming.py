"""What files that arrive are: videos and sound to play, subtitles for a video, a playlist that names files, or nothing for the Player.
Reads the disk: for the background. No Qt."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from core import media
from core import playlist as playlists
from core.errors import MultitoolError
from core.subtitles import files as subtitle_files

KINDS = ('video', 'audio')


@dataclass
class Incoming:
    files: list[Path] = field(default_factory=list)
    words: list[Path] = field(default_factory=list)         # subtitle files
    photos: int = 0
    skipped: int = 0                # not there, or neither video nor sound
    elsewhere: int = 0              # lines of a playlist that name something on another computer or in the web
    missing: int = 0                # ... or a file that is not there
    folders: list[Path] = field(default_factory=list)       # those that were handed over
    lost: list[Path] = field(default_factory=list)          # what is not there at all


def sort_out(paths, cancel=None, own=lambda _path: False) -> Incoming:
    """``own``: whether a playlist is one the app saved itself, as it was then."""
    found, plain = Incoming(), []
    for path in map(Path, paths):
        folder = path.is_dir()
        if folder or media.kind_of(path) in KINDS:
            plain.append(path)
            found.folders += [path] * folder
        elif media.kind_of(path) == 'image':
            found.photos += 1
        elif not path.is_file():
            found.skipped += 1
            found.lost.append(path)
        elif subtitle_files.is_one(path):
            found.words.append(path)
        elif path.suffix.lower() in playlists.SUFFIXES:
            listed = playlist(path, trusted=own(path))
            plain += listed.files
            found.elsewhere += listed.elsewhere
            found.missing += listed.missing
            found.skipped += listed.skipped
        elif _plays(path, cancel):
            plain.append(path)
        else:
            found.skipped += 1
    found.files, lost = media.collect(plain, KINDS)
    found.skipped += len(lost)
    return found


def _plays(path: Path, cancel) -> bool:
    """A file whose name says nothing: only what is in it counts."""
    try:
        clip = media.read(path, cancel=cancel)
    except (MultitoolError, OSError):
        return False
    return bool(clip.audio) or clip.video is not None and clip.container != 'tty'       # (ffmpeg shows plain text as a video)


def playlist(path: Path, *, trusted: bool = False) -> Incoming:
    """The videos and sounds a playlist names (``core.playlist``), and how many of its lines were left out."""
    try:
        listed = playlists.read(path, trusted=trusted)
    except OSError:
        return Incoming(skipped=1)
    files = [file for file in listed.files if media.kind_of(file) in KINDS]
    return Incoming(files, elsewhere=listed.elsewhere, missing=listed.missing, skipped=len(listed.files) - len(files))


def following(path: Path, most: int = 100) -> tuple[Path, ...]:
    """The files of the same kind that come after this one in its folder, as people number them."""
    from core.folders import natural_key
    from core.identity import HIDDEN_PREFIXES
    kind = media.kind_of(path)
    try:
        with os.scandir(path.parent) as entries:
            names = [entry.name for entry in entries
                     if media.kind_of(entry.name) == kind and not entry.name.startswith((*HIDDEN_PREFIXES, '._'))]
    except OSError:
        return ()
    here = natural_key(path)
    return tuple(sorted((other for name in names if natural_key(other := path.with_name(name)) > here), key=natural_key)[:most]) if kind else ()
