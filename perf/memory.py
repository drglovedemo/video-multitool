"""Memory and processor time of a running program, asked from outside (Windows), or of this one."""
from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes

if sys.platform == 'win32':
    _kernel, _psapi = ctypes.WinDLL('kernel32'), ctypes.WinDLL('psapi')
    _kernel.OpenProcess.restype = wintypes.HANDLE
    _kernel.GetCurrentProcess.restype = wintypes.HANDLE


class _Counters(ctypes.Structure):
    _fields_ = [('cb', wintypes.DWORD), ('faults', wintypes.DWORD)] + [(name, ctypes.c_size_t) for name in (
        'peak', 'now', 'a', 'b', 'c', 'd', 'pagefile', 'peak_pagefile', 'private')]


def megabytes(handle=None) -> tuple[float, float]:
    """(its own memory now, the most it ever had in use at once) in MB."""
    if sys.platform != 'win32':
        import resource
        most = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (2 ** 20 if sys.platform == 'darwin' else 2 ** 10)
        return round(most, 1), round(most, 1)
    found = _Counters(cb=ctypes.sizeof(_Counters))
    handle = wintypes.HANDLE(handle if handle is not None else _kernel.GetCurrentProcess())
    if not _psapi.GetProcessMemoryInfo(handle, ctypes.byref(found), found.cb):
        raise ctypes.WinError()
    return round(found.private / 2 ** 20, 1), round(found.peak / 2 ** 20, 1)


def cpu_seconds():
    """A function: processor time of this program so far, all its threads. Windows' own figure moves in steps of 15.6 ms, too coarse for an app that
    does next to nothing; it counts cycles exactly, so those are used, and how many make a second is found out first."""
    if sys.platform != 'win32':
        return time.process_time
    cycles = ctypes.c_ulonglong()

    def count() -> int:
        _kernel.QueryProcessCycleTime(wintypes.HANDLE(_kernel.GetCurrentProcess()), ctypes.byref(cycles))
        return cycles.value
    rates = []
    for _ in range(12):
        start, began = count(), time.perf_counter()
        while time.perf_counter() - began < 0.01:
            pass
        rates.append((count() - start) / (time.perf_counter() - began))
    rate = sorted(rates)[len(rates) // 2]
    return lambda: count() / rate
