"""The shared player: the right frame after every seek and step, a clean start and end, never a sound device in tests.

The test clips carry their frame number in the picture: eight black or white bars, the bits of the number."""
from __future__ import annotations

import re
import subprocess
import sys

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage

from conftest import NO_WINDOW, ROOT, ffmpeg, make_clip
from core import media, theme
from core.playback import Picture, Player, errands, texts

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
    assert subprocess.run([sys.executable, '-c', code], cwd=ROOT, creationflags=NO_WINDOW).returncode == 0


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
    with qtbot.waitSignal(player.failed, timeout=20000):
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
    done = subprocess.run([sys.executable, '-X', 'faulthandler', '-c', code, str(clip.path)], cwd=ROOT, timeout=60,
                          capture_output=True, text=True, creationflags=NO_WINDOW)
    assert done.returncode == 0, done.stderr
    assert not re.search('Traceback|Error|Fatal|QThread|destroyed', done.stderr), done.stderr     # (Macs without a real screen say more)
