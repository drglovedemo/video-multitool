"""The copy of the app that is open and has not answered yet. No Qt, and loaded only once an answer is late.

``Silent`` keeps the message on its way: when the copy was only busy it still takes it, once, and answers. So nothing is sent twice, and nothing is lost.

**When is it more than busy?** Work goes on beside the window, so a healthy copy answers within milliseconds, also while it makes a video. Only something that
holds up the window itself delays it. Windows: it must have been silent for ``LATE_S`` and Windows itself must say that its windows do not react
(``IsHungAppWindow``: for five seconds nothing was taken from their queue); where Windows cannot say that, ``VERY_LATE_S``. A Mac: ``VERY_LATE_S``."""
from __future__ import annotations

import os
import sys
import time

from core import system

LATE_S, VERY_LATE_S = 8.0, 20.0
ENDS_S = 10.0                           # until a program that was ended is gone
LOOK_S = 0.05


def find() -> int:
    """Windows: the open copy when it cannot be asked for its number, because all its lines are taken: by its window. 0: none."""
    import ctypes
    from ctypes import wintypes

    from core.identity import APP_NAME
    user, found = ctypes.WinDLL('user32'), []
    kind = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = [kind, wintypes.LPARAM]

    def each(window, _):
        title, owner = ctypes.create_unicode_buffer(64), wintypes.DWORD()
        user.InternalGetWindowText(wintypes.HWND(window), title, 64)             # (asks Windows, not the program)
        user.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(owner))
        if title.value.startswith(f'{APP_NAME} v') and owner.value != os.getpid():
            found.append(owner.value)
        return True
    user.EnumWindows(kind(each), 0)
    return found[0] if found else 0


class Silent:
    """``pid``: the copy. ``takes()``: has it answered by now? (None: it never got the message, as when it is only waited for.)"""

    def __init__(self, pid: int, takes=None, since: float | None = None):
        self.pid, self._takes, self._handle = pid, takes, None
        self.since = time.monotonic() if since is None else since
        if system.IS_WINDOWS and pid:
            import _winapi
            try:            # held from now on: its number cannot become another program's
                self._handle = _winapi.OpenProcess(0x00100000 | 0x1000 | 0x0001, False, pid)       # SYNCHRONIZE, QUERY_LIMITED_INFORMATION, TERMINATE
            except OSError:
                try:
                    self._handle = _winapi.OpenProcess(0x00100000 | 0x1000, False, pid)            # it may not be ended by this account
                except OSError:
                    pass
        if system.IS_WINDOWS and pid:
            self._poke()

    def answered(self) -> bool:
        return self._takes is not None and self._takes()

    def ended(self) -> bool:
        if system.IS_WINDOWS:
            import _winapi
            if self._handle is None:
                from ..moving.note import alive
                return not alive(self.pid)
            return _winapi.WaitForSingleObject(self._handle, 0) == 0
        from ..moving.note import alive
        return not alive(self.pid)

    def frozen(self) -> bool:
        """Late enough to ask the person. Never the last word: that is theirs."""
        if self._takes is None:                         # an update waited a whole minute for it already
            return True
        waited = time.monotonic() - self.since
        if waited < LATE_S:
            return False
        said = self._windows_do_not_react() if system.IS_WINDOWS else None
        return waited >= VERY_LATE_S if said is None else said

    def wait(self, enough=lambda: False) -> str:
        """'answered', 'ended', 'frozen' or, when ``enough()``, ''."""
        while not enough():
            if self.answered():
                return 'answered'
            if self.ended():
                return 'ended'
            if self.frozen():
                return 'frozen'
            time.sleep(LOOK_S)
        return ''

    # ----- Windows' own opinion -----
    def _windows(self) -> list[int]:
        """All its windows, those in the tray too (they are there, only hidden)."""
        import ctypes
        from ctypes import wintypes
        user, found = ctypes.WinDLL('user32'), []
        kind = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user.EnumWindows.argtypes = [kind, wintypes.LPARAM]

        def each(window, _):
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(owner))
            if owner.value == self.pid:
                found.append(window)
            return True
        user.EnumWindows(kind(each), 0)
        return found

    def _poke(self):
        """An empty message to each window: Windows calls one hung only when something waits for it."""
        import ctypes
        from ctypes import wintypes
        for window in self._windows():
            ctypes.WinDLL('user32').PostMessageW(wintypes.HWND(window), 0, 0, 0)            # WM_NULL

    def _windows_do_not_react(self) -> bool | None:
        """None: there is no window to go by."""
        import ctypes
        from ctypes import wintypes
        windows = self._windows()
        if not windows:
            return None
        hung = ctypes.WinDLL('user32').IsHungAppWindow
        return any(hung(wintypes.HWND(window)) for window in windows)

    # ----- after the person's yes -----
    def is_the_app(self) -> bool:
        """The program behind the number is this app, whatever sent it."""
        from ..moving.meet import _program_of
        program = os.path.basename(_program_of(self.pid)).casefold()
        own = os.path.basename(sys.executable).casefold()
        same = {own, own.replace('pythonw', 'python'), own.replace('python.exe', 'pythonw.exe')}       # (from source: with or without a console)
        return self.pid not in (0, os.getpid()) and program in same

    def end(self) -> bool:
        """As after a crash: at once, and what it started ends with it. False: it is still there."""
        if self.ended():
            return True
        if not self.is_the_app():
            return False
        if system.IS_WINDOWS:
            import _winapi
            try:
                _winapi.TerminateProcess(self._handle, 1)
            except (OSError, TypeError):
                return False
        else:
            import signal
            try:
                os.kill(self.pid, signal.SIGKILL)
            except ProcessLookupError:
                return True
            except OSError:
                return False
        until = time.monotonic() + ENDS_S
        while not self.ended():
            if time.monotonic() > until:
                return False
            time.sleep(LOOK_S)
        return True
