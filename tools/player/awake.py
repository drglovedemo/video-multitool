"""Keeps the screen on while a video plays: nobody touches the mouse during a film."""
from __future__ import annotations

import os
import sys

from PySide6.QtGui import QGuiApplication

from core import hidden

_CONTINUOUS, _SYSTEM, _DISPLAY = 0x80000000, 0x1, 0x2          # SetThreadExecutionState


class Awake:
    """``keep(True)`` and ``keep(False)``, from the window's thread. Ends with the app by itself."""

    def __init__(self):
        self.on = False
        self._program = None

    def keep(self, on: bool):
        if on == self.on:
            return
        self.on = on
        if QGuiApplication.platformName() == 'offscreen':       # tests and hidden runs change nothing on this computer
            return
        if sys.platform == 'win32':
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(_CONTINUOUS | (_SYSTEM | _DISPLAY if on else 0))
        elif sys.platform == 'darwin':
            if self._program is not None:
                self._program.terminate()
                self._program.wait(2)
                self._program = None
            if on:
                try:                                            # "-w": it ends with this app, however that ends
                    self._program = hidden.popen(['caffeinate', '-d', '-i', '-w', str(os.getpid())])
                except OSError:
                    pass
