"""The strip of frames: how many fit, what is painted, and how its pictures are loaded and forgotten."""
from __future__ import annotations

import gc
import threading
import weakref

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter

from conftest import ffmpeg, make_clip
from core import media, motion, strip, theme
from core.frames import Picture

pytestmark = pytest.mark.gui
WIDTH = 1240        # a window 1280 wide without its margins


@pytest.fixture(autouse=True)
def loading_ends(qapp):
    yield
    strip.stop_all()
    assert not [thread for thread in threading.enumerate() if thread.name.startswith('frames-')]


@pytest.fixture(scope='module')
def clip(tmp_path_factory):
    """Eight seconds, one colour each."""
    return media.read(make_clip(tmp_path_factory.mktemp('strip') / 'a.mp4', seconds=8, sound=False))


def full(qtbot, frames, count, upright=False):
    frames.want(count, upright)
    parts = [(number + 0.5) / count for number in range(count)]
    qtbot.waitUntil(lambda: all(frames.at(part) for part in parts) and not frames._reel.waiting, timeout=30000)
    return [frames.at(part) for part in parts]


def painted(frames, done, state, width=WIDTH) -> QImage:
    """The strip at (10, 10) on the page's colour."""
    canvas = QImage(width + 20, 100, QImage.Format.Format_RGB32)
    canvas.fill(QColor(theme.PALETTE['ground']))
    painter = QPainter(canvas)
    strip.paint(painter, QRectF(10, 10, width, 74), frames, done=done, state=state)
    painter.end()
    return canvas


def near(colour: QColor, wanted, by=14) -> bool:
    wanted = QColor(wanted)
    return all(abs(a - b) <= by for a, b in zip(colour.getRgb()[:3], wanted.getRgb()[:3]))


def veiled(grey: int) -> QColor:
    veil = QColor(theme.PALETTE['veil'])
    return QColor(*(round(grey * (1 - theme.VEIL) + part * theme.VEIL) for part in veil.getRgb()[:3]))


@pytest.mark.parametrize('width', [700, 1000, WIDTH, 1900, 2520])
@pytest.mark.parametrize('upright', [False, True])
def test_the_row_ends_at_the_margin(width, upright):
    count, wide, high = strip.layout(width, upright)
    assert count * wide + (count - 1) * theme.GAP == pytest.approx(width)
    assert high == pytest.approx(74, abs=8) and high == strip.layout(width, not upright)[2]
    assert wide / high == pytest.approx(9 / 16 if upright else 16 / 9, rel=0.1)


def test_the_approved_window_shows_nine_wide_or_twenty_six_upright_frames():
    assert strip.layout(WIDTH, False) == (9, pytest.approx(132.4, abs=0.1), pytest.approx(74.5, abs=0.1))
    assert strip.layout(WIDTH, True)[0] == 26


