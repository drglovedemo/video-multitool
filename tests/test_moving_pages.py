"""Every page of the app with the animations on: files come, change places and go, pages are changed meanwhile. The other tests run
without animations, and a fault that only a movement brings out (a crash, a picture left lying over a page) would not be seen there."""
from __future__ import annotations

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget

from app.window import MainWindow
from conftest import make_clip
from core import motion, moves, strip
from tests.pages import each
from tests.test_page_change import answered

pytestmark = pytest.mark.gui
WITH_FILES = {'convert': 'many', 'join': 'many', 'player': 'many', 'trim': 'one', 'gifs': 'one', 'adjust': 'one'}


@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    yield window
    for page in window.tool_widgets.values():
        page.can_close = lambda: True
    window.close()


def still(qtbot, window):
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=8000)
    left = [child for child in window.findChildren(QWidget)
            if isinstance(child, (moves._Sheet, moves._Ghost)) and child.isVisible()]
    assert left == []


def test_each_page_comes_and_goes(window, qtbot):
    for key in [*window.tool_widgets, 'settings', next(iter(window.tool_widgets))]:
        window.show_tool(key)
        QTest.qWait(25)                         # the next one is asked for before this one has arrived
    still(qtbot, window)


def alike(one, other) -> bool:
    """The same but for a rounding: a picture that is painted a little larger or smaller has other in-between colours at its edges."""
    assert one.size() == other.size()
    far = sum(max(abs(a - b) for a, b in zip(one.pixelColor(x, y).getRgb(), other.pixelColor(x, y).getRgb())) > 3
              for x in range(0, one.width(), 3) for y in range(0, one.height(), 3))
    return far <= one.width() * one.height() / 9 * 0.0005


@pytest.mark.parametrize('key', each(*WITH_FILES))
def test_files_come_and_go_while_it_moves(window, qtbot, tmp_path, key):
    window.show_tool(key)
    page = window.tool_widgets[key]
    clips = [make_clip(tmp_path / f'{number}.mp4') for number in range(3)]
    for part in ([clips[:2], clips[2:]] if WITH_FILES[key] == 'many' else [clips[:1], clips[1:2]]):
        page.accept_files(part)
        QTest.qWait(60)
    still(qtbot, window)
    window.show_tool('settings')
    QTest.qWait(30)
    window.show_tool(key)
    window.toggle_drawer()
    QTest.qWait(40)
    window.toggle_drawer()
    still(qtbot, window)


@pytest.mark.parametrize('key', [*each('convert', 'images', 'player', 'trim'), 'settings'])
def test_activitys_first_picture_is_the_page_before_and_its_last_one_the_page_after(window, qtbot, tmp_path, key):
    window.show_tool(key)
    if key in ('player', 'trim'):
        window.tool_widgets[key].accept_files([make_clip(tmp_path / 'a.mp4')])
        qtbot.waitUntil(lambda: window.tool_widgets[key].player.frame is not None, timeout=20000)
        page, quiet = window.tool_widgets[key], 0
        while quiet < 10:                       # the small pictures are asked for only a moment after the video is there
            QTest.qWait(50)
            quiet = 0 if page.player.busy or strip._queue._threads or window.jobs.active() else quiet + 1
    elif key == 'settings':                     # what the first opening asks for is there: words that come later belong to no movement
        qtbot.waitUntil(lambda: answered(window.settings_page), timeout=20000)
    still(qtbot, window)
    for _ in ('opens', 'closes'):
        was = moves.picture_of(window.middle)
        window.toggle_drawer()
        qtbot.waitUntil(lambda: not moves._sheets[id(window.middle)].fresh, timeout=5000)
        sheet = moves._sheets[id(window.middle)]
        motion.stop(sheet, 'change')
        sheet._part = 0.0
        assert alike(sheet._as_seen(), was)
        sheet._part = 1.0
        ends = sheet._as_seen()
        sheet.hide()
        image = moves.picture_of(window.middle)
        assert alike(ends, image)
        sheet.end()
        still(qtbot, window)
