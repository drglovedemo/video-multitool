"""Start a program on an invisible Windows desktop: the real Windows drawing, and nothing on the screen (Windows only).

A desktop made with CreateDesktop is a separate surface nobody sees; windows opened there cannot take the focus.
``run`` returns a ``Program`` with poll/wait/terminate like subprocess. ``windows_of`` looks at what it has opened there."""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from packager import share  # noqa: E402

NAME = f'multitool-perf-{os.getpid()}'      # one for each run: a copy that another run left behind would be taken for this one's
UNICODE_ENVIRONMENT, NO_WINDOW = 0x400, 0x08000000
_kernel = ctypes.WinDLL('kernel32', use_last_error=True)
_user = ctypes.WinDLL('user32', use_last_error=True)
_user.CreateDesktopW.restype = wintypes.HANDLE
_user.CreateDesktopW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                                 ctypes.c_void_p]
_user.SetThreadDesktop.argtypes = [wintypes.HANDLE]
_user.SendMessageTimeoutW.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT, wintypes.UINT, ctypes.c_void_p]
_EACH = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)
_user.EnumDesktopWindows.argtypes = [wintypes.HANDLE, _EACH, ctypes.c_void_p]
_desktop = None


class STARTUPINFO(ctypes.Structure):
    _fields_ = [('cb', wintypes.DWORD), ('r', wintypes.LPWSTR), ('desktop', wintypes.LPWSTR), ('title', wintypes.LPWSTR),
                *[(n, wintypes.DWORD) for n in ('x', 'y', 'w', 'h', 'cx', 'cy', 'fill', 'flags')],
                ('show', wintypes.WORD), ('cb2', wintypes.WORD), ('r2', ctypes.c_void_p),
                ('stdin', wintypes.HANDLE), ('stdout', wintypes.HANDLE), ('stderr', wintypes.HANDLE)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [('process', wintypes.HANDLE), ('thread', wintypes.HANDLE), ('pid', wintypes.DWORD),
                ('tid', wintypes.DWORD)]


class Program:
    def __init__(self, info):
        self.handle, self.pid = info.process, info.pid
        _kernel.CloseHandle(wintypes.HANDLE(info.thread))

    def poll(self):
        code = wintypes.DWORD()
        _kernel.GetExitCodeProcess(wintypes.HANDLE(self.handle), ctypes.byref(code))
        return None if code.value == 259 else code.value

    def wait(self, timeout=60):
        end = time.time() + timeout
        while self.poll() is None:
            if time.time() > end:
                raise TimeoutError(self.pid)
            time.sleep(0.005)
        _kernel.WaitForSingleObject(wintypes.HANDLE(self.handle), 5000)     # its exit code comes a moment before the time it ended
        return self.poll()

    def terminate(self):
        """Also one that has an exit code already: a graphics driver can keep a program from ending, and its window would stay."""
        _kernel.TerminateProcess(wintypes.HANDLE(self.handle), 1)

    def times(self) -> tuple[float, float, float]:
        """(when it was created, when it ended, processor time) in seconds, by Windows' own clock."""
        created, ended, a, b = (wintypes.FILETIME() for _ in range(4))
        _kernel.GetProcessTimes(wintypes.HANDLE(self.handle), *map(ctypes.byref, (created, ended, a, b)))
        created, ended, a, b = (((t.dwHighDateTime << 32) | t.dwLowDateTime) / 1e7 for t in (created, ended, a, b))
        return created - 11644473600.0, ended - 11644473600.0, a + b


def take_turn():
    """Wait until no other timing run is busy; the turn ends with this process. Two at once would slow each other. (The sister app's
    tools wait for the same turn.)"""
    _kernel.CreateMutexW.restype = wintypes.HANDLE
    mutex = _kernel.CreateMutexW(None, False, 'multitool-perf-turn')
    _kernel.WaitForSingleObject(wintypes.HANDLE(mutex), 0xFFFFFFFF)


def desktop():
    global _desktop
    if _desktop is None:
        _desktop = _user.CreateDesktopW(NAME, None, None, 0, 0x10000000, None)
        if not _desktop:
            raise ctypes.WinError(ctypes.get_last_error())
    return _desktop


def run(args, env: dict, cwd=None) -> Program:
    desktop()
    env = {k: v for k, v in env.items() if k != 'PYTHONDONTWRITEBYTECODE'}      # a real start has its code compiled
    info = STARTUPINFO(cb=ctypes.sizeof(STARTUPINFO), desktop=NAME)
    made = PROCESS_INFORMATION()
    block = ctypes.create_unicode_buffer('\0'.join(f'{k}={v}' for k, v in sorted(env.items())) + '\0\0')
    line = ctypes.create_unicode_buffer(subprocess.list2cmdline([str(a) for a in args]))
    if not _kernel.CreateProcessW(None, line, None, None, False, UNICODE_ENVIRONMENT | NO_WINDOW, block,
                                  str(cwd) if cwd else None, ctypes.byref(info), ctypes.byref(made)):
        raise ctypes.WinError(ctypes.get_last_error())
    share.as_in_front(made.process)     # else Windows gives it the slow cores only, because nobody sees its window
    return Program(made)


def _title(window) -> str:
    text = ctypes.create_unicode_buffer(200)
    _user.InternalGetWindowText(wintypes.HWND(window), text, 200)
    return text.value


def first_window(title: str, program: Program, timeout: float = 60) -> tuple[float, float]:
    """(when a window of this program whose title begins so was shown, when it first answered), in seconds since 1970. It answers once the
    app has done what it does at its start and listens to the mouse."""
    found, place = [], desktop()

    def look():
        _user.SetThreadDesktop(wintypes.HANDLE(place))          # only from there can a window be asked something
        end, there = time.time() + timeout, []

        @_EACH
        def each(window, _):
            owner = wintypes.DWORD()
            _user.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(owner))
            if owner.value == program.pid and _user.IsWindowVisible(window) and _title(window).startswith(title):
                there.append(window)
            return True
        while time.time() < end and not there:
            _user.EnumDesktopWindows(place, each, None)
            time.sleep(0.001)
        if there:
            found.append(time.time())
            answer = ctypes.c_size_t()
            if _user.SendMessageTimeoutW(there[0], 0, None, None, 0, int(1000 * timeout), ctypes.byref(answer)):
                found.append(time.time())
    thread = threading.Thread(target=look)
    thread.start()
    thread.join()
    if len(found) < 2:
        raise TimeoutError(f'no window "{title}"')
    return found[0], found[1]
