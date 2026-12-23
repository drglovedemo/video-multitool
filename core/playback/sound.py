"""The way of the sound while the equalizer is on: Qt's player hands it over piece by piece, at the moment it is due; here it
goes through ``equalizer`` (and ``stretch`` at another speed) to the speakers.

That takes a moment, always the same one (``behind``): the player shows its pictures as much later, so both stay together.
Without the equalizer Qt plays the sound itself and nothing here is used.
"""
from __future__ import annotations

import atexit
import sys
from array import array

import shiboken6
from PySide6.QtCore import QCoreApplication, QObject, Qt, QThread, Signal, Slot

from .equalizer import BLOCK, Equalizer, blend
from .stretch import Stretch

RATE = 48000                    # what Qt hands over, whatever the file has
_BEHIND, _BEHIND_STRETCHED = 0.16, 0.26     # seconds from "due" to "heard": the filter, plus time for the window to be busy
_TOLERATED = 0.025              # seconds the two may drift apart (the sound card has a clock of its own)
_NUDGE = 480                    # samples left out or repeated at a time to bring them together again
_JUMP = 0.05                    # seconds between two pieces that do not belong together


def behind(tempo: float) -> float:
    return _BEHIND if tempo == 1.0 else _BEHIND_STRETCHED


class Speaker:
    """The system's default output. ``Player.make_speaker`` can put something else in its place (tests: a recorder)."""

    def __init__(self):
        from PySide6 import QtMultimedia as qt
        self._qt, self._sink, self._way = qt, None, None
        device = qt.QMediaDevices.defaultAudioOutput()
        if device.isNull():
            return
        wanted = qt.QAudioFormat()
        wanted.setSampleRate(RATE)
        wanted.setChannelCount(2)
        wanted.setSampleFormat(qt.QAudioFormat.SampleFormat.Float)
        if not device.isFormatSupported(wanted):
            wanted.setSampleFormat(qt.QAudioFormat.SampleFormat.Int16)
        self._whole = wanted.sampleFormat() == qt.QAudioFormat.SampleFormat.Int16
        self._frame = wanted.bytesPerFrame()
        self._sink = qt.QAudioSink(device, wanted)
        self._sink.setBufferSize(round(RATE * 2 * _BEHIND_STRETCHED) * self._frame)
        self._way = self._sink.start()

    @property
    def queued(self) -> int:
        """Samples written that have not been heard yet."""
        if self._way is None:
            return 0
        return max(0, self._sink.bufferSize() - self._sink.bytesFree()) // self._frame

    def write(self, sound: array):
        if self._way is None:
            return
        if self._whole:
            sound = array('h', [round(32767 * min(1.0, max(-1.0, value))) for value in sound])
        self._way.write(sound.tobytes())

    def silence(self):
        """Forget what is queued, and be ready for more."""
        if self._sink is not None:
            self._sink.reset()
            self._way = self._sink.start()

    def set_volume(self, volume: float):
        if self._sink is not None:
            self._sink.setVolume(volume)

    def close(self):
        if self._sink is not None:
            self._sink.stop()
        self._sink = self._way = None


