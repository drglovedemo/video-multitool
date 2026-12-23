"""The player engine every page shares: Qt's player for moving pictures and sound, ffmpeg for exact frames.

Times are seconds from the clip's start, as everywhere in the app. Qt counts in whole milliseconds and can land one
frame off at the border of two frames, so it is always sent to the middle of a frame.
"""
from __future__ import annotations

import ctypes
import math
import os
import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QGuiApplication, QImage

from core import frames, media
from core.strip import image

from . import texts
from .errands import Errands

_TICK = 33                      # ms between two ``moved`` while playing
_NO_FRAME = 2500                # ms without an answer to a seek before the next one is sent
_SETTLED = 70                   # ms without another seek before ffmpeg is asked for the exact frame
_EARLY = 0.002                  # seconds a frame's stated start may be off
_LOOK_AHEAD = (2, 60, 3600)     # seconds searched for the next frame: a screen recording can stand still for minutes
_LARGEST = 2560, 1440           # an exact frame, at most


def _multimedia():
    """QtMultimedia with its ffmpeg engine, on both systems, and without its messages: they name the files played."""
    os.environ['QT_MEDIA_BACKEND'] = 'ffmpeg'
    first = 'PySide6.QtMultimedia' not in sys.modules
    from PySide6 import QtMultimedia
    if first:
        _silence(Path(QtMultimedia.__file__).parent)
    return QtMultimedia


def _silence(folder: Path):
    names = ('avutil*.dll',) if os.name == 'nt' else ('Qt/lib/libavutil*.dylib', 'libavutil*.dylib')
    for library in (file for name in names for file in folder.glob(name)):
        try:
            ctypes.CDLL(str(library)).av_log_set_level(-8)          # AV_LOG_QUIET
        except (OSError, AttributeError):       # only the messages on a console nobody sees
            pass


def _may_sound() -> bool:
    """Tests and hidden runs never open a sound device."""
    return QGuiApplication.platformName() != 'offscreen' and os.environ.get('QT_QPA_PLATFORM') != 'offscreen'


