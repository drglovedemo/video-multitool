"""The player engine every page shares: Qt's player for moving pictures and sound, ffmpeg for exact frames.

Times are seconds from the clip's start, as everywhere in the app. Qt counts in whole milliseconds and can land one
frame off at the border of two frames, so it is always sent to the middle of a frame.

With the equalizer on, the sound takes a way of its own (``sound``) and is heard a moment later than Qt thinks; pictures and
position are then held back by the same moment. Without it nothing of that is in use.
"""
from __future__ import annotations

import ctypes
import math
import os
import re
import sys
import threading
import time
from bisect import bisect_right
from collections import deque

from PySide6.QtCore import QCoreApplication, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QGuiApplication, QImage

from core import frames, media, startlog
from core.strip import image

from . import card, equalizer, sound, texts
from .errands import Errands
from .outputs import Outputs

_TICK = 33                      # ms between two ``moved`` while playing
_NO_FRAME = 2500                # ms without an answer to a seek before the next one is sent
_SLOW = 1200                    # ms without an answer before ffmpeg draws the frame meanwhile (a busy computer needs up to 1000)
_SETTLED = 70                   # ms without another seek before ffmpeg is asked for the exact frame
_EARLY = 0.002                  # seconds a frame's stated start may be off
_LOOK_AHEAD = (2, 60, 3600)     # seconds searched for the next frame: a screen recording can stand still for minutes
_LARGEST = 2560, 1440           # an exact frame, at most
_OVERLAP = 20                   # subtitles of a file that begin before another one has ended, at most
_STYLES = re.compile(r'\{\\[^}]*\}|</?[a-zA-Z][^>]*>')         # "{\\i1}" and "<i>" in subtitles


def _multimedia():
    """QtMultimedia with its ffmpeg engine, on both systems, and without its messages: they name the files played."""
    os.environ['QT_MEDIA_BACKEND'] = 'ffmpeg'
    first = 'PySide6.QtMultimedia' not in sys.modules
    from PySide6 import QtMultimedia
    if first:
        _silence()
        startlog.note('multimedia loaded')
    return QtMultimedia