class _Worker(QObject):
    """Lives in a thread of its own, so that a busy window does not make the sound stutter."""

    def __init__(self, make_speaker, gains, tempo: float, volume: float):
        super().__init__()
        self._make_speaker, self._gains, self._volume = make_speaker, gains, volume
        self._speaker = self._equalizer = self._stretch = None
        self._tempo, self._running = tempo, False
        self._next: float | None = None         # when the next piece is due, in seconds of the file
        self._between = 0.0                     # samples on their way between Qt and the speaker, at the speaker's speed
        self._drift = 0.0

    # The orders arrive one after the other with the sound, on this thread.
    @Slot(bool)
    def run(self, running: bool):
        self._running = running
        self.flush()

    @Slot()
    def flush(self):
        self._next, self._between, self._drift = None, 0.0, 0.0
        if self._equalizer is not None:
            self._equalizer.reset()
        self._stretch = Stretch(RATE, self._tempo) if self._tempo != 1.0 else None
        if self._speaker is not None:
            self._speaker.silence()

    @Slot(object)
    def set_gains(self, gains):
        self._gains = gains
        if self._equalizer is not None:
            self._equalizer.set_gains(gains)

    @Slot(float)
    def set_tempo(self, tempo: float):
        if tempo != self._tempo:
            self._tempo = tempo
            self.flush()

    @Slot(float)
    def set_volume(self, volume: float):
        self._volume = volume
        if self._speaker is not None:
            self._speaker.set_volume(volume)

    @Slot()
    def new_device(self):
        if self._speaker is not None:
            self._speaker.close()
            self._speaker = None
            self.flush()

    @Slot()
    def close(self):
        self._running = False
        if self._speaker is not None:
            self._speaker.close()
            self._speaker = None

    @Slot(object)
    def hear(self, piece):
        """One piece from Qt, at about the moment it is due."""
        if not self._running or not piece.isValid():
            return
        start, frames = piece.startTime() / 1e6, piece.frameCount()
        if self._next is not None and not -_JUMP < start - self._next < 2.0:      # another place in the file
            self.flush()
        self._next = start + frames / RATE
        if self._speaker is None:
            self._speaker = self._make_speaker()
            self._speaker.set_volume(self._volume)
        if self._equalizer is None:
            self._equalizer = Equalizer(RATE, self._gains)
        sound = array('f')
        sound.frombytes(bytes(piece.constData())[:frames * 8])
        self._keep_together()
        self._between += frames / self._tempo
        if self._stretch is not None:
            sound = self._stretch.process(sound)
        self._write(self._equalizer.process(sound))

    def _keep_together(self):
        """What is still to be heard must always last as long as ``behind`` says."""
        wanted, queued = round(behind(self._tempo) * RATE), self._speaker.queued
        ahead = queued + self._between - wanted
        if queued == 0:                         # the beginning, or it ran dry: silence up to the right moment
            missing = max(0, round(-ahead))
            self._speaker.write(array('f', bytes(8 * missing)))
            self._drift = 0.0
            return
        self._drift += (ahead - self._drift) / 32

    def _write(self, sound: array):
        if not sound:
            return
        self._between -= len(sound) // 2
        if abs(self._drift) > _TOLERATED * RATE and len(sound) >= 2 * BLOCK:
            if self._drift > 0:                 # too much is waiting: leave a little out
                sound = blend(sound[:2 * _NUDGE], sound[2 * _NUDGE:4 * _NUDGE]) + sound[4 * _NUDGE:]
                self._drift -= _NUDGE
            else:                               # too little: a little twice
                sound = sound[:2 * _NUDGE] + blend(sound[2 * _NUDGE:4 * _NUDGE], sound[:2 * _NUDGE]) + sound[2 * _NUDGE:]
                self._drift += _NUDGE
        self._speaker.write(sound)


class SoundPath(QObject):
    """The player's side of it, on the window's thread."""
    _run = Signal(bool)
    _flush = Signal()
    _gains = Signal(object)
    _tempo = Signal(float)
    _volume = Signal(float)
    _device = Signal()

    def __init__(self, qt, make_speaker, gains, tempo: float, volume: float):
        super().__init__()
        form = qt.QAudioFormat()
        form.setSampleRate(RATE)
        form.setChannelCount(2)
        form.setSampleFormat(qt.QAudioFormat.SampleFormat.Float)
        self.output = qt.QAudioBufferOutput(form, self)     # to be given to Qt's player
        self._thread = QThread(self)
        self._thread.setObjectName('equalizer')
        self._worker = _Worker(make_speaker, gains, tempo, volume)
        self._worker.moveToThread(self._thread)
        queued = Qt.ConnectionType.QueuedConnection
        for signal, slot in ((self._run, self._worker.run), (self._flush, self._worker.flush), (self._tempo, self._worker.set_tempo),
                             (self._gains, self._worker.set_gains), (self._volume, self._worker.set_volume),
                             (self._device, self._worker.new_device), (self.output.audioBufferReceived, self._worker.hear)):
            signal.connect(slot, queued)
        self._thread.finished.connect(self._worker.close, Qt.ConnectionType.DirectConnection)
        self._thread.start(QThread.Priority.HighPriority if sys.platform == 'win32' else QThread.Priority.InheritPriority)
        self.run, self.flush, self.set_gains = self._run.emit, self._flush.emit, self._gains.emit
        self.set_tempo, self.set_volume, self.new_device = self._tempo.emit, self._volume.emit, self._device.emit

        _open.add(self)
        QCoreApplication.instance().aboutToQuit.connect(self.close)

    @Slot()
    def close(self):
        """For good: the player goes, or the app closes. Qt's player must still be there: ``output`` calls it when it is
        destroyed, also long after it was let go (Qt 6.12), and a player that is gone by then crashes the app."""
        _open.discard(self)
        self._thread.quit()
        self._thread.wait(3000)
        if shiboken6.isValid(self.output):
            shiboken6.delete(self.output)


_open: set[SoundPath] = set()


def close_all():
    """The app closes: a thread that still runs would end it with an error."""
    for path in list(_open):
        path.close()


atexit.register(close_all)
