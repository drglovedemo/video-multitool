"""One page goes over straight into the next: at no moment is there an empty page between them. In the dark that is a black flash, and pages
are changed all the time. The same for one video after another."""
from __future__ import annotations

import gc
import weakref

import pytest
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractScrollArea

from app.settings.advanced import texts as advanced_texts
from app.window import MainWindow
from core import live, motion, moves, theme
from core.playback import picture as pictures
from tests.pages import using

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    window = MainWindow()
    window.resize(1000, 640)
    qtbot.addWidget(window)
    window.show()
    yield window
    for page in window.tool_widgets.values():
        page.can_close = lambda: True
    window.close()


def at_rest(qtbot):
    QTest.qWait(20)
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=8000)


def answered(page) -> bool:
    return page.files.created_count.text() != '' and page.advanced.programs_summary.text() not in ('', advanced_texts.CHECKING)


def seen(window) -> bytes:
    """The place of the pages as it looks now: every fifth pixel, its colours."""
    image = window.page_area.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
    whole = image.scaled(image.width() // 5, image.height() // 5, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.FastTransformation)
    line = whole.width() * 3
    return b''.join(bytes(whole.constScanLine(y))[:line] for y in range(whole.height()))


def on_the_way(window):
    """What is seen from the click to the end of the movement."""
    yield seen(window)                                      # at once, before anything has moved
    sheet = moves._sheets[id(window.page_area)]
    sheet.go()
    move = motion.running(sheet, 'change')
    for part in (0, 0.05, 0.2, 0.5, 0.8):
        move.setCurrentTime(move.duration() * part)
        yield seen(window)


def outside(picture: bytes, *ends: bytes) -> int:
    """How many colours are darker or lighter than in all of ``ends``."""
    return sum(not min(of) - 3 <= now <= max(of) + 3 for now, *of in zip(picture, *ends))


@pytest.mark.parametrize('mode', ['dark', 'light'])
def test_no_moment_is_emptier_than_the_page_before_and_the_page_after(window, qtbot, app_look, mode):
    theme.apply(mode)
    names = [*window.tool_widgets, 'settings']
    window.show_tool(names[0])
    for name in names:                                      # (a page that is opened first may still find its contents)
        window.show_tool(name)
        at_rest(qtbot)
    for old, new in zip([names[-1], *names], names):
        before = seen(window)                               # (as it is now: who came with the keys sees a ring that was not there at first)
        window.show_tool(new)
        moving = list(on_the_way(window))
        at_rest(qtbot)
        after = seen(window)
        for number, picture in enumerate(moving):
            assert outside(picture, before, after) <= len(picture) * 0.001, f'{old} to {new}, picture {number}'


@using('convert', 'trim')
def test_pages_changed_quickly_go_on_from_what_is_seen(window, qtbot):
    looks = {}
    for name in ('convert', 'settings', 'trim'):
        window.show_tool(name)
        at_rest(qtbot)
        if name == 'settings':                              # its first answers come once it has come in
            qtbot.waitUntil(lambda: answered(window.settings_page), timeout=8000)
        looks[name] = seen(window)
    window.show_tool('convert')
    on = on_the_way(window)
    half = [next(on) for _ in range(4)][-1]
    window.show_tool('settings')                            # before the first one has arrived
    assert outside(seen(window), half) <= len(half) * 0.001
    for picture in on_the_way(window):
        assert outside(picture, half, looks['settings']) <= len(half) * 0.001
    assert window.stack.currentWidget() is window.settings_page and window.settings_page.isVisible()
    at_rest(qtbot)
    assert outside(seen(window), looks['settings']) == 0


@using('convert', 'library')
def test_the_mark_and_the_page_start_together(window, qtbot):
    window.show_tool('convert')
    at_rest(qtbot)
    start = window.tabs.mark()
    window.show_tool('library')
    assert window.tabs.mark() == start and motion.running(window.tabs, 'mark') is None      # it waits for the page
    sheet = moves._sheets[id(window.page_area)]
    qtbot.waitUntil(lambda: motion.running(window.tabs, 'mark') is not None, timeout=2000)
    assert motion.running(sheet, 'change') is not None
    at_rest(qtbot)
    assert not window.tabs.mark_moves()


def test_with_animations_off_the_page_is_there_at_once(window, qtbot, monkeypatch):
    at_rest(qtbot)
    monkeypatch.setenv(motion.ENV, 'off')
    window.show_tool('settings')
    assert not moves._sheets and window.settings_page.isVisible()


@using('convert')
def test_scrolling_the_new_page_is_seen_at_once(window, qtbot):
    window.show_tool('convert')
    at_rest(qtbot)
    window.settings_page.overview.box.setText('a')          # most settings under each other: a page to scroll
    window.show_tool('settings')
    moves._sheets[id(window.page_area)].go()
    bar = next(area.verticalScrollBar() for area in window.settings_page.findChildren(QAbstractScrollArea)
               if area.isVisible() and area.verticalScrollBar().maximum() > 0)
    bar.setValue(60)
    assert not moves._sheets                                # no picture of the page as it was lies over it


@using('convert', 'library', 'trim')
def test_nothing_of_the_movements_is_kept(window, qtbot, monkeypatch):
    """Each has pictures as large as the window: neither quick changes nor closing the window half-way may leave one behind."""
    made, begin = weakref.WeakSet(), moves._Sheet.__init__

    def init(sheet, *args, **named):
        begin(sheet, *args, **named)
        made.add(sheet)
    monkeypatch.setattr(moves._Sheet, '__init__', init)
    for wait in (0, 0, 20, 60, 0, 120, 200):
        for name in ('trim', 'settings', 'convert'):
            window.show_tool(name)
            areas = [sheet.area for sheet in moves._sheets.values()]
            assert areas.count(window.page_area) == 1 and set(areas) <= {window.page_area, window.bottom_bar}
            QTest.qWait(wait)
    window.show_tool('library')
    assert moves._sheets and len(made)
    for page in window.tool_widgets.values():
        page.can_close = lambda: True
    window.close()
    assert not moves._sheets
    qtbot.waitUntil(lambda: not gc.collect() and not len(made), timeout=5000)


@using('convert', 'player')
def test_a_video_the_graphics_card_draws_is_in_the_picture_of_the_page_that_goes(window, qtbot, monkeypatch):
    """It is in no picture of the window by itself, so there would be a hole in the old page."""
    asked = []

    class Playing(live.Playing):
        def __init__(self, area):
            asked.append(('in it', window.stack.currentWidget()))
            super().__init__(area)

        def end(self):
            asked.append(('over', window.stack.currentWidget()))
            super().end()
    window.show_tool('player')
    at_rest(qtbot)
    monkeypatch.setattr(moves.live, 'Playing', Playing)
    window.show_tool('convert')
    assert asked == [('in it', window.tool_widgets['player']), ('over', window.tool_widgets['convert'])]
    at_rest(qtbot)


# ----- one video after another -----
class Engine(pictures.Player):
    """A player that shows what it is given."""

    def opens(self, clip, still):
        self.clip, self.still = clip, still
        self.picture_changed.emit()


def shape(width, height):
    video = type('Video', (), {'width': width, 'height': height})
    return type('Clip', (), {'video': video})()


def plain(grey: int) -> QImage:
    image = QImage(160, 90, QImage.Format.Format_RGB32)
    image.fill(QColor(grey, grey, grey))
    return image


@pytest.fixture
def shown(qtbot, monkeypatch, app_look):
    monkeypatch.setenv(motion.ENV, 'on')
    theme.apply('dark')
    player = Engine()
    widget = pictures.Picture(player)
    widget.resize(320, 180)
    qtbot.addWidget(widget)
    widget.show()
    player.opens(shape(160, 90), plain(180))
    at_rest(qtbot)
    widget.repaint()
    yield widget
    player.opens(None, None)


def grey(widget, x: int = 160) -> int:
    return widget.grab().toImage().pixelColor(x, 90).red()


def test_the_last_picture_stays_until_the_next_video_has_one(shown, qtbot):
    player = shown.player
    player.follows = True
    player.opens(None, None)
    assert grey(shown) == 180
    QTest.qWait(120)                                        # it takes a while to open
    assert grey(shown) == 180
    player.opens(shape(90, 90), None)
    assert grey(shown) == 180
    player.opens(player.clip, plain(140))                   # its first picture, of another shape
    sides = []
    for part in (0, 0.3, 0.6, 0.9):
        move = motion.running(shown, 'comes')
        move.setCurrentTime(move.duration() * part)
        assert 139 <= grey(shown) <= 181
        sides.append(grey(shown, 20))
    assert sides == sorted(sides, reverse=True) and sides[0] > 170      # beside the new one, the old one goes
    at_rest(qtbot)
    assert grey(shown) == 140 and shown._leaving is None
    assert grey(shown, 20) == QColor(theme.PALETTE['ground']).red()


def test_when_no_picture_follows_the_last_one_fades_out(shown, qtbot):
    shown._stays.setInterval(50)
    shown.player.follows = True
    shown.player.opens(None, None)
    assert motion.running(shown, 'leaves') is None
    qtbot.waitUntil(lambda: motion.running(shown, 'leaves') is not None, timeout=3000)
    at_rest(qtbot)
    assert shown._leaving is None and grey(shown) == QColor(theme.PALETTE['ground']).red()


def test_a_video_taken_off_the_page_goes_at_once(shown, qtbot):
    shown.player.follows = False
    shown.player.opens(None, None)
    assert motion.running(shown, 'leaves') is not None and not shown._stays.isActive()
    at_rest(qtbot)
    assert shown._leaving is None


def test_the_last_picture_of_a_large_video_is_what_the_card_showed(shown, monkeypatch):
    """What was painted here is from before it began to play."""
    class Frame:
        def toImage(self):          # noqa: N802 (Qt's name)
            return plain(90)

    class Surface:
        shown = True

        def last(self):
            return Frame(), QRectF(0, 0, 320, 180)

        def hide(self):
            self.shown = False
    monkeypatch.setattr(pictures.shrink, 'small', lambda *_: None)
    monkeypatch.setattr(shown, '_surface', Surface())
    shown.player.follows = True
    shown.player.opens(None, None)
    assert grey(shown) == 90 and not shown._surface.shown
