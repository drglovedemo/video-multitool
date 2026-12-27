"""The full screen and the small window. On the platform without a screen: what the system does with them is not seen here."""
import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import QApplication

from core import motion
from tools.player import windows
from tools.player.tests.helpers import add, new_page, page, playing, ready, stay, videos  # noqa: F401

pytestmark = pytest.mark.gui


@pytest.fixture
def opened(page, qtbot, videos):            # noqa: F811
    add(page, qtbot, videos[2:])
    return page


def test_full_screen_shows_the_same_player_and_esc_leaves_it(opened, qtbot):
    opened.session.toggle()
    playing(opened, qtbot)
    qtbot.keyClick(opened, Qt.Key.Key_F)
    big = opened.big
    qtbot.waitUntil(big.isActiveWindow, timeout=5000)
    assert big.isFullScreen() and big.screen_.player is opened.player and opened.player.playing
    qtbot.keyClick(big, Qt.Key.Key_Space)
    assert not opened.player.playing
    qtbot.keyClick(big, Qt.Key.Key_Escape)
    assert opened.big is None


def test_a_double_click_goes_to_full_screen_and_back_without_stopping(opened, qtbot):
    opened.session.toggle()
    playing(opened, qtbot)
    for _ in range(2):
        screen = opened.big.screen_ if opened.big else opened.picture
        qtbot.mouseClick(screen, Qt.MouseButton.LeftButton)
        qtbot.mouseDClick(screen, Qt.MouseButton.LeftButton)
        assert opened.player.playing
    assert opened.big is None


def test_the_bar_goes_while_it_plays_and_comes_back(opened, qtbot, monkeypatch):
    monkeypatch.setattr(windows, 'HIDES_AFTER', 200)
    opened.toggle_big()
    big = opened.big
    stay(qtbot, 500)
    assert big.bar.isVisible() and big.screen_.covered == big.bar.height()          # paused: it stays
    opened.session.toggle()
    qtbot.waitUntil(lambda: not big.bar.isVisible(), timeout=5000)
    assert big.cursor().shape() == Qt.CursorShape.BlankCursor and big.screen_.covered == 0
    qtbot.mouseMove(big.screen_)
    qtbot.waitUntil(big.bar.isVisible, timeout=5000)
    opened.session.pause()
    assert big.bar.isVisible()


def test_the_small_window_stays_on_top_and_plays_on_when_another_page_is_opened(opened, qtbot):
    opened.session.toggle()
    playing(opened, qtbot)
    qtbot.keyClick(opened, Qt.Key.Key_I)
    small = opened.small
    assert small.windowFlags() & Qt.WindowType.WindowStaysOnTopHint and small.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert small.width() / small.height() == pytest.approx(16 / 9, abs=0.02)        # the video's shape
    assert opened.place.currentWidget() is opened.elsewhere
    opened.hide()
    opened.hidden()                                     # as the window says it
    assert opened.player.playing
    small.shut.click()                                  # nobody sees it any more
    assert opened.small is None and not opened.player.playing


def test_back_from_the_small_window(opened, qtbot):
    asked = []
    opened.ctx.bus.show_tool.connect(asked.append)
    opened.toggle_small()
    opened.session.toggle()
    playing(opened, qtbot)
    opened.small.to_app.click()
    assert asked == ['player'] and opened.small is None and opened.player.playing
    assert opened.place.currentWidget() is opened.picture


def test_the_small_window_remembers_its_place(opened, qtbot):
    opened.toggle_small()
    opened.small.setGeometry(100, 60, 320, 180)
    opened.small.close()
    assert opened.ctx.settings.section('player')['small'] == [100, 60, 320, 180]
    opened.toggle_small()
    assert opened.small.geometry() == QRect(100, 60, 320, 180)


@pytest.mark.parametrize('place', [[], [5000, 5000, 480, 270], [0, 0, 10, 10], ['a', 0, 480, 270], None])
def test_a_place_that_is_on_no_screen_is_not_used(place):
    found = windows.fitting(place, [QRect(0, 0, 1920, 1040)])
    assert QRect(0, 0, 1920, 1040).contains(found) and found.size() == windows.USUAL


def test_closing_the_app_closes_both_windows_and_stops(opened, qtbot):
    opened.toggle_small()
    opened.session.toggle()
    playing(opened, qtbot)
    small = opened.small
    opened.shutdown()
    assert not small.isVisible() and opened.small is None and not opened.player.playing and opened.player.clip is None
    opened.shutdown()                                   # twice does no harm


def test_nothing_opens_without_a_file(page):            # noqa: F811
    page.toggle_big()
    page.toggle_small()
    assert page.big is None and page.small is None


@pytest.mark.parametrize('kind', ['big', 'small'])
def test_tab_brings_the_controls_back_and_they_go_again(opened, qtbot, monkeypatch, kind):
    monkeypatch.setattr(windows, 'HIDES_AFTER', 200)
    opened.session.toggle()
    playing(opened, qtbot)
    opened.toggle_big() if kind == 'big' else opened.toggle_small()
    view = getattr(opened, kind)
    view.activateWindow()
    qtbot.waitUntil(view.isActiveWindow, timeout=5000)      # only then a control in it really has the focus
    view.show_bar()
    qtbot.waitUntil(lambda: not view.bar.isVisible(), timeout=5000)
    for _ in range(2):
        qtbot.keyClick(view, Qt.Key.Key_Tab)
        assert view.bar.isVisible() and view.bar.isAncestorOf(QApplication.focusWidget())
        assert motion.enabled() or view.screen_.covered == view.bar.height()
        qtbot.waitUntil(lambda: view.screen_.covered == view.bar.height(), timeout=1000)        # (with motion once it has slid in)
        assert view.cursor().shape() != Qt.CursorShape.BlankCursor
        view._hides.timeout.emit()              # the first time already, not after the focus has gone through all its controls
        assert motion.enabled() or not view.bar.isVisible()
        qtbot.waitUntil(motion.at_rest, timeout=1000)           # (with motion it slides out first)
        assert not view.bar.isVisible() and view.screen_.covered == 0 and view.cursor().shape() == Qt.CursorShape.BlankCursor
        assert QApplication.focusWidget() is view
