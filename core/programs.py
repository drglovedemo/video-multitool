"""The external programs the app needs, and the app's own programs folder.

Programs installed by Settings → Programs (or the setup window) live in a ``programs`` folder next to settings.json:
``%APPDATA%\\Video Multitool\\programs`` on Windows, ``~/Library/Application Support/Video Multitool/programs`` on a
Mac.
Nothing there needs admin rights. ``core.proc.exe`` looks for a program in this order: the path set in Settings, this
folder, then PATH. The tests point settings.json elsewhere (``VIDEO_MULTITOOL_CONFIG``), and this folder moves with it,
so they never see or change the real programs.

No Qt here, and nothing slow: this is used while the window starts.
"""
from __future__ import annotations

import os
from pathlib import Path

from . import settings, system

# Every program the app needs: ffmpeg makes the videos, ffprobe reads what is in them.
NEEDED = ('ffmpeg', 'ffprobe')
FOLDER_NAME = 'programs'
SEEN = 'program_versions'       # settings.json: the versions last seen (``note_version``)
OLD_PREFIX = '.setup-old-'      # beside the programs: copies set aside while their new ones move in (app/setup/install.py)


def folder() -> Path:
    """The app's own programs folder (it may not exist yet)."""
    return settings.config_path().parent / FOLDER_NAME


def file_name(name: str) -> str:
    """'ffmpeg' → 'ffmpeg.exe' on Windows, 'ffmpeg' on a Mac."""
    return f'{name}.exe' if system.IS_WINDOWS else name


def installed(name: str) -> Path | None:
    """The app's own copy of a program (``programs/ffmpeg.exe``), when there is one that may be started."""
    path = folder() / file_name(name)
    return path if path.is_file() and (system.IS_WINDOWS or os.access(path, os.X_OK)) else None


def find(name: str) -> str | None:
    """Where a program is found (Settings path, the programs folder, then PATH), or None. Fast: nothing is started."""
    from . import proc                  # proc uses this module, so it is imported here, not at the top
    from .errors import ToolMissing
    try:
        return proc.exe(name)
    except ToolMissing:
        return None


def missing(names=NEEDED) -> list[str]:
    """The needed programs that are not found anywhere, in the order of ``NEEDED``."""
    return [name for name in names if find(name) is None]


def put_back(aside: Path) -> list[str]:
    """Move the programs of one ``.setup-old-…`` folder back, except those whose new copy is in place already. Returns
    the names moved."""
    back = []
    for kept in sorted(aside.iterdir()):
        target = aside.parent / kept.name
        if not os.path.lexists(target):
            os.rename(kept, target)
            back.append(kept.name)
    if not any(aside.iterdir()):
        aside.rmdir()
    return back


def put_back_unfinished(log=lambda text: None) -> None:
    """At start-up: the app ended in the moment between "the old copy is set aside" and "the new one is in place", so the
    old copy goes back. Fast when there is nothing to do."""
    for aside in sorted(folder().glob(OLD_PREFIX + '*')):
        try:
            back = put_back(aside)
        except OSError as error:
            log(f'The old program in {aside} could not be put back: {error}')
            continue
        if back:
            log('An update was cut off; put the old copy back: ' + ', '.join(back))


# ---------- the version last seen, so an unchanged program is not started just to ask ----------

def _file_now(name: str) -> dict | None:
    """Which file a program is right now, to notice that another copy (or an update) took its place."""
    path = find(name)
    try:
        info = os.stat(path) if path else None
    except OSError:
        info = None
    return info and {'path': path, 'changed': info.st_mtime_ns, 'size': info.st_size}


def note_version(name: str, version: str) -> None:
    """Remember a version a program just gave (``core.proc.version``), for ``seen_version``. Written only when it
    changed. Call it on the window's thread, like every change of a setting."""
    now = _file_now(name)
    seen = settings.current().get(SEEN) or {}
    if now is not None and seen.get(name) != (entry := {**now, 'version': version}):
        settings.current().set(SEEN, {**seen, name: entry})


def seen_version(name: str) -> str | None:
    """The version noted for the copy in use, or None when none was noted since that file last changed. Fast: the
    program is not started, so a page may ask this on the window's thread."""
    seen = (settings.current().get(SEEN) or {}).get(name)
    now = _file_now(name)
    if not isinstance(seen, dict) or now is None or any(seen.get(key) != value for key, value in now.items()):
        return None
    return seen.get('version')
