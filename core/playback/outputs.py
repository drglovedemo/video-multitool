"""Which sound output the player uses: the system's own, or one somebody chose by name.

The computer is asked in the background: a driver can take most of a second to answer. While the chosen output is not there, the system's own
is used; the choice stays, and is used again as soon as it is back.
"""
from __future__ import annotations

import ctypes
import os
import sys
from functools import cache
from pathlib import Path
from typing import NamedTuple

import shiboken6
from PySide6.QtCore import QObject, QTimer, Signal

from .errands import Errands

SETTLED = 200                   # ms: Bluetooth headphones that connect say it several times


class Output(NamedTuple):
    key: str                    # stays the same for one device
    name: str
    device: object = None       # QAudioDevice


class Outputs(QObject):
    """From the window's thread. ``read`` gives the outputs there are, as a list of ``Output`` (tests put their own in its place)."""
    listed = Signal()           # other outputs are there than before
    moved = Signal()            # another one is to be used now: ``used``

    def __init__(self, parent=None, read=None):
        super().__init__(parent)
        self.read = read or read_outputs
        self.there: list[Output] = []
        self.key, self.name = '', ''            # the choice; '': the system's own
        self._asked = False                     # an answer came
        self._used = ''
        self._errands = Errands()
        self._soon = QTimer(self, singleShot=True, interval=SETTLED, timeout=self.ask)

    @property
    def used(self) -> Output | None:
        """The chosen output, when it is there; None: the system's own."""
        if not self.key:
            return None
        alike = [output for output in self.there if output.name == self.name]
        return next((output for output in self.there if output.key == self.key), alike[0] if len(alike) == 1 else None)

    @property
    def missing(self) -> bool:
        """The chosen one is not connected."""
        return self._asked and bool(self.key) and self.used is None

    def choose(self, key: str, name: str = ''):
        self.key, self.name = key, name
        if self._asked:
            self._look()
        elif key:
            self.ask()

    def ask(self):
        self._errands.send('outputs', lambda _cancel: self.read(), self._answered)

    def changed(self, *_):
        """The system says that something was plugged in or taken out, or that it uses another one."""
        self._soon.start()

    def _answered(self, there):
        if there is None:
            return
        first, before = not self._asked, [output[:2] for output in self.there]
        self._asked, self.there = True, there
        self._look()
        if first or before != [output[:2] for output in there]:
            self.listed.emit()

    def _look(self):
        used = self.used.key if self.used is not None else ''
        if used != self._used:
            self._used = used
            self.moved.emit()


def read_outputs() -> list[Output]:
    """For the background. Asks each one only for its name: that is quick."""
    from PySide6.QtMultimedia import QMediaDevices
    return [Output(bytes(device.id()).hex(), device.description(), device) for device in QMediaDevices.audioOutputs() if not device.isNull()]


def get_ready(device):
    """Have Qt ask the driver what it can do, before somebody asks for that the usual way: with a slow driver the usual way holds all of Python,
    and with it the window, for as long as the answer takes. Qt keeps the answer."""
    ask = _question()
    if ask is not None:
        ask(shiboken6.getCppPointer(device)[0])


@cache
def _question():
    """``int QAudioDevice::minimumSampleRate() const``, called without Python's lock. None: not found, then the usual way has to do."""
    try:
        import PySide6
        folder = Path(PySide6.__file__).parent
        if os.name == 'nt':
            found = getattr(ctypes.CDLL(str(folder / 'Qt6Multimedia.dll')), '?minimumSampleRate@QAudioDevice@@QEBAHXZ')
        else:
            inside = 'Qt/lib/QtMultimedia.framework/**/QtMultimedia' if sys.platform == 'darwin' else 'Qt/lib/libQt6Multimedia.so.6'
            library = next((file for file in sorted(folder.glob(inside)) if file.is_file()), None)
            if library is None:
                return None
            found = getattr(ctypes.CDLL(str(library)), '_ZNK12QAudioDevice17minimumSampleRateEv')
        found.argtypes, found.restype = (ctypes.c_void_p,), ctypes.c_int
        return found
    except (OSError, AttributeError):
        return None