def test_every_place_gets_its_own_picture(qtbot, clip):
    frames = strip.Frames.of(clip)
    assert frames.at(0.5) is None
    with qtbot.waitSignal(frames.ready, timeout=30000):
        frames.want(8, False)
    pictures = full(qtbot, frames, 8)
    middle = [colour.pixelColor(colour.width() // 2, 30) for colour, _ in pictures]
    for seen, wanted in zip(middle, ('red', 'lime', 'blue', 'yellow', 'magenta', 'cyan', 'white', 'gray')):
        assert near(seen, wanted), (seen.name(), wanted)
    assert all(grey.isGrayscale() and grey.size() == colour.size() for colour, grey in pictures)
    assert pictures[0][0].height() >= 74


def test_a_clip_is_shared_and_forgotten(qtbot, clip):
    frames = strip.Frames.of(clip)
    assert strip.Frames.of(clip) is frames
    frames.want(24, False)
    gone, reel = weakref.ref(frames), weakref.ref(frames._reel)
    del frames                                      # in the middle of loading: nothing may signal it any more
    gc.collect()
    assert gone() is None
    qtbot.waitUntil(lambda: gc.collect() is not None and reel() is None, timeout=10000)


def test_drop_stops_and_want_goes_on(qtbot, clip):
    frames = strip.Frames.of(clip)
    frames.want(24, False)
    qtbot.waitUntil(lambda: bool(frames._reel.found), timeout=30000)
    frames.drop()
    for thread in [t for t in threading.enumerate() if t.name.startswith('frames-')]:
        thread.join(10)
        assert not thread.is_alive()
    there = dict(frames._reel.found)
    assert 0 < len(there) < 24
    full(qtbot, frames, 24)
    assert all(frames._reel.found[part] is pair for part, pair in there.items())       # none was made twice


def test_old_pictures_stand_in_when_the_window_gets_wider(qtbot, clip):
    frames = strip.Frames.of(clip)
    full(qtbot, frames, 8)
    frames.want(9, False)
    assert all(frames.at((number + 0.5) / 9) for number in range(9))
    full(qtbot, frames, 9)
    qtbot.waitUntil(lambda: len(frames._reel.found) == 9, timeout=5000)     # and leave when the new are there


def test_memory_has_a_limit(qtbot, clip, tmp_path, monkeypatch):
    other = media.read(make_clip(tmp_path / 'b.mp4', seconds=2, sound=False))
    first, second = strip.Frames.of(clip), strip.Frames.of(other)
    full(qtbot, first, 4)
    monkeypatch.setattr(strip, 'MOST_MEMORY', first._reel.bytes * 3 // 2)
    full(qtbot, second, 4)
    assert first.at(0.125) is None and second.at(0.125)
    full(qtbot, first, 4)                           # looked at again: loaded again
    assert second.at(0.125) is None


def test_a_picture_that_cannot_be_read_leaves_its_place_empty(qtbot, clip, monkeypatch):
    def small(_clip, seconds, **_options):
        return None if seconds > 3.5 else Picture(2, 2, b'\xff\x00\x00' * 4)
    monkeypatch.setattr(strip.pictures, 'small', small)
    frames = strip.Frames.of(clip)
    frames.want(9, False)
    qtbot.waitUntil(lambda: len(frames._reel.found) == 4 and not strip._queue._threads, timeout=10000)
    row = painted(frames, 1, 'done')
    assert near(row.pixelColor(76, 47), 'red')
    assert near(row.pixelColor(10 + WIDTH - 60, 47), theme.PALETTE['raised'], by=1)


def test_a_file_with_only_sound(qtbot, tmp_path):
    ffmpeg('-f', 'lavfi', '-i', 'sine=d=1', tmp_path / 'a.m4a')
    frames = strip.Frames.of(media.read(tmp_path / 'a.m4a'))
    painted(frames, 0, 'waiting')
    assert frames.at(0.5) is None and not strip._queue._threads


@pytest.mark.parametrize('mode', ['dark', 'light'])
def test_the_painted_row(qtbot, clip, monkeypatch, mode):
    for role, colour in theme.PALETTES[mode].items():
        monkeypatch.setitem(theme.PALETTE, role, colour)
    frames = strip.Frames.of(clip)
    count, wide, high = strip.layout(WIDTH, False)
    pictures = full(qtbot, frames, count)
    colours = [colour.pixelColor(20, 20) for colour, _ in pictures]
    greys = [grey.pixelColor(20, 20).red() for _, grey in pictures]

    def x(number, share):
        return round(10 + number * (wide + theme.GAP) + wide * share)

    row = painted(frames, 4.5 / count, 'working')
    for number in range(count):
        for share in (0.2, 0.8):
            lit = number + share < 4.5
            assert near(row.pixelColor(x(number, share), 47), colours[number] if lit else veiled(greys[number])), number
    assert near(row.pixelColor(x(1, 1) + 3, 47), theme.PALETTE['ground'], by=1)          # the gap
    above = [row.pixelColor(x(number, 0.5), 8) for number in range(count)]              # just outside the frame
    assert near(above[4], theme.PALETTE['live'], by=2)
    assert all(near(colour, theme.PALETTE['ground'], by=1) for number, colour in enumerate(above) if number != 4)

    broken = painted(frames, 4.5 / count, 'failed')
    assert near(broken.pixelColor(x(4, 0.5), 8), theme.PALETTE['warning'], by=2)
    for state, done in (('waiting', 0.7), ('done', 0.2)):       # the state says it all
        row = painted(frames, done, state)
        assert near(row.pixelColor(x(8, 0.5), 47), colours[8] if state == 'done' else veiled(greys[8]))
        assert near(row.pixelColor(x(0, 0.5), 47), colours[0] if state == 'done' else veiled(greys[0]))
        assert all(near(row.pixelColor(x(number, 0.5), 8), theme.PALETTE['ground'], by=1) for number in range(count))


def test_a_picture_fills_its_place_and_keeps_its_shape(qapp):
    """A square picture in a wide place: its top and bottom are cut off."""
    picture = QImage(100, 100, QImage.Format.Format_RGB32)
    picture.fill(QColor('blue'))
    painter = QPainter(picture)
    painter.fillRect(0, 30, 100, 40, QColor('red'))
    painter.end()
    canvas = QImage(220, 120, QImage.Format.Format_RGB32)
    canvas.fill(QColor('black'))
    painter = QPainter(canvas)
    strip.draw_frame(painter, picture, QRectF(10, 10, 200, 100))
    painter.end()
    assert canvas.pixelColor(110, 60).name() == '#ff0000' and canvas.pixelColor(110, 13).name() == '#0000ff'
    assert canvas.pixelColor(110, 17).name() == '#0000ff' and canvas.pixelColor(110, 24).name() == '#ff0000'  # 20 % off
    assert canvas.pixelColor(5, 60).name() == '#000000'


def test_a_new_picture_fades_in_over_what_stood_there(qtbot, clip, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    frames, seen, count = strip.Frames.of(clip), [], [4]
    rested = lambda: motion.at_rest() and not (frames._reel.waiting or strip._queue._threads or frames._reel.unseen)    # noqa: E731
    frames.ready.connect(lambda: seen.append([frames.look((number + 0.5) / count[0]) for number in range(count[0])]))
    frames.want(4, False)
    qtbot.waitUntil(rested, timeout=30000)
    came = [shown[2].opacity for shown in seen if shown[2] is not None]
    assert came == sorted(came) and any(0 < part < 1 for part in came) and came[-1] == 1.0
    assert all(shown.opacity == 1 and shown.under is None for shown in seen[-1]) and not frames._came
    old = seen[-1][0].pair
    seen.clear()
    count[0] = 5
    frames.want(5, False)                                       # a wider window: over the picture that stands in
    qtbot.waitUntil(rested, timeout=30000)
    assert any(shown[0] is not None and shown[0].under is not None and shown[0].opacity < 1 for shown in seen)
    assert frames.look(0.1).pair is not old and not frames._came
    assert strip.Frames.look(frames, 0.1).under is None


@pytest.mark.parametrize('moves', ['on', 'off'])
def test_a_picture_nobody_was_told_of_yet_is_not_seen_in_full(qtbot, clip, monkeypatch, moves):
    """Painted just then it would flash: all of it at once, gone again, and then it would fade in. Without movements it is simply there."""
    monkeypatch.setenv(motion.ENV, moves)
    frames = strip.Frames.of(clip)
    frames.want(4, False)
    qtbot.waitUntil(lambda: motion.at_rest() and not frames._reel.waiting and not strip._queue._threads and not frames._reel.unseen, timeout=30000)
    old, picture = frames.look(0.125), QImage(16, 9, QImage.Format.Format_RGB32)
    picture.fill(QColor(200, 0, 0))
    strip._queue._keep(frames._reel, 0.125, 4, frames._reel.cancel, picture)        # as the background thread does it
    shown = frames.look(0.125)                                                      # its news still waits in the window's thread
    assert shown.pair[0] is picture
    assert (shown.opacity, shown.under) == ((0.0, old.pair) if moves == 'on' else (1.0, None))
    with qtbot.waitSignal(frames.ready, timeout=5000):
        pass
    shown = frames.look(0.125)
    assert not frames._reel.unseen and (shown.under is old.pair if moves == 'on' else shown.opacity == 1)
    qtbot.waitUntil(motion.at_rest, timeout=5000)
    assert frames.look(0.125) == strip.Shown(shown.pair)


def test_half_way_a_picture_is_half_there(qapp):
    red, blue, target = (QImage(16, 9, QImage.Format.Format_RGB32) for _ in range(3))
    red.fill(QColor(200, 0, 0))
    blue.fill(QColor(0, 0, 200))
    painter = QPainter(target)
    strip.draw_shown(painter, QRectF(target.rect()), strip.Shown((red, red), 0.5, (blue, blue)))
    painter.end()
    assert abs(target.pixelColor(8, 4).red() - 100) <= 2 and abs(target.pixelColor(8, 4).blue() - 100) <= 2