def _silence():
    for library in equalizer.libraries('avutil'):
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
    subtitle_changed = Signal(str)      # the words to show now; '': none
    _loaded_early = Signal()            # (``get_ready``)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.clip = None
        self.follows = False            # (see ``close``)
        self.frame = None               # the newest QVideoFrame
        self.still: QImage | None = None        # an exact frame that lies over it
        self.sharp = _LARGEST           # how large an exact frame is useful (Picture says so)
        self._media = self._sink = self._audio = self._devices = None
        self._volume, self._fade, self._muted, self._rate = 1.0, 1.0, False, 1.0
        self._app = None                # the app's volume (``follow``)
        self.subtitle = ''              # the words that belong to the picture now
        self.make_speaker = None        # where the equalizer's sound goes instead of the system's output (tests)
        self._gains: tuple[float, ...] | None = None        # None: the equalizer is off
        self._path: sound.SoundPath | None = None
        self._by_path = False                               # the sound goes through ``_path`` now
        self._held: deque = deque()                         # (when, picture): waiting for their sound to be heard
        self._hold = QTimer(self, singleShot=True, timeout=self._show_held)
        self._hold.setTimerType(Qt.TimerType.PreciseTimer)
        self._ending = QTimer(self, singleShot=True, timeout=self._finish)
        self._errands = Errands()
        self.outputs = Outputs(self)                        # which sound output is used, and which there are
        self.outputs.moved.connect(self._use_output)
        self._tick = QTimer(self, interval=_TICK, timeout=self._report)
        self._late = QTimer(self, interval=_NO_FRAME, singleShot=True, timeout=self._no_answer)
        self._slow = QTimer(self, interval=_SLOW, singleShot=True, timeout=self._draw_meanwhile)
        self._settle = QTimer(self, interval=_SETTLED, singleShot=True, timeout=self._ask_still)
        self._loaded_early.connect(self._make_early, Qt.ConnectionType.QueuedConnection)
        self.moved.connect(self._say_words)
        self._forget()
        QCoreApplication.instance().aboutToQuit.connect(self.close)

    def _forget(self):
        self._position = 0.0
        self._playing = self._loaded = self._broken = self._at_end = False
        self._steady = True                     # every frame lasts as long as the others
        self._target: float | None = None       # where the next seek goes (the middle of a frame)
        self._sent: float | None = None         # the seek Qt is working on
        self._drawn = False                     # ``still`` is the frame of the newest position
        self._meanwhile = False                 # ffmpeg was asked for it because Qt is slow
        self._blind = False                     # Qt has not shown one picture of this file in good time
        self._steps = 0                         # steps waiting for the frames' times
        self._times: list[float] = []           # when the frames around the position start (varying frame rate)
        self._from = 0.0                        # where playing began: the position never shows less
        self._sound_track: int | None = None    # what the user chose; None: the file's own choice
        self._subtitle_track: int | None = None
        self._words = None                      # subtitles from a file of their own: what has start, end and text
        self._starts: list[float] = []

    # ----- opening and closing -----

    def open(self, clip):
        self.close(follows=True)
        self.clip = clip
        self._steady = clip.video is not None and frames.steady(clip)
        if clip.video is not None:
            card.keep_ready()
        if self._media is None:
            self._build()
        if clip.audio and self._audio is None and _may_sound():
            self._build_sound()
        self._choose_path()
        self._media.blockSignals(True)          # while it changes files it speaks about the old one
        self._media.setSource(QUrl.fromLocalFile(os.path.abspath(clip.path)))
        self._media.blockSignals(False)
        status = self._media.mediaStatus()      # said while nobody was listening
        if status != self._qt.QMediaPlayer.MediaStatus.LoadingMedia:
            self._status(status)

    def get_ready(self, *, video: bool = True):
        """Load what the first clip will need, before there is one. The slow part is on threads; the rest takes the window's thread a few
        thousandths of a second at a time. ``open`` may come at any moment meanwhile. ``video``: the graphics card's driver too (Windows; 50 MB,
        which the first video takes anyway, and a tenth of a second sooner to its first picture)."""
        def load():
            try:
                _multimedia()
                self._loaded_early.emit()
            except (ImportError, RuntimeError):         # said when a clip is opened; or the page is gone
                pass
        if video:
            card.keep_ready()
        if self._media is None:
            threading.Thread(target=load, name='frames-ready', daemon=True).start()

    def _make_early(self):
        if self._media is None:
            self._build()
            self._loaded_early.emit()                   # the sound in the next turn
        elif self._audio is None and _may_sound():
            self._build_sound()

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
        self._sink.subtitleTextChanged.connect(self._told)

    def _build_sound(self):
        self._audio = self._qt.QAudioOutput(self)
        self._set_audio()
        self._devices = self._qt.QMediaDevices(self)
        self._devices.audioOutputsChanged.connect(self._follow_device)
        if (used := self.outputs.used) is not None:
            self._audio.setDevice(used.device)
        if not self._by_path:
            self._media.setAudioOutput(self._audio)
        self.outputs.ask()

    def _follow_device(self):
        """Headphones were plugged in or taken out: go on where the system plays now, or on the chosen output if that is back."""
        self.outputs.changed()
        if self.outputs.used is None:
            self._use_output()

    def _use_output(self):
        """Go on with the output that is to be used now."""
        used = self.outputs.used
        if self._audio is not None:
            self._audio.setDevice(used.device if used is not None else self._qt.QMediaDevices.defaultAudioOutput())
        if self._path is not None:
            self._path.new_device()

    def _new_speaker(self):
        """On the equalizer's thread."""
        used = self.outputs.used
        return sound.Speaker(used.device if used is not None else None)

    def close(self, follows: bool = False):
        """Let go of the file. ``open`` may follow at once. ``follows``: another one is being opened, so its last picture may stay so long."""
        self.follows = follows
        was_playing = self._playing
        for timer in (self._tick, self._late, self._slow, self._settle, self._hold, self._ending):
            timer.stop()
        self._held.clear()
        if self._by_path:
            self._path.run(False)
        self._errands.forget_all()
        self._forget()
        self.clip = self.frame = self.still = None
        if self._media is not None:
            self._media.blockSignals(True)
            self._media.stop()
            self._media.setSource(QUrl())
            self._media.blockSignals(False)
        if self._app is not None and not follows:
            self._app.keep()                    # the page may be closing with the app
        self._said('')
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
        self._use_tracks()
        self._media.pause()
        if self._target is None:
            self._target = self._middle(self._position)
        self._send(move=not self._first(self._target))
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
        self._slow.stop()
        self._sent = self._target = None
        gone = not os.path.exists(self.clip.path)
        self.failed.emit((texts.GONE if gone else texts.CANNOT_PLAY).format(name=os.path.basename(self.clip.path)))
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
            self._ending.start(round(1000 * self._behind)) if self._behind else self._finish()

    def _finish(self):
        """The end was reached, and heard."""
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
        if self._playing and self._behind and sent is None and self._target is None:
            self._held.append((time.perf_counter() + self._behind, self._qt.QVideoFrame(frame)))
            if not self._hold.isActive():
                self._hold.start(round(1000 * self._behind))
            return
        self.frame = self._qt.QVideoFrame(frame)
        if self._target is not None:            # the user is further already
            self._send()
        else:
            self._slow.stop()
            if sent is not None and not self._playing:
                if self._steady and self.clip.jumps and self._shows(sent):
                    if self._meanwhile:         # not needed any more
                        self._errands.forget('still')
                elif self._drawn:               # beside the frame, and the right one is shown already
                    return
                elif not (self._meanwhile and self._errands.busy()):
                    self._settle.start()        # beside the frame (TV recordings), or Qt cannot say which one it is
        if self.still is not None and not self._settle.isActive():
            self.still = None
        self.picture_changed.emit()

    def _show_held(self):
        """The sound that belongs to a picture is heard now."""
        now, shown = time.perf_counter() + 0.001, None
        while self._held and self._held[0][0] <= now:
            shown = self._held.popleft()[1]
        if self._held:
            self._hold.start(max(1, round(1000 * (self._held[0][0] - now))))
        if shown is not None:
            self.frame, self.still = shown, None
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
        elif not self._drawn or self._blind:
            self._settle.start()

    # ----- playing -----

    @property
    def loading(self) -> bool:
        """A clip was handed over, and Qt has not opened it yet."""
        return self.clip is not None and not self._loaded and not self._broken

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
            now = self._media.position() / 1000 - self._offset()
            if self._behind:
                now = max(self._from, now - self._behind * self._rate)
            return min(self.seconds, max(0.0, now))
        return self._position

    @property
    def busy(self) -> bool:
        """The picture of the newest position is still on its way."""
        if self._drawn and not self._steps:
            return False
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
        self._slow.stop()
        self._drawn = False
        self._errands.forget_all()
        if self._at_end:                        # it stopped by itself, and plays from the start unless told otherwise
            self._at_end = False
            self._media.setPosition(self._to_qt(self._position))
        self._from = self._position
        if self._by_path:
            self._path.run(True)
        self._media.play()
        self._tick.start()

    def pause(self):
        if not self._playing:
            return
        position = self._position = self.position       # first: who hears that it stopped asks at once where, and shows it
        self._stop_playing()
        if self._loaded and self._sent is None and self.frame is not None and self.clip.video is not None:
            begin, _ = self._frame_span()
            if abs(begin - position) < 1:       # what is seen is where it is, not where the sound has got to
                self._position = min(self.seconds, max(0.0, begin))
        if self._behind:                        # Qt is further already than what was seen and heard: back to that
            self._go(self._position)
        elif self.clip is not None and self.clip.video is not None and not self.clip.jumps:
            self._settle.start()                # Qt counts such a file one picture apart from ffmpeg, which saves it
        self.moved.emit(self._position)
        self.picture_changed.emit()

    def _stop_playing(self):
        """No further ``moved``; the picture stays."""
        if self._loaded and not self._at_end:
            self._media.pause()
        self._tick.stop()
        self._ending.stop()
        if self._by_path:
            self._path.run(False)
        if self._playing:
            self._playing = False
            self.state_changed.emit(False)

    def toggle(self):
        self.pause() if self._playing else self.play()

    def _report(self):
        self.moved.emit(self.position)

    def not_shown(self):
        """From ``Picture``: Qt hands over pictures that nobody here can turn into colours. Better to say so than to show nothing."""
        if self.clip is not None and self.frame is not None:
            self._break()

    def set_volume(self, volume: float, fade: float = 1.0):
        """``fade``: a share of it, for a sound that gets softer by itself. Only the volume leaves the equalizer room for a boost."""
        self._volume, self._fade = max(0.0, volume), min(1.0, max(0.0, fade))
        self._tell_volume()

    def set_muted(self, muted: bool):
        self._muted = muted
        self._tell_volume()

    def follow(self, listening):
        """The app's one volume and mute (``core.volume.Listening``), on top of what the page itself sets here."""
        self._app = listening
        listening.changed.connect(self._tell_volume)
        self._tell_volume()

    @property
    def heard(self) -> tuple[float, float, bool]:
        """(how loud, 0 to 1; the share of it that a fade leaves; silent), with the app's volume in it. What a page wants louder than it is
        (above 1) is heard as far as the app's volume leaves room."""
        app, muted = (1.0, False) if self._app is None else (self._app.loudness, self._app.muted)
        return min(1.0, self._volume * app), self._fade, self._muted or muted

    def _set_audio(self):
        volume, fade, muted = self.heard
        self._audio.setVolume(volume * fade)
        self._audio.setMuted(muted)

    def _tell_volume(self):
        if self._audio is not None:
            self._set_audio()
        if self._path is not None:
            self._path.set_volume(self.heard)

    def set_rate(self, rate: float):
        self._rate = rate
        if self._loaded:
            self._media.setPlaybackRate(rate)
        if self._path is not None:
            self._path.set_tempo(rate)

    # ----- the equalizer -----

    def set_equalizer(self, gains):
        """Ten gains in dB (``equalizer.BANDS``), heard at once; None: off."""
        self._gains = None if gains is None or not equalizer.available() else equalizer.clean(gains)
        if self._path is not None and self._gains is not None:
            self._path.set_gains(self._gains)
        self._choose_path()

    @property
    def _behind(self) -> float:
        """How much later than Qt thinks the sound is heard, in seconds."""
        return sound.behind(self._rate) if self._by_path else 0.0

    def _choose_path(self):
        """Through the equalizer only while it changes something. Once there it stays until it is switched off: a slider that
        passes the middle must not make the sound jump."""
        if self._media is None or self.clip is None:
            return
        wanted = (self._gains is not None and (self._by_path or any(self._gains)) and bool(self.clip.audio)
                  and (self.make_speaker is not None or _may_sound()))
        if wanted == self._by_path:
            return
        now, playing = self.position, self._playing and self._loaded
        if wanted:
            if self._path is None:
                self._path = sound.SoundPath(self._qt, self.make_speaker or self._new_speaker, self._gains, self._rate, self.heard)
                self.destroyed.connect(self._path.close)
            self._media.setAudioOutput(None)
            self._media.setAudioBufferOutput(self._path.output)
        else:
            self._path.run(False)
            self._media.setAudioBufferOutput(None)
            if self._audio is not None:
                self._media.setAudioOutput(self._audio)
        track = self._media.activeAudioTrack()
        if self._loaded and track >= 0:         # else a player that had no output keeps sending nothing (Qt 6.12)
            self._media.setActiveAudioTrack(-1)
            self._media.setActiveAudioTrack(track)
        self._by_path = wanted
        self._held.clear()
        if playing:
            self._go(now)
            if wanted:
                self._path.run(True)

    # ----- sound tracks and subtitles -----

    @property
    def sound_track(self) -> int | None:
        """Which of ``clip.audio`` is heard."""
        if self.clip is None or not self.clip.audio:
            return None
        if self._sound_track is not None:
            return self._sound_track
        if self._loaded and len(self._media.audioTracks()) == len(self.clip.audio) and self._media.activeAudioTrack() >= 0:
            return self._media.activeAudioTrack()
        return self.clip.audio.index(self.clip.sound)

    def set_sound_track(self, number: int):
        """Hear this one of ``clip.audio``, also when chosen while the file is still being opened."""
        if self.clip is not None and 0 <= number < len(self.clip.audio) and number != self.sound_track:
            self._sound_track = number
            self._change_tracks()

    @property
    def subtitle_track(self) -> int | None:
        """Which of ``clip.subtitles`` is shown; None: none."""
        return self._subtitle_track

    def set_subtitle_track(self, number: int | None):
        """Show this one of ``clip.subtitles`` (only those made of text), or None."""
        if self.clip is None or number == self._subtitle_track:
            return
        if number is None or 0 <= number < len(self.clip.subtitles) and self.clip.subtitles[number].text:
            if number is not None:
                self._words = None
            self._subtitle_track = number
            self._change_tracks()

    def show_words(self, cues):
        """Subtitles from a file of their own (``core.subtitles.cues``: start, end, text; in the order of their starts) in place of those in
        the video, until it is closed. None: no more."""
        if self.clip is None:
            return
        self.set_subtitle_track(None)
        self._words = None if cues is None else tuple(cues)
        self._starts = [cue.start for cue in self._words or ()]
        if cues is None:
            self._said('')
        else:
            self._say_words(self.position)

    def _say_words(self, seconds: float):
        if self._words is not None:
            last = bisect_right(self._starts, seconds + frames.ROUNDING)
            now = self._words[max(0, last - _OVERLAP):last]
            self._said('\n'.join(cue.text for cue in now if seconds < cue.end))

    def _told(self, words: str):
        """By Qt, of the track in the video."""
        if self._words is None:
            self._said(words)

    def _change_tracks(self):
        if self._loaded:
            now = self.position
            self._use_tracks()
            self._go(now)                       # Qt opens the tracks anew: be sure to be at the same place

    def _use_tracks(self):
        if self._sound_track is not None:
            self._media.setActiveAudioTrack(self._sound_track)
        number, tracks = self._subtitle_track, self.clip.subtitles
        if number is not None and len(self._media.subtitleTracks()) < len(tracks):      # Qt leaves out those made of pictures
            number = sum(track.text for track in tracks[:number])
        self._media.setActiveSubtitleTrack(-1 if number is None else number)
        if number is None and self._words is None:
            self._said('')

    def _said(self, words: str):
        words = _STYLES.sub('', words).replace('\\N', '\n').replace('\\n', '\n').replace('\\h', ' ').strip()
        if words != self.subtitle:
            self.subtitle = words
            self.subtitle_changed.emit(words)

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
        self._drawn = self._meanwhile = False
        self._settle.stop()
        self._ending.stop()
        self._slow.start()
        if self._by_path:
            self._from = seconds
            self._held.clear()
            self._path.flush()
        if exact or self._broken:
            self._settle.start()
        if self._loaded and self._sent is None:
            self._send()
        self.moved.emit(seconds)

    def _send(self, move: bool = True):
        """Ask Qt for the newest position; the next one waits until this one is answered. ``move=False``: it is there already."""
        self._sent, self._target = self._target, None
        if move:
            self._media.setPosition(self._to_qt(self._sent))
        if self._at_end:                        # it had stopped: paused again, it shows the picture there
            self._at_end = False
            self._media.play() if self._playing else self._media.pause()
        if self.clip.video is None:             # only sound: no picture will answer
            self._sent = None
        else:
            self._late.start()
            if not self._slow.isActive():
                self._slow.start()

    def _first(self, moment: float) -> bool:
        """Inside the first frame of a TV recording. Sent there, Qt has no picture before the next key frame, half a second or
        more later; just opened, it begins with the first one."""
        track = self.clip.video
        return (track is not None and self.clip.container in ('mpegts', 'mpeg') and bool(track.fps)
                and moment < track.start + 1 / float(track.fps))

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

    def _draw_meanwhile(self):
        """Qt is slow with this seek, or will never answer it: the user need not wait for that."""
        if self._loaded and not (self._drawn or self._settle.isActive() or self._errands.busy()):
            self._meanwhile = True
            self._ask_still()

    def _ask_still(self):
        if self.clip is None or self.clip.video is None or self._playing:
            return
        clip, position, (width, height) = self.clip, self._position, self.sharp

        def draw(cancel):
            return image(frames.still(clip, position, max_width=width, max_height=height, cancel=cancel))
        self._errands.send('still', draw, self._still_drawn)

    def _still_drawn(self, picture: QImage | None):
        if picture is not None and not self._playing:
            self.still, self._drawn = picture, True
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
