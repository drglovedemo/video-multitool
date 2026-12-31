"""The copy of the app that is open and has not answered yet. No Qt, and loaded only once an answer is late.

``Silent`` keeps the message on its way: when the copy was only busy it still takes it, once, and answers. So nothing is sent twice, and nothing is lost.

**When is it more than busy?** Work goes on beside the window, so a healthy copy answers within milliseconds, also while it makes a video. Only something that
holds up the window itself delays it. Windows: it must have been silent for ``LATE_S``, and then its window must not take an empty message for another
``REACTS_S``; where it has no window to ask, ``VERY_LATE_S``. A Mac: ``VERY_LATE_S``. (``IsHungAppWindow`` was tried: it says no for ever on any other
desktop than the one that is seen.)"""
from __future__ import annotations

import os
import sys
import time

from core import system

LATE_S, VERY_LATE_S = 8.0, 20.0
REACTS_S, AGAIN_S = 4.0, 2.0            # how long its window may take, and how long after one that reacted it is asked again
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
        self._reacted = float('-inf')               # when its window was last seen to react
        if system.IS_WINDOWS and pid:
            import _winapi
            try:            # held from now on: its number cannot become another program's
                self._handle = _winapi.OpenProcess(0x00100000 | 0x1000 | 0x0001, False, pid)       # SYNCHRONIZE, QUERY_LIMITED_INFORMATION, TERMINATE
            except OSError:
                try:
                    self._handle = _winapi.OpenProcess(0x00100000 | 0x1000, False, pid)            # it may not be ended by this account
                except OSError:
                    pass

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
        if not system.IS_WINDOWS:
            return waited >= VERY_LATE_S
        if time.monotonic() - self._reacted < AGAIN_S:
            return False
        said = self._reacts()
        if said:
            self._reacted = time.monotonic()
        return waited >= VERY_LATE_S if said is None else not said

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

    # ----- does its window react? -----
    def _window(self) -> int:
        """A window of the thread that all the app's own windows belong to, also one in the tray (it is there, only hidden); 0: it has none."""
        import ctypes
        from ctypes import wintypes
        user, found = ctypes.WinDLL('user32'), []
        kind = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user.EnumWindows.argtypes = [kind, wintypes.LPARAM]

        def each(window, _):
            owner, name = wintypes.DWORD(), ctypes.create_unicode_buffer(32)
            user.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(owner))
            if owner.value == self.pid:
                user.GetClassNameW(wintypes.HWND(window), name, 32)
                found.append((not name.value.startswith('Qt'), window))         # (a graphics driver may have windows of its own, on other threads)
            return True
        user.EnumWindows(kind(each), 0)
        own = [window for foreign, window in found if not foreign]
        return own[0] if own else 0

    def _reacts(self) -> bool | None:
        """None: there is no window to ask."""
        import ctypes
        from ctypes import wintypes
        window = self._window()
        if not window:
            return None
        answer = ctypes.c_size_t()
        ask = ctypes.WinDLL('user32').SendMessageTimeoutW
        ask.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t, wintypes.UINT, wintypes.UINT, ctypes.c_void_p]
        return bool(ask(window, 0, 0, 0, 0, round(REACTS_S * 1000), ctypes.byref(answer)))              # WM_NULL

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
