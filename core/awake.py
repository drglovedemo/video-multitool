"""Keeps the computer awake: its screen while a video plays (nobody touches the mouse during a film), the computer alone while a
long job runs (the screen may go dark). Closing a laptop's lid still puts it to sleep."""
from __future__ import annotations

import os
import sys

from PySide6.QtGui import QGuiApplication

from . import hidden

_CONTINUOUS, _SYSTEM, _DISPLAY = 0x80000000, 0x1, 0x2          # SetThreadExecutionState
_wanted: set[Awake] = set()     # who wants it right now: the system keeps only one answer for the whole app
_program = None                 # the Mac's caffeinate


class Awake:
    """``keep(True)`` and ``keep(False)``, from the window's thread. Several may ask at once: the computer stays awake until the
    last one lets go, and with the app everything ends by itself. ``screen=False``: the screen may go dark."""

    def __init__(self, screen: bool = True):
        self.screen = screen
        self.on = False

    def keep(self, on: bool):
        if on == self.on:
            return
        before = _needs()
        self.on = on
        (_wanted.add if on else _wanted.discard)(self)
        if _needs() != before:
            _tell(*_needs())


def _needs() -> tuple[bool, bool]:
    """(the computer, its screen) has to stay on."""
    return bool(_wanted), any(one.screen for one in _wanted)


def _tell(computer: bool, screen: bool):
    global _program
    if QGuiApplication.platformName() == 'offscreen':           # tests and hidden runs change nothing on this computer
        return
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(_CONTINUOUS | (_SYSTEM if computer else 0) | (_DISPLAY if screen else 0))
    elif sys.platform == 'darwin':
        if _program is not None:
            _program.terminate()
            _program.wait(2)
            _program = None
        if computer:
            try:                                                # "-w": it ends with this app, however that ends
                _program = hidden.popen(['caffeinate', *(['-d'] if screen else []), '-i', '-w', str(os.getpid())])
            except OSError:
                pass
