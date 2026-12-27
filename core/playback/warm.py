"""Prepares Qt's player in the background.

The first time a program plays anything, Qt looks through all that its ffmpeg can do. That took 0.15 s of the window's time, just when
the first file was opened and the page was moving. Qt does it once per program, so here it is done for a moment of silence, on a
thread of its own, before anyone opens a file. If a file is opened meanwhile, it waits for the rest of it, as it did before.

Qt's engine itself is loaded by the window's thread (about 35 ms, while nothing moves). Loaded for the first time by the other
thread, just after the app has started, it ended the whole program about once in twelve starts of a test.
"""
from __future__ import annotations

import io
import threading
import wave

_AT_MOST = 3000         # ms: then it is left as it is, and the first file takes longer
_thread: threading.Thread | None = None


def prepare(multimedia):
    """``multimedia``: a function that gives QtMultimedia. From the window's thread. Does not wait, and does it once."""
    global _thread
    if _thread is None:
        multimedia().QMediaPlayer()
        _thread = threading.Thread(target=_play_silence, args=(multimedia,), name='prepares-player')      # not a daemon: the
        _thread.start()                                                     # program ends after it, never in the middle of it


def ended(seconds: float) -> bool:
    """When the app closes: is the preparation over, or within this time? If Qt never answers, Python would wait for it for ever."""
    if _thread is not None:
        _thread.join(seconds)
    return _thread is None or not _thread.is_alive()


def _silence() -> bytes:
    sound = io.BytesIO()
    with wave.open(sound, 'wb') as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(8000)
        writer.writeframes(bytes(3200))
    return sound.getvalue()


def _play_silence(multimedia):
    from PySide6.QtCore import QBuffer, QEventLoop, QIODevice, QTimer, QUrl
    qt, loop, store = multimedia(), QEventLoop(), QBuffer()
    store.setData(_silence())
    store.open(QIODevice.OpenModeFlag.ReadOnly)
    media, sink = qt.QMediaPlayer(), qt.QVideoSink()        # without a sound output: nothing can be heard, no device is opened
    media.setVideoSink(sink)

    def said(status):
        kind = qt.QMediaPlayer.MediaStatus
        if status == kind.LoadedMedia:
            media.pause()                                   # this is what takes the time
        if status not in (kind.NoMedia, kind.LoadingMedia):
            loop.quit()
    media.mediaStatusChanged.connect(said)
    media.setSourceDevice(store, QUrl('silence.wav'))
    QTimer.singleShot(_AT_MOST, loop.quit)
    loop.exec()
    media.mediaStatusChanged.disconnect(said)
    media.stop()
    media.setSourceDevice(None)
