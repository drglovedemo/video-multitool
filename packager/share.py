"""At most half of this Windows computer for the tests and the build, so that it can be used meanwhile. Not part of the app."""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes


def half() -> int:
    """How many processors that is."""
    return max(1, (os.cpu_count() or 2) // 2)


def take_half() -> int:
    """This program and everything it starts from now on runs on the upper half of the processors only, also ffmpeg, which takes every one
    it is given. Returns how many those are. The upper half, because processors with fast and slow cores count the slow ones last: most of the
    fast ones stay free for whoever uses the computer. (A rented Mac is there for nothing else: all of it.)"""
    count = os.cpu_count() or 1
    if os.name != 'nt' or count < 2 or count > 64:
        return count
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    if not kernel.SetProcessAffinityMask(ctypes.c_void_p(-1), sum(1 << number for number in range(count - half(), count))):
        raise ctypes.WinError(ctypes.get_last_error())
    return half()


class _Throttling(ctypes.Structure):
    _fields_ = [('version', wintypes.ULONG), ('control', wintypes.ULONG), ('state', wintypes.ULONG)]


def as_in_front(handle: int = -1) -> None:
    """Windows gives a program whose windows nobody sees only the slow cores of such a processor, and a coarse timer: everything takes one
    and a half to three times as long. An app that is used has the fast ones too, so this asks for the same, for a program (its handle)
    or for this one. What it starts is not included."""
    if os.name != 'nt':
        return
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    wish = _Throttling(1, 1 | 4, 0)         # neither slowed down nor with a coarse timer
    if not kernel.SetProcessInformation(wintypes.HANDLE(handle), 4, ctypes.byref(wish), ctypes.sizeof(wish)):
        raise ctypes.WinError(ctypes.get_last_error())
