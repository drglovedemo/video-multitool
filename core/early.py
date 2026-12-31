"""What a start can do beside loading Qt, each on a thread of its own (only ``app.main`` begins it). Nothing here is needed: whoever finds it
not done does it himself, and says what is wrong then.

- ``graphics``: Windows' first look at the graphics card.
- ``programs``: the opened file is read with ffprobe while the window is being built; the Player's reader takes the answer (``take``).
  ffmpeg is woken after it: the first start of a program waits for the disk and the virus scanner.

No Qt here."""
from __future__ import annotations

import os
import threading
import time

_WORTH = 30                     # s an answer counts: later the file is simply read again
_reading: _Reading | None = None


class _Reading:
    def __init__(self, path):
        self.path, self.clip, self.done, self.begun = path, None, threading.Event(), time.monotonic()


def graphics():
    """Start Direct3D 9 once (Windows). Qt does this for its first window (a check for OpenGL that no setting skips), and the first time in a
    program Windows lists every mode of every screen for it."""
    if os.name != 'nt' or os.environ.get('QT_QPA_PLATFORM') == 'offscreen':
        return None
    import ctypes

    def run():
        try:
            library = ctypes.WinDLL('d3d9.dll', winmode=0x800)              # from Windows' own folder only
            library.Direct3DCreate9.restype = ctypes.c_void_p
            made = library.Direct3DCreate9(32)                              # D3D_SDK_VERSION
            if made:
                methods = ctypes.cast(ctypes.c_void_p.from_address(made).value, ctypes.POINTER(ctypes.c_void_p))
                ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(methods[2])(made)       # IUnknown::Release
        except (OSError, AttributeError):
            pass
    return _begin(run, 'early-graphics')


def programs(files):
    """``files``: what the app was started with."""
    from .folders import in_order
    global _reading
    first = next((path for path in in_order(files) if os.path.isfile(path)), None)
    reading = _reading = _Reading(first) if first else None

    def run():
        from . import media, proc
        from .errors import MultitoolError
        try:
            if reading is not None:
                reading.clip = media.read(first)
            else:
                proc.run([proc.exe('ffprobe'), '-hide_banner', '-version'], timeout=60, check=False)
        except (MultitoolError, OSError):
            pass                                                            # no such program, or no video: said when it is opened
        finally:
            if reading is not None:
                reading.done.set()
        try:
            proc.run([proc.exe('ffmpeg'), '-hide_banner', '-version'], timeout=60, check=False)
        except (MultitoolError, OSError):
            pass
    return _begin(run, 'early-programs')


def take(path, cancel=None):
    """The clip of the file the app was started with, once; waits while it is being read. None: read it yourself."""
    global _reading
    reading = _reading
    if reading is None or os.path.normcase(os.path.abspath(path)) != os.path.normcase(reading.path):
        return None
    _reading = None
    while not reading.done.wait(0.02):
        if time.monotonic() - reading.begun > _WORTH or cancel is not None and cancel.cancelled:
            return None
    clip = reading.clip
    return clip if clip is not None and time.monotonic() - reading.begun < _WORTH and clip.current() else None


def _begin(work, name):
    thread = threading.Thread(target=work, name=name, daemon=True)
    thread.start()
    return thread
