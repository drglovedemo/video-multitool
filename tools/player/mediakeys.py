"""The keyboard's media keys (Play/Pause, Next, Previous) work the Player while another program is in front. Windows only: a Mac has no way
to do this without a permission question.

Windows gives a key to one program at a time. So the Player holds them only while it plays, or is paused and in sight, and gives them
back when it is left, when the switch is turned off and when the app closes. A key another program holds is left to it."""
from __future__ import annotations

import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QObject, QTimer
from PySide6.QtGui import QGuiApplication

PLAY, NEXT, PREVIOUS = 0x0A01, 0x0A02, 0x0A03           # our numbers for them
KEYS = {PLAY: ('Play/Pause', 0xB3), NEXT: ('Next', 0xB0), PREVIOUS: ('Previous', 0xB1)}      # -> its name in the log, Windows' code
_ONCE = 0x4000                  # MOD_NOREPEAT: holding the key down counts once
_PRESSED = 0x0312               # WM_HOTKEY


class WindowsKeys:
    """Windows' two calls. Tests use a stand-in: these would take the keys of whoever sits at the computer."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self._ctypes, self._user = ctypes, ctypes.WinDLL('user32', use_last_error=True)
        self._user.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        self._user.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]

    def take(self, number: int, key: int) -> int:
        """0 when it is ours now, else Windows' error number (1409: another program has it)."""
        return 0 if self._user.RegisterHotKey(None, number, _ONCE, key) else self._ctypes.get_last_error() or -1

    def give_back(self, number: int):
        self._user.UnregisterHotKey(None, number)


def available() -> bool:
    """On Windows, in a real window: never in hidden ones (tests, pictures)."""
    return sys.platform == 'win32' and QGuiApplication.platformName() == 'windows'


class _Listener(QAbstractNativeEventFilter):
    def __init__(self, pressed):
        super().__init__()
        self._pressed = pressed

    def nativeEventFilter(self, kind, message):     # noqa: N802 (Qt's name)
        if kind == b'windows_generic_MSG':
            from ctypes import wintypes
            told = wintypes.MSG.from_address(int(message))
            if told.message == _PRESSED and told.wParam in KEYS:
                self._pressed(told.wParam)
                return True, 0
        return False, 0


class MediaKeys(QObject):
    """``actions``: what each number does. ``log``: takes a sentence."""

    def __init__(self, actions: dict, log, parent=None, keys=None):
        super().__init__(parent)
        self._actions, self._log = actions, log
        self.keys = keys if keys is not None else WindowsKeys() if available() else None
        self.taken: set[int] = set()
        self._asked = False
        self._listener = _Listener(self.pressed)

    def hold(self, wanted: bool):
        if self.keys is None or wanted is self._asked:
            return
        self._asked = wanted
        if not wanted:
            QCoreApplication.instance().removeNativeEventFilter(self._listener)
            while self.taken:
                self.keys.give_back(self.taken.pop())
            return
        for number, (name, key) in KEYS.items():
            if error := self.keys.take(number, key):
                self._log(f'Player: the media key {name} is not free (Windows error {error}); another program may have it.')
            else:
                self.taken.add(number)
        if self.taken:                              # it sees every message to the app: only while it is needed
            QCoreApplication.instance().installNativeEventFilter(self._listener)

    def pressed(self, number: int):
        """Windows says so. The Player acts a moment later, not inside Windows' call."""
        if number in self.taken:
            QTimer.singleShot(0, self, self._actions[number])
