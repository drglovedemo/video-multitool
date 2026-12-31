"""Another copy of the app is running, from another folder. A start without files normally only brings that one forward; when it is older than this one,
the person is asked whether it may close. Windows and Mac. Asked before Qt is loaded, so nothing slow is imported at the top."""
from __future__ import annotations

import os
import sys
import time

from core import system

CLOSES_S = 60                           # the other one may ask about its work first
QUIET_S = 6                             # ... or only go to the tray: then it says nothing and stays
SAYS_LEAVE = (0, 14, 0)                 # from this version on a running copy understands "leave"


def _numbers(version: str | None):
    parts = (version or '').split('.')
    return tuple(map(int, parts)) if len(parts) == 3 and all(part.isdigit() for part in parts) else None


def version_of(program) -> str | None:
    """Windows: the version in a program's Properties."""
    import ctypes
    from ctypes import wintypes
    api = ctypes.WinDLL('version')
    size = api.GetFileVersionInfoSizeW(str(program), None)
    if not size:
        return None
    data, found, length = ctypes.create_string_buffer(size), ctypes.c_void_p(), wintypes.UINT()
    if not api.GetFileVersionInfoW(str(program), 0, size, data) or not api.VerQueryValueW(data, '\\', ctypes.byref(found), ctypes.byref(length)):
        return None
    numbers = ctypes.cast(found, ctypes.POINTER(wintypes.DWORD))        # VS_FIXEDFILEINFO: the file's version is its third and fourth number
    return f'{numbers[2] >> 16}.{numbers[2] & 0xFFFF}.{numbers[3] >> 16}'


class Other:
    """The running copy: ``pid``, ``program`` and its ``version``."""

    def __init__(self, pid: int, program: str, version: str):
        self.pid, self.program, self.version = pid, program, version


def _program_of(pid: int) -> str:
    import ctypes
    if system.IS_WINDOWS:
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32')
        kernel.OpenProcess.restype = wintypes.HANDLE
        handle = kernel.OpenProcess(0x1000, False, pid)                  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ''
        try:
            name, length = ctypes.create_unicode_buffer(32768), wintypes.DWORD(32768)
            return name.value if kernel.QueryFullProcessImageNameW(wintypes.HANDLE(handle), 0, name, ctypes.byref(length)) else ''
        finally:
            kernel.CloseHandle(wintypes.HANDLE(handle))
    name = ctypes.create_string_buffer(4096)
    length = ctypes.CDLL('/usr/lib/libproc.dylib').proc_pidpath(pid, name, 4096)
    return os.fsdecode(name.value) if length > 0 else ''


def _listener() -> int:
    """The number of the program that takes the files of other starts; 0: none."""
    from app import handover
    name = handover.server_name()
    if system.IS_WINDOWS:
        import _winapi
        import ctypes
        from ctypes import wintypes
        handle = handover._open_pipe(rf'\\.\pipe\{name}')
        if handle is None or handle is handover.BUSY:
            return 0
        try:
            pid = wintypes.ULONG()
            kernel = ctypes.WinDLL('kernel32')
            return pid.value if kernel.GetNamedPipeServerProcessId(wintypes.HANDLE(handle), ctypes.byref(pid)) else 0
        finally:
            _winapi.CloseHandle(handle)
    import socket
    path = handover.socket_path(name)
    if path is None:
        return 0
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(handover.CONNECT_S)
        try:
            connection.connect(path)
            return peer(connection)
        except OSError:
            return 0


def peer(connection) -> int:
    """A Mac: the number of the program at the other end of a local socket; 0: not known."""
    try:
        return int.from_bytes(connection.getsockopt(0, 2, 4), sys.byteorder)            # SOL_LOCAL, LOCAL_PEERPID
    except OSError:
        return 0


def older_one(version: str) -> Other | None:
    """The running copy, when it is another one than this and older."""
    pid = _listener()
    program = _program_of(pid) if pid and pid != os.getpid() else ''
    if not program or os.path.basename(program) != os.path.basename(sys.executable) or _same(program, sys.executable):
        return None
    if system.IS_WINDOWS:
        found = version_of(program)
    else:
        import plistlib
        try:
            with open(os.path.join(os.path.dirname(os.path.dirname(program)), 'Info.plist'), 'rb') as file:
                found = plistlib.load(file).get('CFBundleShortVersionString')
        except (OSError, ValueError, plistlib.InvalidFileException):
            found = None
    theirs, ours = _numbers(found), _numbers(version)
    return Other(pid, program, found) if theirs and ours and theirs < ours else None


def _same(one: str, other: str) -> bool:
    try:
        return os.path.samefile(one, other)
    except OSError:
        return os.path.normcase(one) == os.path.normcase(other)


# ----- closing it, the way the person would -----

def ask_to_leave(other: Other) -> str:
    """The other copy closes as Quit does, with its own questions about work that is not saved. 'ok', 'busy' (it makes a video), '' (no answer)."""
    from app import handover
    if _numbers(other.version) >= SAYS_LEAVE:
        return handover.ask_to_leave()
    if system.IS_WINDOWS:
        _close_windows(other.pid)
        return 'ok'
    from core import objc
    with objc.pool():
        objc.framework('AppKit')
        objc.send(objc.send(objc.cls('NSRunningApplication'), 'runningApplicationWithProcessIdentifier:', other.pid), 'terminate')
    return 'ok'


def _windows_of(pid: int) -> list[int]:
    """Its windows that can be seen and belong to no other window."""
    import ctypes
    from ctypes import wintypes
    user, found = ctypes.WinDLL('user32'), []
    kind = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = [kind, wintypes.LPARAM]
    user.GetWindow.restype = wintypes.HWND

    def each(window, _):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(wintypes.HWND(window)) and not user.GetWindow(wintypes.HWND(window), 4):      # GW_OWNER
            found.append(window)
        return True
    user.EnumWindows(kind(each), 0)
    return found


def _close_windows(pid: int) -> None:
    import ctypes
    from ctypes import wintypes
    for window in _windows_of(pid):
        ctypes.WinDLL('user32').PostMessageW(wintypes.HWND(window), 0x0010, 0, 0)            # WM_CLOSE: its X


def wait_until_gone(other: Other, between, seconds: float = CLOSES_S) -> bool:
    """``between()`` is called all the time, so that this copy's own window lives; it says False when the person has had enough."""
    from . import note
    begun = time.monotonic()
    while note.alive(other.pid):
        waited = time.monotonic() - begun
        silent = system.IS_WINDOWS and waited > QUIET_S and not _windows_of(other.pid) and _numbers(other.version) < SAYS_LEAVE     # in the tray
        if waited > seconds or silent or not between():
            return False
        time.sleep(0.03)
    return True