class Player(QObject):
    opened = Signal()
    moved = Signal(float)               # about 30 times a second while playing, once after each seek
    state_changed = Signal(bool)        # True: playing
    ended = Signal()
    failed = Signal(str)                # a sentence for the user; seeking still shows pictures
    picture_changed = Signal()          # for Picture

    def __init__(self, parent=None):
        super().__init__(parent)
        self.clip = None
        self.frame = None               # the newest QVideoFrame
        self.still: QImage | None = None        # an exact frame that lies over it
        self.sharp = _LARGEST           # how large an exact frame is useful (Picture says so)
        self._media = self._sink = self._audio = self._devices = None
        self._volume, self._muted, self._rate = 1.0, False, 1.0
        self._errands = Errands()
        self._tick = QTimer(self, interval=_TICK, timeout=self._report)
        self._late = QTimer(self, interval=_NO_FRAME, singleShot=True, timeout=self._no_answer)
        self._settle = QTimer(self, interval=_SETTLED, singleShot=True, timeout=self._ask_still)
        self._forget()
        QCoreApplication.instance().aboutToQuit.connect(self.close)

    def _forget(self):
        self._position = 0.0
        self._playing = self._loaded = self._broken = self._at_end = False
        self._steady = True                     # every frame lasts as long as the others
        self._target: float | None = None       # where the next seek goes (the middle of a frame)
        self._sent: float | None = None         # the seek Qt is working on
        self._blind = False                     # Qt has not shown one picture of this file in good time
        self._steps = 0                         # steps waiting for the frames' times
        self._times: list[float] = []           # when the frames around the position start (varying frame rate)

    # ----- opening and closing -----

    def open(self, clip):
        self.close()
        self.clip = clip
        self._steady = clip.video is not None and frames.steady(clip)
        if self._media is None:
            self._build()
        if clip.audio and self._audio is None and _may_sound():
            self._build_sound()
        self._media.blockSignals(True)          # while it changes files it speaks about the old one
        self._media.setSource(QUrl.fromLocalFile(os.path.abspath(clip.path)))
        self._media.blockSignals(False)
        status = self._media.mediaStatus()      # said while nobody was listening
        if status != self._qt.QMediaPlayer.MediaStatus.LoadingMedia:
            self._status(status)

    def _build(self):
        self._qt = _multimedia()
        self._media = self._qt.QMediaPlayer(self)
        self._sink = self._qt.QVideoSink(self)
        self._media.setVideoSink(self._sink)
        # Queued: Qt must not be asked for something new in the middle of telling us something.
        queued = Qt.ConnectionType.QueuedConnection
        self._media.mediaStatusChanged.connect(self._status, queued)
        self._media.errorOccurred.connect(self._problem, queued)
        self._sink.videoFrameChanged.connect(self._arrived)

    def _build_sound(self):
        self._audio = self._qt.QAudioOutput(self)
        self._audio.setVolume(self._volume)
        self._audio.setMuted(self._muted)
        self._media.setAudioOutput(self._audio)
        self._devices = self._qt.QMediaDevices(self)
        self._devices.audioOutputsChanged.connect(self._follow_device)

    def _follow_device(self):
        """Headphones were plugged in or taken out: go on where the system plays now."""
        self._audio.setDevice(self._qt.QMediaDevices.defaultAudioOutput())

    def close(self):
        """Let go of the file. ``open`` may follow at once."""
        was_playing = self._playing
        for timer in (self._tick, self._late, self._settle):
            timer.stop()
        self._errands.forget_all()
        self._forget()
        self.clip = self.frame = self.still = None
        if self._media is not None:
            self._media.blockSignals(True)
            self._media.stop()
            self._media.setSource(QUrl())
            self._media.blockSignals(False)
        self.picture_changed.emit()
        if was_playing:
            self.state_changed.emit(False)

    # ----- what Qt's player says -----

    def _status(self, status):
        kind = self._qt.QMediaPlayer.MediaStatus
        if self.clip is None or status != self._media.mediaStatus():        # about an earlier file, or already over
            return
        if status == kind.LoadedMedia and not self._loaded and not self._broken:
            self._begin()
        elif status == kind.EndOfMedia:
            self._over()
        elif status == kind.InvalidMedia:
            self._break()

    def _begin(self):
        self._loaded = True
        if self.clip.video is not None and not self._media.hasVideo():
            self._break()
            return
        self._media.setPlaybackRate(self._rate)
        self._media.pause()
        if self._target is None:
            self._target = self._middle(self._position)
        self._send()
        if self._playing:
            self._start()
        self.opened.emit()

    def _problem(self, _error, _words):
        if self.clip is not None:
            self._break()

    def _break(self):
        """Qt cannot play it: the exact frames from ffmpeg remain."""
        if self._broken:
            return
        self._broken, self._loaded = True, False
        self._stop_playing()
        self._late.stop()
        self._sent = self._target = None
        gone = not os.path.exists(self.clip.path)
        self.failed.emit((texts.GONE if gone else texts.CANNOT_PLAY).format(name=Path(self.clip.path).name))
        if self.clip is not None:               # the page may have closed it
            self._settle.start()

    def _over(self):
        self._at_end = True
        if self.clip.video is not None and self.frame is None and (self._sent or 0) <= self.seconds / 2:
            self._break()                       # it went through the file without one picture: a kind it cannot decode
            return
        if self._sent is not None and not self._playing:        # sent beyond the last frame
            self._late.stop()
            self._no_answer()
        if self._playing:
            self._stop_playing()
            self._position = self.seconds
            self.moved.emit(self._position)
            self.ended.emit()

    def _arrived(self, frame):
        """A picture from Qt: the next one while playing, or the answer to a seek."""
        if self.clip is None or not frame.isValid() or not self._loaded:
            return
        sent, self._sent = self._sent, None
        self._late.stop()
        self.frame = self._qt.QVideoFrame(frame)
        if self._target is not None:            # the user is further already
            self._send()
        elif sent is not None and not self._playing and not (self._steady and self.clip.jumps and self._shows(sent)):
            self._settle.start()                # beside the frame (TV recordings), or Qt cannot say which one it is
        if self.still is not None and not self._settle.isActive():
            self.still = None
        self.picture_changed.emit()

    def _shows(self, moment: float) -> bool:
        begin, end = self._frame_span()
        return begin - _EARLY <= moment < end - _EARLY

    def _frame_span(self) -> tuple[float, float]:
        """When the picture shown starts and ends."""
        begin, end = self.frame.startTime(), self.frame.endTime()
        if begin < 0:
            return -math.inf, math.inf
        return begin / 1e6 - self._offset(), (end / 1e6 - self._offset()) if end > begin else math.inf

    def _offset(self) -> float:
        """Qt moves a file's times so that they start at 0, but only when they start later than that."""
        return min(0.0, media.clip_zero(self.clip.info))

    def _no_answer(self):
        """No picture came for a seek: beyond the last frame, or damaged there."""
        self._sent = None
        self._blind = self.frame is None
        if self._target is not None:
            self._send()
        else:
            self._settle.start()

    # ----- playing -----

    @property
    def playing(self) -> bool:
        return self._playing

    @property
    def seconds(self) -> float:
        """The clip's length."""
        if self.clip is None:
            return 0.0
        return self.clip.seconds or (self._media.duration() / 1000 if self._loaded else 0.0)

    @property
    def position(self) -> float:
        if self._playing and self._loaded and self._sent is None and self._target is None:
            return min(self.seconds, max(0.0, self._media.position() / 1000 - self._offset()))
        return self._position

    @property
    def busy(self) -> bool:
        """The picture of the newest position is still on its way."""
        return (self._sent is not None or self._target is not None or self._settle.isActive() or self._errands.busy())

    def play(self):
        if self.clip is None or self._broken or self._playing:
            return
        if self._position >= self._last_moment():
            self._go(0.0)
        self._playing = True
        self._steps = 0
        if self._loaded:
            self._start()
        self.state_changed.emit(True)

    def _start(self):
        self._settle.stop()
        self._errands.forget_all()
        if self._at_end:                        # it stopped by itself, and plays from the start unless told otherwise
            self._at_end = False
            self._media.setPosition(self._to_qt(self._position))
        self._media.play()
        self._tick.start()

    def pause(self):
        if not self._playing:
            return
        position = self.position
        self._stop_playing()
        self._position = position
        if self._loaded and self._sent is None and self.frame is not None and self.clip.video is not None:
            begin, _ = self._frame_span()
            if abs(begin - position) < 1:       # what is seen is where it is, not where the sound has got to
                self._position = min(self.seconds, max(0.0, begin))
        if self.clip is not None and self.clip.video is not None and not self.clip.jumps:
            self._settle.start()                # Qt counts such a file one picture apart from ffmpeg, which saves it
        self.moved.emit(self._position)
        self.picture_changed.emit()

    def _stop_playing(self):
        """No further ``moved``; the picture stays."""
        if self._loaded and not self._at_end:
            self._media.pause()
        self._tick.stop()
        if self._playing:
            self._playing = False
            self.state_changed.emit(False)

    def toggle(self):
        self.pause() if self._playing else self.play()

    def _report(self):
        self.moved.emit(self.position)

    def set_volume(self, volume: float):
        self._volume = min(1.0, max(0.0, volume))
        if self._audio is not None:
            self._audio.setVolume(self._volume)

    def set_muted(self, muted: bool):
        self._muted = muted
        if self._audio is not None:
            self._audio.setMuted(muted)

    def set_rate(self, rate: float):
        self._rate = rate
        if self._loaded:
            self._media.setPlaybackRate(rate)

    # ----- going somewhere -----

    def seek(self, seconds: float, *, exact: bool = False):
        """Go to this moment. While dragging, call it as often as you like: only the newest one is carried out.
        ``exact``: ffmpeg draws the frame too, for cut points."""
        if self.clip is None:
            return
        self._steps = 0
        self._go(min(self.seconds or math.inf, max(0.0, seconds)), exact)

    def _go(self, seconds: float, exact: bool = False):
        self._position = seconds
        self._target = None if self._broken else self._middle(seconds)
        self._errands.forget('still')
        self._settle.stop()
        if exact or self._broken:
            self._settle.start()
        if self._loaded and self._sent is None:
            self._send()
        self.moved.emit(seconds)

    def _send(self):
        """Ask Qt for the newest position; the next one waits until this one is answered."""
        self._sent, self._target = self._target, None
        self._media.setPosition(self._to_qt(self._sent))
        if self._at_end:                        # it had stopped: paused again, it shows the picture there
            self._at_end = False
            self._media.play() if self._playing else self._media.pause()
        if self.clip.video is None:             # only sound: no picture will answer
            self._sent = None
        else:
            self._late.start()

    def _to_qt(self, seconds: float) -> int:
        return max(0, round((seconds + self._offset()) * 1000))

    def _last_moment(self) -> float:
        """The middle of the last frame. Beyond it Qt shows nothing."""
        if self.clip.video is None:
            return max(0.0, self.seconds - 0.01)
        return min(frames.last_moment(self.clip), self.seconds or math.inf)

    def _middle(self, seconds: float) -> float:
        """The middle of the frame shown at this moment."""
        track = self.clip.video
        if track is None:
            return seconds
        if not self._steady:
            begin = [time for time in self._times if time <= seconds + frames.ROUNDING]
            if not begin or len(begin) == len(self._times):
                return min(seconds, self._last_moment())
            return (begin[-1] + self._times[len(begin)]) / 2
        number = max(0, frames.number_at(track, seconds))
        return min(track.start + (number + 0.5) / float(track.fps), self._last_moment())

    def step(self, count: int):
        """Exactly this many frames on (or back), and stop there."""
        if self.clip is None or self.clip.video is None or not count:
            return
        self.pause()
        track = self.clip.video
        if not self._steady:
            self._steps += count
            self._step_by_times(self._times)
            return
        last = frames.number_at(track, self._last_moment())
        number = max(0, min(last, frames.number_at(track, self._position)) + count)
        self._go(track.start + float(min(last, number) / track.fps))

    def _step_by_times(self, times: list[float]):
        """The frame rate varies: only the file knows when the next frame comes."""
        now = sum(time <= self._position + frames.ROUNDING for time in times) - 1
        wanted = now + self._steps
        if now >= 0 and (0 <= wanted < len(times) - 1 or times is not self._times):
            steps, self._steps = self._steps, 0
            self._times = times
            self._go(times[min(len(times) - 1, max(0, wanted))])
            return
        if times is not self._times:            # no times in this file: go by the average
            steps, self._steps = self._steps, 0
            self._go(min(self._last_moment(), max(0.0, self._position + steps / float(self.clip.video.fps or 30))))
            return
        clip, position, count = self.clip, self._position, self._steps
        self._errands.send('times', lambda cancel: _times_around(clip, position, count, cancel), self._times_found)

    def _times_found(self, times):
        if self._steps:
            self._step_by_times(times or [])

    # ----- exact frames -----

    def _ask_still(self):
        if self.clip is None or self.clip.video is None or self._playing:
            return
        clip, position, (width, height) = self.clip, self._position, self.sharp

        def draw(cancel):
            return image(frames.still(clip, position, max_width=width, max_height=height, cancel=cancel))
        self._errands.send('still', draw, self._still_drawn)

    def _still_drawn(self, picture: QImage | None):
        if picture is not None and not self._playing:
            self.still = picture
            self.picture_changed.emit()
            if self._blind and self.frame is None and not self._broken:     # ffmpeg can, Qt cannot
                self._break()
        elif picture is None and not self._broken and not os.path.exists(self.clip.path):
            self._break()


def _times_around(clip, position: float, count: int, cancel) -> list[float]:
    """The frames' times around a position, far enough to go ``count`` frames from there."""
    before, found = position, []
    if count < 0:                               # from a key frame well before it
        before = max(0.0, position - 1 + count / 10)
    for after in _LOOK_AHEAD:
        found = frames.frame_times(clip, before, after=position - before + after, cancel=cancel)
        later = sum(time > position + frames.ROUNDING for time in found)
        if later > max(count, 0) or position + after > (clip.seconds or 0):
            break
    return [time for time in found if time >= 0]
