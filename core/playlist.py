"""Playlist files (.m3u, .m3u8): what they name, and saving a list as one. No Qt; reads the disk: for the background.

One file per line, whole or from the playlist's own folder; lines that begin with ``#`` are notes. A playlist can come from anywhere, so
addresses are never opened, nor are other computers it names: Windows would send them the sign-in name. Only its own computer may be one, and
those in a playlist the app saved itself and nobody changed since (``trusted``).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote_to_bytes

SUFFIXES = ('.m3u', '.m3u8')
BIGGEST = 20_000_000                # bytes; more is no playlist
KIND = 'playlist'                   # in the output folder's list of files the app made
_FILE = 'file:///'


@dataclass
class Found:
    files: list[Path] = field(default_factory=list)         # those that are there, in the playlist's order
    elsewhere: int = 0              # lines that name something on another computer or in the web
    missing: int = 0                # ... or a file that is not there


def read(path, *, trusted: bool = False) -> Found:
    """Raises OSError when the playlist cannot be read."""
    path = Path(path)
    with open(path, 'rb') as file:
        text = _decoded(file.read(BIGGEST))
    if '#EXT-X-' in text:                           # a film cut into pieces for the web, not a list of files
        return Found(elsewhere=1)
    found = Found()
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '\0' in line:
            continue
        if trusted and line.startswith(_FILE):
            line = os.fsdecode(unquote_to_bytes(line[len(_FILE) - (os.name != 'nt'):]))
        elif '://' in line or not trusted and _on_another_computer(line, path):
            found.elsewhere += 1
            continue
        named = path.parent / (line if os.name == 'nt' else line.replace('\\', '/') if not trusted else line)
        try:
            there = named.is_file()
        except (OSError, ValueError):
            there = False
        if there:
            found.files.append(named)
        else:
            found.missing += 1
    return found


def _decoded(data: bytes) -> str:
    if data.startswith((b'\xff\xfe', b'\xfe\xff')):
        return data.decode('utf-16', 'replace')
    try:
        return data.decode('utf-8-sig')
    except UnicodeDecodeError:
        return data.decode('cp1252', 'replace')


def _on_another_computer(line: str, path: Path) -> bool:
    start = line.replace('\\', '/')
    own = str(path.parent.anchor).replace('\\', '/').casefold()
    return start.startswith('//') and not (own.startswith('//') and start.casefold().startswith(own))


def text_of(files) -> str:
    """``files``: (path, what it is called or '', seconds or None) each."""
    lines = ['#EXTM3U']
    for path, name, seconds in files:
        lines += [f'#EXTINF:{round(seconds) if seconds else -1},{" ".join(name.split())}', _written(Path(path))]
    return '\n'.join(lines) + '\n'


def _written(path: Path) -> str:
    """The whole path. One that would not come back from a line of text (a line break or half a letter in a name) as an address."""
    line = str(path)
    try:
        line.encode('utf-8')
    except UnicodeEncodeError:
        return path.as_uri()
    return line if line.splitlines() == [line.strip()] and '://' not in line else path.as_uri()


def save(guard, folder: str, name: str, files, cancel=None) -> Path:
    """Save as ``name``.m3u8 in this folder of the output folder, never over another file. In a job."""
    name = name.strip()
    if name.lower().endswith(SUFFIXES):
        name = name.rpartition('.')[0]
    target = guard.folder(folder)
    from .safety import safe_filename
    name = safe_filename(name, folder, guard.longest_name(target) - len('.m3u8'))
    with guard.workspace(folder) as temp:
        made = temp / 'list.m3u8'
        made.write_bytes(text_of(files).encode('utf-8', 'replace'))
        return guard.finalize(made, target, name + '.m3u8', kind=KIND, cancel=cancel)
