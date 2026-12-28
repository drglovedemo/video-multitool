"""The Player with the animations on: videos that change, the queue, the controls over the picture, and the way to the full screen."""
import pytest
from PySide6.QtCore import Qt

from core import fullscreen, motion, moves
from tools.player.tests.helpers import add, new_page, page, playing, videos  # noqa: F401

pytestmark = pytest.mark.gui


@pytest.fixture
def opened(monkeypatch, page, qtbot, videos):           # noqa: F811
    monkeypatch.setenv(motion.ENV, 'on')
    monkeypatch.setattr(fullscreen, 'IS_MAC', False)
    add(page, qtbot, videos)
    at_rest(page, qtbot)
    return page


def at_rest(page, qtbot):              # noqa: F811
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets and not page.flight.under_way, timeout=8000)


def test_the_next_video_fades_in_and_the_last_one_out_and_no_old_picture_is_kept(opened, qtbot):
    picture = opened.picture
    qtbot.waitUntil(lambda: picture._seen is not None, timeout=5000)
    opened.session.go(1)
    assert picture._leaving is not None                 # on its way out already
    qtbot.waitUntil(lambda: opened.player.frame is not None, timeout=8000)
    qtbot.waitUntil(lambda: motion.at_rest() and picture._in == 1.0, timeout=5000)
    assert picture._leaving is None and picture._kept[0] in (None, opened.player.frame)
    opened.session.clear()
    at_rest(opened, qtbot)
    assert picture._kept == (None, None) and picture._leaving is None and picture._fitted[0] is None      # no video's memory is held


def test_the_queue_glides_into_its_new_order_and_shows_it_at_once(opened, qtbot):
    session, listed = opened.session, opened.queue.list
    entries = list(session.queue.entries)
    session.move([entries[0]], 3)
    assert listed.entries.shown == session.queue.entries != entries and id(listed) in moves._sheets
    at_rest(opened, qtbot)
    session.remove([entries[1]])
    session.remove([entries[2]])
    assert listed.entries.rowCount() == len(session.queue) == 1
    at_rest(opened, qtbot)


def test_to_the_full_screen_and_back_while_it_plays(opened, qtbot):
    opened.session.toggle()
    playing(opened, qtbot)
    for _ in range(2):
        opened.toggle_big()
        big = opened.big
        assert big.isFullScreen() and opened.flight.under_way and not opened.picture.updatesEnabled()
        at_rest(opened, qtbot)
        assert opened.picture.updatesEnabled() and big.screen_.updatesEnabled() and big.bar.isVisible()
        assert big.screen_.covered == big.bar.height()
        qtbot.keyClick(big, Qt.Key.Key_Escape)
        assert opened.big is None and opened.flight.under_way and opened.player.playing
        at_rest(opened, qtbot)
        assert opened.picture.updatesEnabled() and opened.player.playing


def test_esc_on_the_way(opened, qtbot):
    opened.toggle_big()
    qtbot.waitUntil(lambda: opened.flight._part > 0.2, timeout=2000)
    seen = opened.flight.place()
    qtbot.keyClick(opened.big, Qt.Key.Key_Escape)
    assert opened.big is None and opened.flight._from == seen
    at_rest(opened, qtbot)
    assert opened.picture.updatesEnabled()


def test_the_controls_turn_round_on_their_way_out(opened, qtbot):
    opened.toggle_big()
    at_rest(opened, qtbot)
    big = opened.big
    big._slide_bar(False)
    qtbot.waitUntil(lambda: big._part < 0.6, timeout=2000)
    part = big._part
    big.show_bar()
    assert big.bar.isVisible() and big._part == part
    at_rest(opened, qtbot)
    assert big._part == 1.0 and big.bar.y() == big.height() - big.bar.height()


def test_the_page_is_closed_on_the_way(opened, qtbot):
    opened.toggle_big()
    opened.shutdown()
    assert opened.big is None and not opened.flight.under_way and opened.picture.updatesEnabled()


def test_a_pause_never_shows_the_place_where_playing_began(page, qtbot, videos):
    add(page, qtbot, videos[:1])
    page.session.toggle()
    playing(page, qtbot)
    qtbot.waitUntil(lambda: page.player.position > 0.4, timeout=10000)
    told = []
    page.player.state_changed.connect(lambda _on: told.append(page.player.position))
    page.session.toggle()
    assert len(told) == 1 and told[0] > 0.3 and abs(page.player.position - told[0]) < 0.2
