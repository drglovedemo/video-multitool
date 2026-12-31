"""The shared player: the right frame after every seek and step, a clean start and end, never a sound device in tests.

The test clips carry their frame number in the picture: eight black or white bars, the bits of the number."""
from __future__ import annotations

import math
import os
import re
import sys
import threading
import time
from array import array

import pytest
from PySide6.QtCore import QObject, QRectF
from PySide6.QtGui import QColor, QImage

from conftest import ROOT, ffmpeg, make_clip
from core import hidden, media, theme
from core.playback import Picture, Player, card, equalizer, errands, limiter, shrink, sound, stretch, surface, texts

pytestmark = pytest.mark.gui
BARS = r"geq=lum='if(mod(floor(N/pow(2,floor(X/20))),2),235,16)':cb=128:cr=128"
VARYING = r",select='lt(n\,10)+not(mod(n\,7))+not(mod(n\,45))'"
KEPT = [n for n in range(120) if n < 10 or n % 7 == 0 or n % 45 == 0]


def numbered(path, *, rate='30', seconds=4, filters='', extra=()):
    ffmpeg('-f', 'lavfi', '-i', f'color=black:s=160x90:r={rate}:d={seconds},format=yuv420p,{BARS}{filters}',
           '-f', 'lavfi', '-i', f'sine=d={seconds}', '-c:v', 'libx264', '-preset', 'ultrafast', '-bf', '2', '-g', '40',
           *extra, path)
    return media.read(path)


@pytest.fixture(scope='module')
def clip(tmp_path_factory):
    return numbered(tmp_path_factory.mktemp('play') / 'a.mp4')


@pytest.fixture
def player(qapp):
    made = Player()
    yield made
    made.close()
    errands.close()


@pytest.fixture
def picture(player, qtbot):
    made = Picture(player)
    qtbot.addWidget(made)
    made.resize(320, 180)
    made.show()
    return made


