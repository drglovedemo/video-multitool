"""Videos that play while the page around them moves: their pictures are made on another thread (core/playback/ahead.py), look like the ones
of the page itself, and go into the picture of the page (core/live.py)."""
from __future__ import annotations

import ctypes
import threading
import time

import pytest
import shiboken6
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage
from PySide6.QtMultimedia import QVideoFrame, QVideoFrameFormat
from PySide6.QtWidgets import QVBoxLayout, QWidget

from conftest import ffmpeg
from core import live, media, motion, moves
from core.playback import Ahead, Picture, Player, errands, shrink
from core.playback import ahead as ahead_module

pytestmark = pytest.mark.gui


@pytest.fixture(scope='module')
def clip(tmp_path_factory):
    """Colour bars in HD's colours; its frames differ."""
    path = tmp_path_factory.mktemp('ahead') / 'bars.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'smptehdbars=s=1280x720:r=30:d=6', '-vf', 'scale=out_color_matrix=bt709,format=yuv420p', '-colorspace', 'bt709',
           '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:v', 'libx264', '-preset', 'ultrafast', path)
    return media.read(path)


@pytest.fixture
def player(qapp, qtbot, clip):
    made = Player()
    with qtbot.waitSignal(made.opened, timeout=20000):
        made.open(clip)
    qtbot.waitUntil(lambda: not made.busy and made.frame is not None, timeout=20000)
    yield made
    made.close()
    errands.close()


@pytest.fixture
def page(player, qtbot):
    """A page with the picture a little below its upper edge."""
    page = QWidget()
    page.picture = Picture(player)
    layout = QVBoxLayout(page)
    layout.setContentsMargins(10, 40, 10, 10)
    layout.addWidget(page.picture)
    qtbot.addWidget(page)
    page.resize(500, 340)
    page.show()
    return page


def different(one: QImage, other: QImage) -> int:
    """The largest difference of a colour, away from the edges between two."""
    assert one.size() == other.size()
    found = 0
    for x in range(12, one.width() - 12, 9):
        for y in range(12, one.height() - 12, 9):
            around = {one.pixelColor(x + dx, y + dy).rgb() for dx in (-6, 0, 6) for dy in (-6, 0, 6)}
            if len(around) == 1:
                found = max(found, *(abs(a - b) for a, b in zip(one.pixelColor(x, y).getRgb(), other.pixelColor(x, y).getRgb())))
    return found


