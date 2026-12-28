"""Makes a large picture small before Qt turns it into colours: that takes a 4K picture 80 ms of the window's time, and most of it
is thrown away again when the picture is drawn at the size of the page.

The picture stays as the video stores it, only with fewer pixels, so Qt works out the same colours from it as before. The work is
done by ffmpeg's ``libswscale``, which comes with QtMultimedia. Whenever something does not fit, the answer is None and the
picture is shown the slow way.
"""
from __future__ import annotations

import ctypes
import threading
from functools import cache

import shiboken6
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QImage

from .equalizer import libraries

LARGE = 2000 * 1100             # pixels: below that Qt is quick enough
_AREA = 0x20                    # libswscale/swscale.h: every pixel counts, so thin lines do not flicker
# How a picture is stored -> how the small one is, and ffmpeg's names for both. Without the graphics card Qt cannot turn the last
# one into colours; as P010 it is the same picture in another order.
_FORMATS = {'Format_NV12': ('Format_NV12', b'nv12', b'nv12'), 'Format_P010': ('Format_P010', b'p010le', b'p010le'),
            'Format_YUV420P': ('Format_YUV420P', b'yuv420p', b'yuv420p'), 'Format_YUV420P10': ('Format_P010', b'yuv420p10le', b'p010le')}
# libswscale paints whole blocks of pixels: a picture that is not made smaller gets up to 14 pixels more at the end of a line than it is
# wide. After the last line that is memory of something else, and writing there ends the program. So each line gets this much more.
_SPARE = 32                     # pixels
KEEP = Qt.AspectRatioMode.KeepAspectRatio
# Qt's names for how a video stores its colours -> libswscale's numbers (SWS_CS_...). Others, and HDR, are for Qt.
_COLOURS = {'ColorSpace_BT601': 5, 'ColorSpace_BT709': 1, 'ColorSpace_BT2020': 9}
_HDR = 'ColorTransfer_ST2084', 'ColorTransfer_STD_B67'
_Planes, _Lengths = ctypes.c_void_p * 4, ctypes.c_int * 4


def small(frame, width: float, height: float) -> QImage | None:
    """A ``QVideoFrame`` as a picture of about this size (in pixels of the screen)."""
    kind = frame.surfaceFormat()
    size, names = kind.frameSize(), _FORMATS.get(kind.pixelFormat().name)
    if (frame.rotation().value + kind.rotation().value) % 180:
        width, height = height, width
    goal = QSize(*(max(2, 2 * round(side / 2)) for side in (width, height)))        # colours are stored for two pixels at a time
    if (names is None or size.width() * size.height() < LARGE or goal.width() > 0.75 * size.width()
            or goal.height() > size.height() or kind.viewport() != QRect(0, 0, size.width(), size.height())):
        return None
    try:
        return _made(frame, kind, goal, *names)
    except (OSError, AttributeError):           # this Qt comes without the library
        return None


def coloured(frame, goal: QSize, *, right: bool = False) -> QImage | None:
    """A ``QVideoFrame`` as a finished picture of this size, or as large as it is if that is less, without Qt: for a thread of its own, where
    Qt would first need a second for its first picture. Its colours are those of ``Picture`` while it plays, but for a rounding. None: not this one."""
    kind = frame.surfaceFormat()
    size, names = kind.frameSize(), _FORMATS.get(kind.pixelFormat().name)
    # Qt takes the formula of old television for every picture it colours itself (HD's greens and yellows come out a little off); only the
    # graphics card, which draws the large ones while they play, takes the right one. This has to look like what was there before.
    # ``right``: there was nothing before, so the right one.
    space = kind.colorSpace().name if right or size.width() * size.height() >= LARGE else 'ColorSpace_BT601'
    if space == 'ColorSpace_Undefined':
        space = 'ColorSpace_BT709'
    turned = frame.rotation().value or kind.rotation().value or frame.mirrored() or kind.isMirrored()
    if (names is None or turned or space not in _COLOURS or kind.colorTransfer().name in _HDR
            or kind.viewport() != QRect(0, 0, size.width(), size.height())):
        return None
    if goal.width() > size.width() or goal.height() > size.height():
        goal = size
    try:
        context = _context(size.width(), size.height(), goal.width(), goal.height(), names[1], b'bgra')
        if not context:
            return None
        library, picture = _library(), QImage(goal.width() + _SPARE, goal.height(), QImage.Format.Format_RGB32)
        table = library.sws_getCoefficients(_COLOURS[space])
        library.sws_setColorspaceDetails(context, table, kind.colorRange().name == 'ColorRange_Full', table, 1, 0, 1 << 16, 1 << 16)
        if not frame.map(type(frame).MapMode.ReadOnly):
            return None
        try:
            lines = library.sws_scale(context, *_memory(frame), 0, size.height(),
                                      _Planes(int(shiboken6.VoidPtr(picture.bits()))), _Lengths(picture.bytesPerLine()))
        finally:
            frame.unmap()
        return picture.copy(QRect(QPoint(0, 0), goal)) if lines == goal.height() else None
    except (OSError, AttributeError):                   # this Qt comes without the library
        return None


