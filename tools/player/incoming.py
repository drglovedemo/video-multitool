"""What files that arrive are: videos and sound to play, subtitles for a video, a playlist that names files, or nothing for the Player.
Reads the disk: for the background. No Qt."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from core import media
from core.errors import MultitoolError
from core.subtitles import files as subtitle_files

KINDS = ('video', 'audio')
PLAYLISTS = ('.m3u', '.m3u8')
BIGGEST_LIST = 5_000_000            # bytes


@dataclass
class Incoming:
    files: list[Path] = field(default_factory=list)
    words: list[Path] = field(default_factory=list)         # subtitle files
    photos: int = 0
    skipped: int = 0                # not there, or neither video nor sound
    elsewhere: int = 0              # lines of a playlist that name nothing this computer has


def sort_out(paths, cancel=None) -> Incoming:
    found, plain = Incoming(), []
    for path in map(Path, paths):
        suffix = path.suffix.lower()
        if path.is_dir() or media.kind_of(path) in KINDS:
            plain.append(path)
        elif media.kind_of(path) == 'image':
            found.photos += 1
        elif not path.is_file():
            found.skipped += 1
        elif subtitle_files.is_one(path):
            found.words.append(path)
        elif suffix in PLAYLISTS:
            named, lost = playlist(path)
            plain += named
            found.elsewhere += lost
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


def playlist(path: Path) -> tuple[list[Path], int]:
    """(the videos and sounds a playlist names that are on this computer, how many of its lines were left out). Addresses are never opened, nor
    are other computers the list names: only its own may be one."""
    try:
        data = path.read_bytes()[:BIGGEST_LIST]
    except OSError:
        return [], 1
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = data.decode('cp1252', 'replace')
    if '#EXT-X-' in text:                           # a film cut into pieces for the web, not a list of files
        return [], 1
    found, lost = [], 0
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '\0' in line:
            continue
        if '://' in line or _on_another_computer(line, path):
            lost += 1
            continue
        named = path.parent / (line if os.name == 'nt' else line.replace('\\', '/'))
        try:
            there = media.kind_of(named) in KINDS and named.is_file()
        except (OSError, ValueError):
            there = False
        if there:
            found.append(named)
        else:
            lost += 1
    return found, lost


def _on_another_computer(line: str, path: Path) -> bool:
    start = line.replace('\\', '/')
    own = str(path.parent.anchor).replace('\\', '/').casefold()
    return start.startswith('//') and not (own.startswith('//') and start.casefold().startswith(own))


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