def test_its_colours_are_those_of_the_page(player):
    picture = shrink.coloured(player.frame, QSize(640, 360))
    qts = player.frame.toImage().scaled(640, 360, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    assert picture.size() == QSize(640, 360) and different(qts, picture) <= 4
    assert shrink.coloured(player.frame, QSize(4000, 4000)).size() == QSize(1280, 720)       # never larger than it is


class _Guarded:
    """libswscale, painting into memory of its own that is watched: what comes after the picture must stay as it was."""
    ROOM = 4096

    def __init__(self, library, height):
        self.library, self.height, self.past = library, height, []

    def __getattr__(self, name):
        return getattr(self.library, name)

    def sws_scale(self, context, planes, lengths, first, lines, goal, goal_lengths):
        size = goal_lengths[0] * self.height
        memory = (ctypes.c_ubyte * (size + self.ROOM))()
        ctypes.memset(memory, 0xAA, len(memory))
        made = self.library.sws_scale(context, planes, lengths, first, lines, type(goal)(ctypes.addressof(memory)), goal_lengths)
        self.past.append(len(bytes(memory[size:]).rstrip(b'\xaa')))
        ctypes.memmove(goal[0], memory, size)
        return made


@pytest.mark.parametrize('stored', ['Format_YUV420P', 'Format_NV12', 'Format_YUV420P10', 'Format_P010'])
def test_nothing_is_written_behind_the_picture(qapp, monkeypatch, stored):
    """libswscale paints up to 14 pixels more than a line is wide when the picture is not made smaller: that ended the program."""
    library = shrink._library()
    for width in (*range(176, 210, 2), 360, 426, 568, 854):
        kind = QVideoFrameFormat(QSize(width, 48), getattr(QVideoFrameFormat.PixelFormat, stored))
        frame = QVideoFrame(kind)
        assert frame.map(QVideoFrame.MapMode.WriteOnly)
        for plane in range(frame.planeCount()):
            ctypes.memset(int(shiboken6.VoidPtr(frame.bits(plane))), 100, frame.mappedBytes(plane))
        frame.unmap()
        for goal in (QSize(width, 48), QSize(width - 30, 40)):
            watched = _Guarded(library, goal.height())
            with monkeypatch.context() as change:
                change.setattr(shrink, '_library', lambda: watched)
                picture = shrink.coloured(frame, goal)
            assert picture.size() == goal and watched.past == [0], (width, goal.width())
            assert picture.pixelColor(goal.width() - 1, goal.height() - 1) == picture.pixelColor(0, 0)      # all of it is there


def test_each_new_frame_comes_from_the_other_thread(player, qtbot, monkeypatch):
    where, real = [], shrink.coloured
    monkeypatch.setattr(shrink, 'coloured', lambda *given: (where.append(threading.current_thread()), real(*given))[1])
    ahead = Ahead(player, QSize(320, 320))
    first = ahead.picture()
    assert first.size() == QSize(320, 180) and where == [threading.main_thread()]
    assert ahead.picture() is first                             # the same frame: nothing to do
    player.play()
    qtbot.waitUntil(lambda: ahead.picture() is not first, timeout=5000)
    qtbot.waitUntil(lambda: ahead.picture() is not None and len(where) > 5, timeout=5000)
    assert threading.main_thread() not in where[1:]
    thread = ahead._thread
    ahead.end()
    thread.join(5)
    assert not thread.is_alive() and ahead._made is None and ahead._asked is None and ahead._next is None     # no frame is held


def test_qt_makes_no_picture_on_the_other_thread(player, qtbot, monkeypatch):
    """A turned video: only Qt can draw it, and that is for the window's thread alone. It keeps its first picture."""
    asked, by_qt = [], []
    monkeypatch.setattr(shrink, 'coloured', lambda *_given: asked.append(threading.current_thread()))
    monkeypatch.setattr(shrink, 'small', lambda *_given: by_qt.append(threading.current_thread()))
    ahead = Ahead(player, QSize(320, 320))
    first = ahead.picture()
    assert first.size() == QSize(1280, 720) and by_qt == [threading.main_thread()]
    player.play()
    qtbot.waitUntil(lambda: ahead.picture() is not None and len(asked) > 3, timeout=5000)
    assert ahead.picture() is first and len(by_qt) == 1 and threading.main_thread() not in asked[1:]
    ahead.end()


def test_it_rests_as_long_as_a_slow_picture_took(player, qtbot, monkeypatch):
    times, real = [], shrink.coloured

    def slow(*given):
        start = time.perf_counter()
        time.sleep(0.08)
        made = real(*given)
        times.append((start, time.perf_counter()))
        return made
    ahead = Ahead(player, QSize(320, 320))
    ahead.picture()
    monkeypatch.setattr(shrink, 'coloured', slow)
    player.play()
    qtbot.waitUntil(lambda: ahead.picture() is not None and len(times) >= 4, timeout=5000)
    ahead.end()
    assert all(after[0] - before[1] >= 0.9 * (before[1] - before[0]) for before, after in zip(times, times[1:]))


def test_what_plays_goes_on_in_the_picture_of_the_page(page, player, qtbot):
    assert live.Playing(page).videos == []                      # it stands: it is in the page's own picture
    player.play()
    playing = live.Playing(page)
    try:
        assert playing.videos == [page.picture] and page.picture.lent is not None
        look = page.grab().toImage()
        plain = QImage(look)
        plain.fill(Qt.GlobalColor.magenta)
        assert playing.into(plain) in (True, False)
        place = page.picture.geometry()
        assert different(look.copy(place), plain.copy(place)) <= 4
        assert plain.pixelColor(place.left() - 3, place.center().y()) == Qt.GlobalColor.magenta        # and only there
        qtbot.waitUntil(lambda: playing.into(plain), timeout=5000)      # a new one came
    finally:
        playing.end()
    assert page.picture.lent is None and playing.videos == []


def test_a_page_that_is_gone_meanwhile(page, player, qtbot):
    player.play()
    playing = live.Playing(page)
    page.layout().removeWidget(page.picture)
    import shiboken6
    shiboken6.delete(page.picture)
    playing.end()


def test_a_video_that_leaves_the_page_while_it_moves(page, player, qtbot, monkeypatch):
    """The second change comes while the first one is still on its way, and has no video any more."""
    monkeypatch.setenv(motion.ENV, 'on')
    player.play()
    qtbot.waitUntil(lambda: player.playing and player.frame is not None, timeout=5000)
    with moves.change(page, lambda: moves.parts(page), films=True):
        page.layout().setContentsMargins(60, 10, 60, 90)
    sheet = moves._sheets[id(page)]
    qtbot.waitUntil(lambda: not sheet.fresh, timeout=5000)
    assert sheet.new_films and not sheet.over
    with moves.change(page, lambda: moves.parts(page), films=True):
        page.picture.hide()
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)
    assert sheet.over and not sheet.new_films and page.picture.lent is None


def test_a_picture_that_cannot_be_made_does_not_stop_the_ones_after_it(player, qtbot, monkeypatch):
    said, asked, real = [], [], Ahead._of
    monkeypatch.setattr(ahead_module.applog, 'write', said.append)

    def of(self, frame, **how):
        asked.append(1)
        if len(asked) in (2, 3):
            raise ValueError('made up')
        return real(self, frame, **how)
    monkeypatch.setattr(Ahead, '_of', of)
    ahead = Ahead(player, QSize(320, 180))
    first = ahead.picture()
    player.play()
    qtbot.waitUntil(lambda: ahead.picture() is not first, timeout=10000)
    ahead.end()
    player.pause()
    assert len(asked) >= 4 and len(said) == 1 and 'made up' in said[0]
