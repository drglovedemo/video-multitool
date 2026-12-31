"""The app in the Start menu, and with it in Windows search: one shortcut in the user's own programs folder (no admin rights), the
same ``.lnk`` ``app.shortcut`` makes. Only a shortcut that this app made is read as one, replaced or taken away: it carries the app's
own description. Windows only. Tests put a temporary folder in the place of ``folder`` (conftest.py)."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QFileInfo, QStandardPaths

from core.identity import APP_NAME

from . import launch, shortcut, trial

NAME = f'{APP_NAME}.lnk'


class OtherShortcut(OSError):
    """There is a shortcut of that name that somebody else made; it is left as it is."""


def folder() -> Path:
    """This user's own programs in the Start menu."""
    return trial.folder('Start menu') or Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.ApplicationsLocation))


def _words(text: str) -> bytes:
    return text.encode('utf-16-le')             # how a .lnk keeps its strings


def ours(link: Path) -> bytes | None:
    """The shortcut's contents, or None when there is none or this app did not make it."""
    try:
        data = link.read_bytes()
    except FileNotFoundError:
        return None
    return data if _words(shortcut.DESCRIPTION) in data else None


def foreign() -> bool:
    """A shortcut of this name is there that this app did not make."""
    link = folder() / NAME
    try:
        return os.path.lexists(link) and ours(link) is None
    except OSError:                             # it cannot even be read: left as it is
        return True


def state() -> str:
    """'off', 'on', or 'moved' (it starts the app where it was before: switching it on again puts that right)."""
    link = folder() / NAME
    data = ours(link)
    if data is None:
        return 'off'
    program, script = launch.program()

    def same(path) -> str:
        return os.path.normcase(os.path.normpath(path))
    if same(QFileInfo(str(link)).symLinkTarget()) != same(program):
        return 'moved'
    return 'on' if script is None or _words(f'"{script}"') in data else 'moved'


def turn_on() -> None:
    """Make it, or make it again. Takes a moment (Windows writes it): not for the window's thread."""
    place = folder()
    if foreign():
        raise OtherShortcut(place / NAME)
    place.mkdir(parents=True, exist_ok=True)
    shortcut.create(place)


def turn_off() -> None:
    link = folder() / NAME
    if ours(link) is not None:
        link.unlink(missing_ok=True)