def number(image: QImage) -> int:
    return sum(1 << bit for bit in range(8)
               if image.pixelColor(int(image.width() / 8 * (bit + 0.5)), image.height() // 2).lightness() > 128)


def opened(player, qtbot, clip):
    with qtbot.waitSignal(player.opened, timeout=20000):
        player.open(clip)
    settled(player, qtbot)


def settled(player, qtbot):
    qtbot.waitUntil(lambda: not player.busy, timeout=20000)


def test_qts_player_is_loaded_with_the_first_clip_only():
    code = 'import sys, core.playback; sys.exit("PySide6.QtMultimedia" in sys.modules)'
    assert hidden.run([sys.executable, '-c', code], cwd=ROOT).returncode == 0


@pytest.mark.parametrize('name, rate', [('a.mp4', '30'), ('b.mkv', '30000/1001'), ('c.ts', '25')])
def test_seeks_and_steps_land_on_the_right_frame(player, picture, qtbot, tmp_path, name, rate):
    clip = numbered(tmp_path / name, rate=rate, seconds=3)
    fps, start = float(clip.video.fps), clip.video.start
    opened(player, qtbot, clip)
    assert number(picture.shown()) == 0
    for wanted in (39, 5, 40, 41, 70, 0):
        for inside in (0.05, 0.9):              # right after the frame begins, and just before the next one
            player.seek(start + (wanted + inside) / fps)
            settled(player, qtbot)
            assert number(picture.shown()) == wanted
    player.seek(start + 38.5 / fps)
    now = 38
    for steps in (1, 1, 1, 1, -1, -1, -1, 5, -5, -60, 1):
        now = max(0, now + steps)
        player.step(steps)
        settled(player, qtbot)
        assert number(picture.shown()) == now
        assert player.position == pytest.approx(start + now / fps, abs=0.002)


def test_steps_in_a_row_are_all_counted(player, picture, qtbot, clip):
    opened(player, qtbot, clip)
    for _ in range(7):
        player.step(1)
    settled(player, qtbot)
    assert number(picture.shown()) == 7


def test_a_varying_frame_rate(player, picture, qtbot, tmp_path):
    clip = numbered(tmp_path / 'phone.mp4', filters=VARYING, extra=('-fps_mode', 'vfr'))
    opened(player, qtbot, clip)
    player.seek(1.4)                            # 42 is shown from 1.4 on, 45 from 1.5
    settled(player, qtbot)
    at = KEPT.index(42)
    assert number(picture.shown()) == 42
    for steps in (1, 1, -1, -1, -1, 3, -12, 2):
        at += steps
        player.step(steps)
        settled(player, qtbot)
        assert number(picture.shown()) == KEPT[at]
    player.step(1)                              # quickly one after the other, while the times are still being read
    player.step(1)
    settled(player, qtbot)
    assert number(picture.shown()) == KEPT[at + 2]


def test_while_dragging_only_the_newest_position_is_asked_for(player, picture, qtbot, clip):
    opened(player, qtbot, clip)
    asked = []
    send = player._send
    player._send = lambda: (asked.append(player._target), send())
    moves = []
    player.moved.connect(moves.append)
    for wanted in range(100):
        player.seek((wanted + 0.5) / 30)
    assert len(moves) == 100 and player.position == pytest.approx(99.5 / 30)
    settled(player, qtbot)
    assert len(asked) == 2 and number(picture.shown()) == 99


def test_playing_to_the_end_and_again(player, picture, qtbot, clip):
    opened(player, qtbot, clip)
    player.seek(3.5)
    states, moves = [], []
    player.state_changed.connect(states.append)
    player.moved.connect(moves.append)
    with qtbot.waitSignal(player.ended, timeout=20000):
        player.play()
        assert player.playing
    assert states == [True, False] and not player.playing
    assert len(moves) > 5 and moves == sorted(moves) and moves[-1] == player.position == player.seconds
    assert number(picture.shown()) >= 117       # the last picture stays
    player.step(-1)
    settled(player, qtbot)
    assert number(picture.shown()) == 118
    player.seek(player.seconds)
    player.play()                               # from the start
    qtbot.waitUntil(lambda: 0.2 < player.position < 2, timeout=20000)
    player.pause()
    assert abs(number(picture.shown()) / 30 - player.position) < 0.04       # paused where the picture is
    before = number(picture.shown())
    player.step(1)
    settled(player, qtbot)
    assert number(picture.shown()) == before + 1


def test_play_asked_for_before_the_file_is_open(player, qtbot, clip):
    player.open(clip)
    player.seek(1.0)
    player.toggle()
    qtbot.waitUntil(lambda: player.position > 1.2, timeout=20000)
    player.toggle()
    assert not player.playing and player.position < 3


def test_no_sound_device_is_opened(player, qtbot, clip):
    assert clip.audio
    opened(player, qtbot, clip)
    player.set_volume(0.5)
    player.set_muted(True)
    player.set_rate(2.0)
    assert player._audio is None and player._media.audioOutput() is None
    assert player._media.playbackRate() == 2.0


def test_an_exact_frame_comes_from_ffmpeg_and_leaves_with_the_next_seek(player, picture, qtbot, clip):
    opened(player, qtbot, clip)
    player.seek(2.01, exact=True)
    settled(player, qtbot)
    assert player.still is not None and number(player.still) == number(picture.shown()) == 60
    player.seek(1.0)                            # the border of two frames: Qt alone finds the right one of them
    settled(player, qtbot)
    assert player.still is None and number(picture.shown()) == 30


def test_a_file_that_is_gone(player, qtbot, tmp_path):
    clip = media.read(make_clip(tmp_path / 'a.mp4', seconds=1))
    clip.path.unlink()
    with qtbot.waitSignal(player.failed, timeout=20000) as said:
        player.open(clip)
    assert said.args == [texts.GONE.format(name='a.mp4')]
    settled(player, qtbot)
    player.seek(0.5)
    player.play()
    player.step(1)
    settled(player, qtbot)
    assert not player.playing


def test_what_qt_cannot_play_is_still_shown_picture_by_picture(player, picture, qtbot, clip):
    opened(player, qtbot, clip)
    said = []
    player.failed.connect(said.append)
    problem = type(player._media).Error.FormatError
    player._media.errorOccurred.emit(problem, 'unsupported')
    player._media.errorOccurred.emit(problem, 'unsupported')
    qtbot.waitUntil(lambda: bool(said), timeout=5000)
    player.seek(2.01)
    settled(player, qtbot)
    assert number(picture.shown()) == 60
    player.step(1)
    settled(player, qtbot)
    assert number(picture.shown()) == 61
    player.play()
    assert not player.playing and said == [texts.CANNOT_PLAY.format(name='a.mp4')]


def test_a_kind_qt_cannot_decode_is_noticed(player, qtbot, clip):
    """Qt gives no error then: it only runs through the file without one picture."""
    player.open(clip)
    player._sink.videoFrameChanged.disconnect(player._arrived)
    with qtbot.waitSignal(player.failed, timeout=60000):            # it takes 5 to 16 s on a busy computer
        pass
    settled(player, qtbot)
    assert player.still is not None and number(player.still) == 0


def test_only_sound(player, qtbot, tmp_path):
    ffmpeg('-f', 'lavfi', '-i', 'sine=d=2', tmp_path / 'a.m4a')
    failures = []
    player.failed.connect(failures.append)
    opened(player, qtbot, media.read(tmp_path / 'a.m4a'))
    player.seek(1.0)
    player.step(1)
    player.play()
    qtbot.waitUntil(lambda: player.position > 1.2, timeout=20000)
    assert not failures


def test_opened_and_closed_quickly(player, picture, qtbot, clip, tmp_path):
    other = media.read(make_clip(tmp_path / 'b.mkv', seconds=2))
    for turn in range(12):
        player.open(other if turn % 2 else clip)
        player.seek(turn % 3 / 2)
        if turn % 3 == 0:
            player.play()
        if turn % 4 == 0:
            qtbot.wait(20)
        player.close()
    assert picture.shown() is None and player.position == player.seconds == 0 and not player.playing
    opened(player, qtbot, other)
    player.open(clip)                           # without closing the other
    player.seek(1.51)
    settled(player, qtbot)
    assert number(picture.shown()) == 45


def test_a_player_deleted_while_busy(qtbot, clip):
    """No answer may reach it: that would end the whole app."""
    for _ in range(4):
        player = Player()
        player.open(clip)
        player.seek(2, exact=True)
        qtbot.wait(120)                         # ffmpeg is at work
        player.play()
        player.deleteLater()
        del player
        qtbot.wait(50)


def test_the_picture_is_fitted_and_turned(player, picture, qtbot, clip, tmp_path):
    ffmpeg('-display_rotation', '90', '-i', clip.path, '-c', 'copy', tmp_path / 'turned.mp4')
    opened(player, qtbot, clip)
    assert picture.place() == QRectF(0, 0, 320, 180)
    player.seek(1.01)                           # 30 = bars 2 to 5 are white
    settled(player, qtbot)
    straight = picture.grab().toImage()
    opened(player, qtbot, media.read(tmp_path / 'turned.mp4'))
    player.seek(1.01)
    settled(player, qtbot)
    turned, ground = picture.grab().toImage(), QColor(theme.PALETTE['ground'])
    assert picture.place().width() == pytest.approx(101.25) and picture.place().height() == 180
    assert turned.pixelColor(20, 90).name() == turned.pixelColor(300, 90).name() == ground.name()
    for bar in range(8):                        # a quarter turn to the left: the first bar is at the bottom
        lit = straight.pixelColor(20 + bar * 40, 90).lightness() > 128
        assert lit == (1 <= bar <= 4)
        assert (turned.pixelColor(160, round(180 - (bar + 0.5) * 22.5)).lightness() > 128) == lit


def test_a_still_lies_on_top_until_playback_moves_on(player, picture, qtbot, clip):
    opened(player, qtbot, clip)
    blue = QImage(16, 9, QImage.Format.Format_RGB32)
    blue.fill(QColor('blue'))
    picture.show_still(blue)
    assert picture.grab().toImage().pixelColor(160, 90).name() == '#0000ff'
    player.seek(1.01)
    settled(player, qtbot)
    assert number(picture.shown()) == 30


def test_nothing_plays_on_a_hidden_page(player, picture, qtbot, clip):
    opened(player, qtbot, clip)
    player.play()
    picture.hide()
    assert not player.playing


def test_the_app_ends_while_playing(clip):
    code = '''
import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from core import media, strip
from core.playback import Picture, Player
app = QApplication([])
clip = media.read(sys.argv[1])
player = Player()
picture = Picture(player)
picture.show()
frames = strip.Frames.of(clip)
frames.want(20, False)
player.opened.connect(player.play)
player.moved.connect(lambda at: at > 0.2 and app.quit())
player.open(clip)
QTimer.singleShot(20000, lambda: app.exit(5))
sys.exit(app.exec())
'''
    done = hidden.run([sys.executable, '-X', 'faulthandler', '-c', code, str(clip.path)], cwd=ROOT, timeout=60,
                      capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert not re.search('Traceback|Error|Fatal|QThread|destroyed', done.stderr), done.stderr     # (Macs without a real screen say more)


# ---------- the equalizer: measured in the samples it hands to the speaker, never played ----------

RATE = sound.RATE


def tone(hertz, seconds, loud=0.2):
    return array('f', [value for n in range(round(RATE * seconds)) for value in (loud * math.sin(2 * math.pi * hertz * n / RATE),) * 2])


def level(samples, hertz, begin=0.3) -> float:
    """How loud this tone is on the left, in dB."""
    left = samples[2 * round(begin * RATE)::2].tolist()
    turn = 2 * math.pi * hertz / RATE
    parts = [math.sumprod(left, [wave(turn * n) for n in range(len(left))]) for wave in (math.sin, math.cos)]
    return 20 * math.log10(2 * math.hypot(*parts) / len(left) + 1e-9)


def loudness(samples, hertz, begin=0.3) -> float:
    """Like ``level``, but measured in pieces of a tenth of a second. The player may leave out or repeat 10 ms to keep sound and
    picture together (a slow computer needs it): that moves the wave of a low tone, and ``level`` takes the wave as unbroken."""
    step = 2 * round(RATE / 10)
    pieces = [samples[at:at + step] for at in range(2 * round(begin * RATE), len(samples) - step + 1, step)]
    return 10 * math.log10(sum(10 ** (level(piece, hertz, 0) / 10) for piece in pieces) / len(pieces))


class Recorder:
    """Takes the place of the speaker: keeps the samples, and "plays" them by the clock."""

    def __init__(self):
        self.pieces, self.volume, self.closed, self.ends = [], None, False, 0.0

    @property
    def queued(self):
        return max(0, round((self.ends - time.perf_counter()) * RATE))

    def write(self, samples):
        now = max(self.ends, time.perf_counter())
        self.pieces.append((now, samples))
        self.ends = now + len(samples) / 2 / RATE

    def silence(self):
        now, self.ends = time.perf_counter(), 0.0
        self.pieces = [(at, samples[:max(0, round((now - at) * RATE)) * 2]) for at, samples in self.pieces if at < now]

    def set_volume(self, volume):
        self.volume = volume

    def close(self):
        self.closed = True

    @property
    def heard(self):
        return sum((samples for _at, samples in self.pieces), array('f'))

    def first_loud(self):
        """The moment something was first heard."""
        return next(at + next(n for n, value in enumerate(samples) if abs(value) > 0.02) / 2 / RATE
                    for at, samples in self.pieces if samples and max(samples) > 0.02)


@pytest.fixture
def speakers(player):
    made = []
    player.make_speaker = lambda: made.append(Recorder()) or made[-1]
    return made


@pytest.mark.parametrize('band', [2, 5, 8])
@pytest.mark.parametrize('gain', [-12, 9])
def test_a_band_changes_its_own_part_of_the_sound(band, gain):
    gains = [0] * 10
    gains[band] = gain
    changed = {}
    for hertz in (60, 125, 1000, 8000):
        sounding = equalizer.Equalizer(RATE, gains).process(tone(hertz, 1))
        changed[hertz] = level(sounding, hertz) - level(tone(hertz, 1), hertz)
    lowered = equalizer.lowered(max(0, gain), 1.0)      # at full volume there is little room: a louder band lowers all the others
    mine = equalizer.BANDS[band]
    assert changed[mine] + lowered == pytest.approx(gain, abs=0.5)
    far = 8000 if mine <= 1000 else 125
    assert changed[far] + lowered == pytest.approx(0, abs=0.6)


def test_a_flat_equalizer_leaves_the_sound_as_it_is_only_later():
    before = tone(440, 0.5)
    after = equalizer.Equalizer(RATE, [0] * 10).process(before)
    assert len(after) > len(before) * 0.85
    assert max(abs(a - b) for a, b in zip(after, before)) < 1e-4


def test_the_size_of_the_pieces_makes_no_difference_and_left_and_right_stay_apart():
    left = tone(300, 0.5)
    for n in range(1, len(left), 2):
        left[n] = 0.0
    gains = [6, -3, 0, 5, 0, 0, 2, 0, 0, -6]
    whole, pieces = equalizer.Equalizer(RATE, gains), equalizer.Equalizer(RATE, gains)
    once = whole.process(left)
    many = sum((pieces.process(left[n:n + 1234]) for n in range(0, len(left), 1234)), array('f'))
    assert once == many and whole.inside == pieces.inside == len(left) // 2 - len(once) // 2
    assert max(map(abs, once[1::2])) < 1e-4 < max(once[::2])


def test_nothing_gets_too_loud_and_a_change_does_not_click():
    loud = equalizer.Equalizer(RATE, [12] * 10)
    assert max(map(abs, loud.process(tone(1000, 0.5, loud=1.0)))) <= limiter.CEILING + 1e-6
    changing = equalizer.Equalizer(RATE, [0] * 10)
    first = changing.process(tone(200, 0.5))
    changing.set_gains([12] * 10)
    after = first + changing.process(tone(200, 0.5))
    left = after[::2]
    assert max(abs(a - b) for a, b in zip(left, left[1:])) < 0.02       # as steep as the tone itself gets
    assert equalizer.clean([99, float('nan'), 'x', -99]) == (12, 0, 0, -12, 0, 0, 0, 0, 0, 0)


@pytest.mark.parametrize('tempo', [0.5, 1.5, 2])
def test_faster_sound_keeps_its_pitch(tempo):
    made = stretch.Stretch(RATE, tempo).process(tone(440, 2))
    left = made[::2]
    seconds = len(left) / RATE
    assert seconds == pytest.approx(2 / tempo, abs=0.12)
    assert sum(a < 0 <= b for a, b in zip(left, left[1:])) / seconds == pytest.approx(440, abs=4)
    assert max(abs(a - b) for a, b in zip(left, left[1:])) < 0.02


@pytest.fixture(scope='module')
def two_tones(tmp_path_factory):
    path = tmp_path_factory.mktemp('tones') / 'a.mkv'
    ffmpeg('-f', 'lavfi', '-i', 'color=gray:s=160x90:r=30:d=6', '-f', 'lavfi', '-i',
           'aevalsrc=0.2*sin(2*PI*125*t)+0.2*sin(2*PI*4000*t):d=6:s=44100', '-c:v', 'libx264', '-preset', 'ultrafast',
           '-c:a', 'flac', path)
    return media.read(path)


@pytest.mark.parametrize('drifted', [False, True], ids=['', 'corrected'])
@pytest.mark.parametrize('rate', [1.0, 2.0])
def test_the_player_sends_the_sound_through_the_equalizer(player, qtbot, two_tones, speakers, rate, drifted, monkeypatch):
    write, corrections = sound._Worker._write, []

    def drift_once(worker, samples):            # as on a slow computer: too much is waiting, 10 ms are left out
        if drifted and not corrections and worker._next > rate and len(samples) >= 2 * equalizer.BLOCK:
            worker._drift = 2 * sound._TOLERATED * RATE
            corrections.append(1)
        write(worker, samples)
    monkeypatch.setattr(sound._Worker, '_write', drift_once)
    player.set_equalizer([0, 0, 12, 0, 0, 0, 0, -12, 0, 0])
    player.set_rate(rate)
    player.set_volume(0.5)
    opened(player, qtbot, two_tones)
    assert not speakers                         # nothing sounds before somebody presses play
    player.play()
    qtbot.waitUntil(lambda: player.position > 1.5 * rate, timeout=20000)
    player.pause()
    speaker, = speakers
    qtbot.wait(50)
    heard = speaker.heard
    assert loudness(heard, 125, 0.5) - loudness(heard, 4000, 0.5) == pytest.approx(24, abs=2)
    assert speaker.volume == 1 and len(corrections) == drifted          # the equalizer applies the volume: it has to know the room
    length = len(heard)
    qtbot.wait(200)
    assert len(speaker.heard) == length         # silent while paused
    player.set_muted(True)
    qtbot.waitUntil(lambda: speaker.volume == 0, timeout=5000)


def test_without_a_change_qt_plays_the_sound_itself(player, qtbot, two_tones, speakers):
    player.set_equalizer([0] * 10)
    opened(player, qtbot, two_tones)
    player.play()
    qtbot.waitUntil(lambda: player.position > 0.3, timeout=20000)
    assert not player._by_path and not speakers
    player.set_equalizer([3] * 10)              # while it plays
    qtbot.waitUntil(lambda: bool(speakers and speakers[0].pieces), timeout=20000)
    at = player.position
    player.set_equalizer(None)
    assert not player._by_path
    qtbot.waitUntil(lambda: player.position > at + 0.3, timeout=20000)
    player.pause()


def test_with_the_equalizer_picture_and_sound_stay_together(player, picture, qtbot, tmp_path, speakers):
    """From second 1 on the picture is white and a tone sounds: both must be there at the same moment."""
    ffmpeg('-f', 'lavfi', '-i', "color=black:s=160x90:r=30:d=3,geq=lum='if(gte(T,1),235,16)':cb=128:cr=128", '-f', 'lavfi',
           '-i', "aevalsrc='if(gte(t,1),0.5*sin(2*PI*1000*t),0)':d=3:s=48000", '-c:v', 'libx264', '-preset', 'ultrafast',
           '-c:a', 'flac', tmp_path / 'a.mkv')
    player.set_equalizer([0, 0, 0, 0, 0, 3, 0, 0, 0, 0])
    opened(player, qtbot, media.read(tmp_path / 'a.mkv'))
    seen = []

    def look():
        if picture.shown() is not None and number(picture.shown()):
            seen.append((time.perf_counter(), player.position))
    player.picture_changed.connect(look)
    with qtbot.waitSignal(player.ended, timeout=20000):
        player.play()
    assert abs(seen[0][0] - speakers[0].first_loud()) < 0.08
    assert seen[0][1] == pytest.approx(1, abs=0.12)
    assert player.position == player.seconds


def test_pausing_with_the_equalizer_on_goes_on_where_it_was_seen(player, picture, qtbot, clip, speakers):
    player.set_equalizer([5] * 10)
    opened(player, qtbot, clip)
    player.play()
    qtbot.waitUntil(lambda: player.position > 1, timeout=20000)
    player.pause()
    settled(player, qtbot)
    stopped = player.position
    assert abs(number(picture.shown()) / 30 - stopped) < 0.04
    player.play()
    assert player.position == pytest.approx(stopped, abs=0.05)
    player.seek(0.5)
    qtbot.waitUntil(lambda: player.position > 0.7, timeout=20000)
    assert player.position < 1.5
    player.step(1)
    settled(player, qtbot)
    assert abs(number(picture.shown()) / 30 - player.position) < 0.04


# ---------- sound tracks and subtitles ----------

@pytest.fixture(scope='module')
def film(tmp_path_factory):
    """Two sound tracks (440 and 2000 Hz) and two subtitles."""
    folder = tmp_path_factory.mktemp('film')
    (folder / 'a.srt').write_text('1\n00:00:00,500 --> 00:00:01,500\n<i>Hello</i> there\nsecond line\n', 'utf-8')
    (folder / 'b.srt').write_text('1\n00:00:00,200 --> 00:00:03,500\nHola señor\n', 'utf-8')
    ffmpeg('-f', 'lavfi', '-i', 'color=gray:s=160x90:r=30:d=4', '-f', 'lavfi', '-i', 'sine=440:d=4', '-f', 'lavfi', '-i', 'sine=2000:d=4',
           '-i', folder / 'a.srt', '-i', folder / 'b.srt', *(part for n in range(5) for part in ('-map', n)), '-c:v', 'libx264',
           '-preset', 'ultrafast', '-c:a', 'flac', '-c:s:0', 'srt', '-c:s:1', 'ass', '-metadata:s:a:0', 'language=eng',
           '-metadata:s:a:1', 'language=spa', folder / 'film.mkv')
    return media.read(folder / 'film.mkv')


def test_the_other_sound_track(player, qtbot, film, speakers):
    player.set_equalizer([1] * 10)              # so that the test can hear it
    opened(player, qtbot, film)
    assert player.sound_track == 0
    player.set_sound_track(1)
    settled(player, qtbot)
    assert player.sound_track == 1 and not player.playing
    player.play()
    qtbot.waitUntil(lambda: player.position > 1, timeout=20000)
    player.pause()
    heard = speakers[0].heard
    assert level(heard, 2000) > level(heard, 440) + 40
    player.set_sound_track(7)
    assert player.sound_track == 1


def test_subtitles_are_shown_at_their_time_without_their_markup(player, picture, qtbot, film):
    said = []
    player.subtitle_changed.connect(said.append)
    with qtbot.waitSignal(player.opened, timeout=20000):
        player.open(film)
        player.set_subtitle_track(0)            # while it is still being opened
    settled(player, qtbot)
    plain = picture.grab().toImage()
    player.play()
    qtbot.waitUntil(lambda: bool(player.subtitle), timeout=20000)
    assert player.subtitle == 'Hello there\nsecond line' and 0.4 < player.position < 0.9
    shown = picture.grab().toImage()
    assert any(shown.pixelColor(x, y).lightness() > 200 for x in range(100, 220) for y in range(120, 178))
    assert not any(plain.pixelColor(x, y).lightness() > 200 for x in range(100, 220) for y in range(120, 178))
    qtbot.waitUntil(lambda: not player.subtitle, timeout=20000)
    player.set_subtitle_track(1)
    qtbot.waitUntil(lambda: player.subtitle == 'Hola señor', timeout=20000)
    player.set_subtitle_track(None)
    assert player.subtitle == '' and player.subtitle_track is None
    player.close()
    assert said[-1] == ''


def test_a_player_with_the_equalizer_on_ends_cleanly(qtbot, clip):
    for _ in range(3):
        player = Player()
        speaker = Recorder()
        player.make_speaker = lambda speaker=speaker: speaker
        player.set_equalizer([4] * 10)
        player.open(clip)
        player.play()
        qtbot.waitUntil(lambda: bool(speaker.pieces), timeout=20000)
        player.deleteLater()
        del player
        qtbot.waitUntil(lambda: speaker.closed, timeout=5000)


# ---------- several pictures, and the graphics card's one ----------

def test_a_picture_that_does_not_pause(player, qtbot, clip):
    small = Picture(player, pauses=False)
    qtbot.addWidget(small)
    small.show()
    opened(player, qtbot, clip)
    player.play()
    small.hide()
    assert player.playing


def test_a_large_video_goes_to_the_graphics_card_only_while_it_plays(player, qtbot, clip, monkeypatch):
    monkeypatch.setattr(surface, 'LARGE', 100)
    fast = Picture(player, fast=True)
    qtbot.addWidget(fast)
    fast.resize(320, 180)
    fast.show()
    opened(player, qtbot, clip)
    player.seek(1.01)
    settled(player, qtbot)
    assert fast._surface is None and number(fast.shown()) == 30
    player.play()
    qtbot.waitUntil(lambda: fast._surface is not None and fast._surface.frames > 5, timeout=20000)
    assert fast._surface.shown and fast._surface._widget.geometry().size() == fast.size()
    player.pause()
    assert not fast._surface.shown
    at = number(fast.shown())
    player.step(1)
    settled(player, qtbot)
    assert not fast._surface.shown and number(fast.shown()) == at + 1


@pytest.mark.parametrize('used', ('on', 'switched off'))
def test_the_equalizers_way_ends_before_the_player_does(qtbot, clip, used):
    """What takes the sound from Qt's player calls that player when it goes, even if it was let go long before: were the
    player gone by then, the app would crash, now or at any later moment."""
    owner = QObject()
    player, gone = Player(owner), []
    player.make_speaker = Recorder
    player.open(clip)
    qtbot.waitUntil(lambda: player._loaded, timeout=10000)
    player.set_equalizer([4] * 10)
    player._path.output.destroyed.connect(lambda: gone.append('way'))
    player._media.destroyed.connect(lambda: gone.append('player'))
    if used == 'switched off':
        player.set_equalizer(None)
    player.close()
    owner.deleteLater()
    qtbot.waitUntil(lambda: 'player' in gone, timeout=5000)
    assert gone == ['way', 'player']


def test_a_closed_way_can_be_closed_again(qtbot, clip):
    player = Player()
    player.make_speaker = Recorder
    player.open(clip)
    player.set_equalizer([4] * 10)
    path = player._path
    path.close()
    path.close()
    assert path not in sound._open
    player.close()


def test_a_seek_qt_does_not_answer_shows_its_picture_soon(player, qtbot, clip, monkeypatch):
    """With some graphics cards Qt leaves a seek without an answer now and then."""
    opened(player, qtbot, clip)
    seen = player.frame
    monkeypatch.setattr(player, '_media', Deaf(player._media))
    player.seek(1.0)
    qtbot.waitUntil(lambda: not player.busy, timeout=10000)
    assert player._sent == pytest.approx(1.0, abs=0.05)                 # before Qt's time to answer was over
    assert player.still is not None and player.frame is seen
    first = player.still
    qtbot.waitUntil(lambda: player._sent is None, timeout=5000)         # it is given up: the picture stays, and is not drawn again
    qtbot.wait(300)
    assert player.still is first and not player.busy
    monkeypatch.undo()
    player.seek(0.2)
    assert player.busy
    qtbot.waitUntil(lambda: not player.busy, timeout=10000)
    assert player.still is None and player.frame is not seen            # Qt answers again


def test_an_answer_that_comes_after_all_ends_the_drawing(player, qtbot, clip, monkeypatch):
    opened(player, qtbot, clip)
    ended = []

    def takes_long(*_args, cancel, **_options):
        while not cancel.cancelled:
            time.sleep(0.01)
        ended.append(True)
        cancel.check()                          # stops here, as the real one does
    monkeypatch.setattr('core.frames.still', takes_long)
    media_of_qt = player._media
    player._media = Deaf(media_of_qt)
    player.seek(1.0)
    qtbot.waitUntil(lambda: player._meanwhile, timeout=10000)
    player._media = media_of_qt
    media_of_qt.setPosition(player._to_qt(player._sent))
    qtbot.waitUntil(lambda: player._sent is None, timeout=10000)
    assert not player.busy and player.still is None and player._shows(1.0)
    qtbot.waitUntil(lambda: bool(ended), timeout=5000)


def test_the_first_picture_does_not_wait_for_qt_either(player, qtbot, clip, monkeypatch):
    monkeypatch.setattr(player, '_arrived', lambda _frame: None)
    failed = []
    player.failed.connect(failed.append)
    player.open(clip)
    qtbot.waitUntil(lambda: player._sent is not None, timeout=10000)
    qtbot.waitUntil(lambda: player.still is not None, timeout=10000)
    assert player._sent is not None and not failed                      # Qt keeps its time to answer
    qtbot.waitUntil(lambda: bool(failed), timeout=10000)                # it never did: ffmpeg can, Qt cannot


def test_a_late_answer_beside_the_frame_does_not_replace_the_right_picture(player, qtbot, clip):
    opened(player, qtbot, clip)
    beside = player.frame                                               # the first one
    player._media.blockSignals(True)
    player.seek(1.0)
    player._sink.blockSignals(True)
    qtbot.waitUntil(lambda: player._drawn, timeout=10000)
    player._sent = 1.0
    right = player.still
    player._arrived(beside)
    assert player.still is right and not player.busy
    player._sink.blockSignals(False)
    player._media.blockSignals(False)


def test_a_tv_recording_shows_moving_pictures_from_its_start(player, picture, qtbot, tmp_path):
    """Sent to its first frame, Qt had no picture before the next key frame: here after more than three seconds."""
    clip = numbered(tmp_path / 'a.ts', extra=('-g', '100'))
    opened(player, qtbot, clip)
    assert number(picture.shown()) == 0
    seen = []
    player.picture_changed.connect(lambda: player.frame is not None and seen.append(number(picture.shown())))
    player.play()
    qtbot.waitUntil(lambda: player.position > 2.5, timeout=20000)
    player.pause()
    assert len({frame for frame in seen if 0 < frame < 80}) > 10


LARGE = {'plain': ('-pix_fmt', 'yuv420p'), 'full range': ('-vf', 'scale=out_range=full,format=yuv420p', '-color_range', 'pc'),
         'ten bits': ('-pix_fmt', 'yuv420p10le'), 'turned': ('-pix_fmt', 'yuv420p')}


@pytest.fixture(params=LARGE)
def large(request, tmp_path):
    """Nine bars of different colours, in 4K."""
    path = tmp_path / 'large.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'smptehdbars=s=3840x2160:r=5:d=1', *LARGE[request.param], '-c:v', 'libx264', '-preset', 'ultrafast', path)
    if request.param == 'turned':
        ffmpeg('-display_rotation', '90', '-i', path, '-c', 'copy', tmp_path / 'turned.mp4')
        path = tmp_path / 'turned.mp4'
    return media.read(path)


def test_a_large_picture_made_small_keeps_its_colours(player, picture, qtbot, large, tmp_path):
    opened(player, qtbot, large)
    slow, wide, high = player.frame.toImage(), large.video.width / 4, large.video.height / 4
    if slow.isNull():                           # without the graphics card Qt cannot show ten bits: the same picture in eight
        ffmpeg('-i', large.path, '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-preset', 'ultrafast', tmp_path / 'eight.mp4')
        opened(player, qtbot, media.read(tmp_path / 'eight.mp4'))
        slow = player.frame.toImage()
        opened(player, qtbot, large)
    quick = shrink.small(player.frame, wide, high)
    assert (quick.width(), quick.height()) == (wide, high)
    assert (slow.width(), slow.height()) == (large.video.width, large.video.height)
    compared = 0
    for x in range(8, quick.width() - 8, 16):
        for y in range(8, quick.height() - 8, 16):
            around = [slow.pixelColor(4 * x + right, 4 * y + down).getRgb() for right in (-24, 0, 24) for down in (-24, 0, 24)]
            if len(set(around)) == 1:                                   # not at the edge of a bar
                compared += 1
                assert max(abs(one - other) for one, other in zip(quick.pixelColor(x, y).getRgb(), around[0])) <= 2
    assert compared > 200
    picture.repaint()
    assert picture._fitted[3].width() < 400
    assert picture.shown() is None or picture.shown().width() == large.video.width               # handed out whole
    player.close()
    assert picture._fitted[0] is None                                   # it would hold the memory of the whole video


def test_what_cannot_be_made_small_is_shown_the_slow_way(player, picture, qtbot, clip, tmp_path, monkeypatch):
    opened(player, qtbot, clip)
    assert shrink.small(player.frame, 80, 45) is None                   # quick enough as it is
    ffmpeg('-f', 'lavfi', '-i', 'color=red:s=3840x2160:r=5:d=1', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', tmp_path / 'red.mp4')
    monkeypatch.setattr(shrink, '_mine', threading.local())
    monkeypatch.setattr(shrink, 'libraries', lambda _name: [])
    shrink._library.cache_clear()
    opened(player, qtbot, media.read(tmp_path / 'red.mp4'))
    assert shrink.small(player.frame, 320, 180) is None
    colour = picture.grab().toImage().pixelColor(160, 90)
    assert colour.red() > 200 and colour.green() < 40
    shrink._library.cache_clear()


@pytest.mark.skipif(os.name != 'nt', reason='Windows only')
@pytest.mark.parametrize('allowed', [True, False])
def test_the_graphics_driver_is_kept_ready_once(qtbot, monkeypatch, allowed):
    asked = []
    monkeypatch.setattr(card, '_asked', False)
    monkeypatch.setattr(card, '_open', lambda: asked.append(threading.current_thread()))
    monkeypatch.setenv('QT_FFMPEG_DECODING_HW_DEVICE_TYPES', 'd3d11va' if allowed else ',')
    card.keep_ready()
    card.keep_ready()                                                   # once is enough
    qtbot.waitUntil(lambda: len(asked) == allowed, timeout=5000)
    assert threading.main_thread() not in asked                         # the window does not wait for it


def test_a_computer_without_a_graphics_card_plays_too(monkeypatch):
    def missing(_name):
        raise OSError
    monkeypatch.setattr(card.ctypes, 'WinDLL', missing, raising=False)
    kept = list(card._kept)
    card._open()
    assert card._kept == kept


class Deaf:
    """Qt's player, but seeks do not reach it."""

    def __init__(self, media):
        self._media = media

    def __getattr__(self, name):
        return getattr(self._media, name)

    def setPosition(self, _position):       # noqa: N802 (Qt's name)
        pass