def anyway(frame, goal: QSize | None = None) -> QImage | None:
    """For a picture Qt has no way to colour: 10 bits a colour, taken apart by the processor, which without the graphics card come out empty
    whatever the video's size. ``goal``: as in ``coloured``."""
    kind = frame.surfaceFormat()
    size, names = kind.frameSize(), _FORMATS.get(kind.pixelFormat().name)
    picture = coloured(frame, size if goal is None or goal.isEmpty() else goal, right=True)
    if picture is None and names is not None:       # turned, or HDR: smaller and in another order Qt can do it
        try:
            picture = _made(frame, kind, QSize(*(max(2, 2 * (side * 3 // 8)) for side in (size.width(), size.height()))), *names)
        except (OSError, AttributeError):
            return None
    return picture


def _made(frame, kind, goal: QSize, stored: str, *names: bytes) -> QImage | None:
    size, video_frame = kind.frameSize(), type(frame)
    context = _context(size.width(), size.height(), goal.width(), goal.height(), *names)
    if not context:
        return None
    small_kind = type(kind)(goal, type(kind.pixelFormat())[stored])
    small_kind.setColorSpace(kind.colorSpace())
    small_kind.setColorTransfer(kind.colorTransfer())
    small_kind.setColorRange(kind.colorRange())
    small_kind.setMaxLuminance(kind.maxLuminance())
    small_kind.setRotation(kind.rotation())
    small_kind.setMirrored(kind.isMirrored())
    made = video_frame(small_kind)
    made.setRotation(frame.rotation())
    made.setMirrored(frame.mirrored())
    if not frame.map(video_frame.MapMode.ReadOnly):
        return None
    try:
        if not made.map(video_frame.MapMode.WriteOnly):
            return None
        try:
            lines = _library().sws_scale(context, *_memory(frame), 0, size.height(), *_memory(made))
        finally:
            made.unmap()
    finally:
        frame.unmap()
    picture = made.toImage()
    return picture if lines == goal.height() and not picture.isNull() else None


def _memory(frame) -> tuple:
    planes = range(frame.planeCount())
    return (_Planes(*(int(shiboken6.VoidPtr(frame.bits(plane))) for plane in planes)),
            _Lengths(*(frame.bytesPerLine(plane) for plane in planes)))


@cache
def _library():
    library = ctypes.CDLL(str(_file('swscale')))
    library.sws_alloc_context.restype = ctypes.c_void_p
    library.sws_init_context.argtypes = (ctypes.c_void_p,) * 3
    library.sws_freeContext.argtypes = (ctypes.c_void_p,)
    library.sws_getCoefficients.restype = ctypes.c_void_p
    library.sws_setColorspaceDetails.argtypes = (*(ctypes.c_void_p,) * 2, ctypes.c_int, ctypes.c_void_p, *(ctypes.c_int,) * 4)
    library.sws_scale.argtypes = (*(ctypes.c_void_p,) * 3, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
    return library


def _file(name: str):
    found = libraries(name)
    if not found:
        raise OSError(name)
    return found[0]


_mine = threading.local()       # each thread its own ``newest``: (for which sizes, libswscale's context), made anew when the window changes its size


def forget():
    """This thread needs no more pictures."""
    wanted, context = getattr(_mine, 'newest', (None, None))
    _mine.newest = None, None
    if context:
        _library().sws_freeContext(context)


def _context(*wanted):
    """None: the library does not take it."""
    newest = getattr(_mine, 'newest', (None, None))
    if newest[0] != wanted:
        library, options = _library(), ctypes.CDLL(str(_file('avutil')))
        options.av_opt_set_int.argtypes = (ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int64, ctypes.c_int)
        options.av_get_pix_fmt.argtypes = (ctypes.c_char_p,)
        library.sws_freeContext(newest[1])
        context = library.sws_alloc_context()
        values = zip((b'srcw', b'srch', b'dstw', b'dsth', b'src_format', b'dst_format', b'sws_flags'),
                     (*wanted[:4], *map(options.av_get_pix_fmt, wanted[4:]), _AREA))
        good = context and all([options.av_opt_set_int(context, key, value, 0) >= 0 for key, value in values])
        if not good or library.sws_init_context(context, None, None) < 0:
            library.sws_freeContext(context)
            context = None
        _mine.newest = newest = wanted, context
    return newest[1]
