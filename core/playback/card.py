"""Keeps Windows' graphics driver loaded while the app plays videos.

Qt opens the graphics card anew for each file it plays. When nothing else in the app uses the card, Windows loads the whole
driver each time and drops it again, and until that is done no thread can start: the window stood still for 0.3 to 2 seconds
with every file opened, and in 4K for up to 14 seconds after a jump. One device that stays open, and is never used, keeps the
driver there. The Mac does not need it.
"""
from __future__ import annotations

import ctypes
import os
import threading

_HARDWARE, _SDK_VERSION = 1, 7      # d3d11.h
_kept: list[ctypes.c_void_p] = []   # the device; Windows takes it back when the app ends
_asked = False


def keep_ready():
    """From the window's thread, some time before the first video is opened: whatever plays then waits for the driver (0.15 s). Does not
    wait itself, and does it once."""
    global _asked
    if _asked or os.name != 'nt' or os.environ.get('QT_FFMPEG_DECODING_HW_DEVICE_TYPES') == ',':    # ",": never the card
        return
    _asked = True
    threading.Thread(target=_open, name='graphics-driver', daemon=True).start()


def _open():
    device = ctypes.c_void_p()
    try:
        failed = ctypes.WinDLL('d3d11').D3D11CreateDevice(None, _HARDWARE, None, 0, None, 0, _SDK_VERSION, ctypes.byref(device),
                                                          None, None)
    except (OSError, AttributeError):
        return                      # no such card: then Qt does not use one either
    if failed >= 0 and device:
        _kept.append(device)
