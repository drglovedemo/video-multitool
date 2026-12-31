"""The list: the line above it, following what plays, the buttons on a row, compact rows, and the search."""
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor

from core import motion, theme
from core.widgets import shortcut_text
from conftest import ffmpeg
from tools.player import logic, rows, texts
from tools.player.listhead import said

from .helpers import add, new_page, page, playing, ready, videos  # noqa: F401

pytestmark = pytest.mark.gui


@pytest.fixture
def song(tmp_path):
    ffmpeg('-f', 'lavfi', '-i', 'sine=440:d=3', '-metadata', 'title=Canción de cuna', '-metadata', 'artist=The Tides', '-c:a', 'libmp3lame', tmp_path / '01.mp3')
    return tmp_path / '01.mp3'


@pytest.fixture
def many(page, tmp_path, monkeypatch):            # noqa: F811
    """A hundred files that are never read, the first one open."""
    monkeypatch.setattr(page.session, 'look_at', lambda _entry: None)
    monkeypatch.setattr(page.session, '_measure', lambda: None)
    monkeypatch.setattr(page.session.loader, 'open', lambda _entry: None)
    page.session.queue.add([tmp_path / f'{number:03d}.mp4' for number in range(100)])
    for entry in page.session.queue.entries:
        entry.seconds = 60.0
    page.session._new_queue()
    page.session.open(page.session.queue.entries[0])
    return page


# ----- the line above -----

def test_how_long_a_queue_is():
    assert [logic.long(seconds) for seconds in (0, 40, 61, 3600, 9900, 3599, 77_700)] == ['0 s', '40 s', '1 min', '1 h', '2 h 45 min', '1 h', '22 h']
    queue = logic.Queue()
    queue.add([Path(f'/v/{name}.mp4') for name in 'abcd'])
    a, b, c, d = queue.entries
    for entry, seconds in zip(queue.entries, (10, 20, 30, 40)):
        entry.seconds = seconds
    assert queue.times() == (100, True, None)                   # nothing is open: nothing is left to tell
    queue.choose(b)
    assert queue.times() == (100, True, 70)
    c.gone = True
    d.seconds = None
    assert queue.times() == (30, False, 0)
    d.seconds, queue.shuffle = 40, True
    assert queue.times() == (70, True, 50)                      # a was not played yet
    queue.repeat = logic.ALL
    assert queue.times().after is None


def test_the_line_says_how_many_how_long_and_how_much_is_left(many):
    session = many.session
    assert many.queue.times.text() == '100 files · 1 h 40 min · 1 h 40 min left' == said(session)
    session.open(session.queue.entries[98])
    assert many.queue.times.text().endswith(' · 2 min left')
    session.speed = 2.0
    assert said(session).endswith(' · 1 min left')
    session.queue.entries[5].seconds = None
    session._times = None
    assert said(session).startswith('100 files · 1 h 39 min+')
    session.set_repeat(logic.ALL)
    assert many.queue.times.text() == '100 files · 1 h 39 min+'


def test_lengths_out_of_sight_are_read_too(page, qtbot, videos):            # noqa: F811
    page.queue.list.setFixedHeight(10)                          # only one row is in sight
    page.session._measure_soon.setInterval(10)
    add(page, qtbot, videos)
    qtbot.waitUntil(lambda: page.session.times.complete, timeout=20000)
    qtbot.waitUntil(lambda: '10 s' in page.queue.times.text(), timeout=5000)
    assert [round(entry.seconds) for entry in page.session.queue.entries] == [2, 2, 6]
    qtbot.waitUntil(lambda: page.session.loader._measuring is None, timeout=5000)
    assert page.session.queue.entries[2] not in page.session.pictures


# ----- following -----

def in_sight(listed, entry) -> bool:
    row = listed.visualRect(listed.entries.index(listed.entries.place[entry]))
    return 0 <= row.center().y() < listed.viewport().height()


def test_the_list_follows_until_somebody_scrolls_away(many, qtbot):
    session, listed, entries = many.session, many.queue.list, many.session.queue.entries
    session.open(entries[40])
    assert in_sight(listed, entries[40]) and many.queue.locate.isHidden()
    listed.verticalScrollBar().setValue(0)                      # by hand
    assert not many.queue.locate.isHidden()
    session.open(entries[41])
    assert listed.verticalScrollBar().value() == 0 and not in_sight(listed, entries[41])
    qtbot.keyClick(many, 'l', Qt.KeyboardModifier.ControlModifier)
    assert in_sight(listed, entries[41]) and many.queue.locate.isHidden()
    session.open(entries[80])                                   # it follows again
    assert in_sight(listed, entries[80])
    listed.verticalScrollBar().setValue(0)
    session.open(entries[2])                                    # it came to where the reader is
    listed.verticalScrollBar().setValue(listed.verticalScrollBar().value() + 5)
    session.open(entries[60])
    assert in_sight(listed, entries[60])


def test_a_change_of_the_queue_is_nobody_scrolling(many):
    session, listed, entries = many.session, many.queue.list, many.session.queue.entries
    session.open(entries[40])
    session.remove(entries[90:])
    session.play_next([entries[70]])
    session.set_row_height(logic.COMPACT)
    session.open(entries[10])
    assert in_sight(listed, entries[10])


def test_with_animations_the_list_goes_there_softly_and_the_wheel_takes_over(many, qtbot, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    session, listed, entries = many.session, many.queue.list, many.session.queue.entries
    session.open(entries[50])
    assert listed.follower.following
    qtbot.waitUntil(lambda: motion.at_rest() and in_sight(listed, entries[50]), timeout=5000)
    assert listed.follower.following
    from core import moves
    moves.scroll_to(listed, 0, duration=motion.WHEEL)           # what the wheel does
    qtbot.waitUntil(lambda: motion.at_rest() and listed.verticalScrollBar().value() == 0, timeout=5000)
    assert not listed.follower.following and not many.queue.locate.isHidden()


def test_a_search_that_hides_the_playing_file_is_ended_by_the_button(many):
    many.queue.open_find()
    many.queue.find.setText('077')
    assert not many.queue.locate.isHidden()
    many.queue.locate.click()
    assert many.queue.find.text() == '' and in_sight(many.queue.list, many.session.current)


def test_the_list_opens_at_the_file_of_the_last_time(new_page, ctx, tmp_path, monkeypatch):            # noqa: F811
    from tools.player import remember
    files = [[str(tmp_path / f'{number:03d}.mp4'), 60.0, None, ''] for number in range(100)]
    remember.ListFile(ctx.settings.path.with_name(remember.NAME)).save({'queue': files, 'current': 70}, wait=True)
    again = new_page()
    assert again.session.current.name == '070.mp4' and in_sight(again.queue.list, again.session.current)


# ----- the buttons on a row -----

def over(many, row: int):
    many.queue.list.keys.over(many.queue.list.visualRect(many.queue.list.entries.index(row)).center())
    return many.queue.list.keys


def test_play_next_and_take_out_on_the_row_under_the_mouse(many, qtbot):
    session, entries = many.session, list(many.session.queue.entries)
    many.show_equalizer(False)
    keys = over(many, 3)
    assert keys.isVisible() and keys.entry is entries[3]
    qtbot.mouseClick(keys.next, Qt.MouseButton.LeftButton)
    assert session.queue.entries[1] is entries[3]
    qtbot.mouseClick(keys.next, Qt.MouseButton.LeftButton)      # the second click of a double click
    over(many, 5)
    assert keys.entry is None and session.queue.entries[1] is entries[3]
    keys._rest.stop()
    over(many, 1)
    qtbot.mouseClick(keys.take, Qt.MouseButton.LeftButton)
    assert entries[3] not in session.queue.entries and len(session.queue) == 99
    qtbot.keyClick(many, 'z', Qt.KeyboardModifier.ControlModifier)
    assert session.queue.entries[1] is entries[3] and len(session.queue) == 100


def test_the_open_file_is_not_played_next_and_comes_back_after_taking_it_out(page, qtbot, videos):            # noqa: F811
    said_ = []
    page.ctx.bus.message.connect(said_.append)
    add(page, qtbot, videos)
    keys = over(page, 0)
    assert not keys.next.isVisible() and keys.take.isVisible()
    page.session.seek(0.5)
    keys.take.click()
    assert page.session.current is None and said_[-1] == texts.TAKEN_OUT.format(keys=shortcut_text('Ctrl+Z'))
    page.session.undo()
    ready(page, qtbot)
    assert page.session.current.name == 'a.mp4' and page.session.position == pytest.approx(0.5, abs=0.1)


def test_the_buttons_go_with_the_wheel_and_outside_the_rows(many):
    keys = over(many, 2)
    many.queue.list.verticalScrollBar().setValue(300)
    assert keys.isHidden()
    over(many, 7)
    keys.over(QPoint(5, 100_000))
    assert keys.isHidden() and keys.entry is None


# ----- rows -----

def test_compact_and_roomy_rows(many):
    listed, before = many.queue.list, many.queue.list.visualRect(many.queue.list.entries.index(0)).height()
    many.queue.compact.trigger()
    assert many.session.row_height == logic.COMPACT and many.ctx.settings.section('player')['row_height'] == 'compact'
    assert listed.visualRect(listed.entries.index(0)).height() == listed.high < before and many.queue.compact.isChecked()
    assert [listed.place_at(y) for y in (0, 20, 34, 60)] == [0, 1, 1, 2]
    many.ctx.settings.update_section('player', row_height='roomy')              # as the app's Settings do it
    assert listed.high == before == rows.HIGH[logic.ROOMY] and not many.queue.compact.isChecked()
    many.session.save()
    many.ctx.settings.update_section('player', row_height='gigantic')
    assert many.session.row_height == logic.ROOMY


def ground_of(listed, row: int) -> QColor:
    image, place = listed.viewport().grab().toImage(), listed.visualRect(listed.entries.index(row))
    return image.pixelColor(place.x() + 3, place.center().y())


@pytest.mark.parametrize('mode', ['light', 'dark'])
def test_the_playing_row_has_a_light_tint(many, mode, the_look_goes_back):
    theme.apply(mode)
    listed = many.queue.list
    listed.clearSelection()
    plain, tinted = ground_of(listed, 1), ground_of(listed, 0)
    assert plain == QColor(theme.PALETTE['field']) != tinted
    listed.choose(many.session.queue.entries[:1])
    chosen = ground_of(listed, 0)
    away = [abs(colour.lightness() - plain.lightness()) for colour in (tinted, chosen)]
    assert 5 < away[0] < away[1]


def test_songs_have_their_title_and_artist(page, qtbot, song, videos):            # noqa: F811
    add(page, qtbot, [song, videos[0]])
    first, second = page.session.queue.entries
    assert (first.title, first.artist, first.shown) == ('Canción de cuna', 'The Tides', 'Canción de cuna') and page.name.text() == 'Canción de cuna – The Tides'
    qtbot.waitUntil(lambda: second.seconds is not None, timeout=10000)
    index = page.queue.list.entries.index(0)
    assert index.data() == 'Canción de cuna' and index.data(Qt.ItemDataRole.ToolTipRole) == '01.mp3'
    assert second.shown == second.whole_name == 'a.mp4' and second.title is None
    page.session.save(wait=True)
    again = logic.Queue()
    from .helpers import kept_list
    again.restore({'queue': kept_list(page)['files'], 'current': 0})
    assert again.current.shown == 'Canción de cuna' and not again.current.unread and not again.entries[1].unread


@pytest.mark.parametrize('tags, names', [({'TITLE': ' A  b ', 'ALBUM_ARTIST': 'C'}, ('A b', 'C')), ({'artist': 'C'}, ('', '')), ({}, ('', ''))])
def test_names_in_a_songs_tags(tags, names):
    class Clip:
        info = {'streams': [{'codec_type': 'audio', 'tags': tags}, {'codec_type': 'video', 'tags': {'title': 'cover'}}]}
    Clip.tags = {}
    assert logic.names_of(Clip) == names


# ----- the search -----

def test_the_search_ignores_accents_and_looks_at_titles_and_artists(page, qtbot, song, videos):            # noqa: F811
    add(page, qtbot, [song, *videos])
    panel = page.queue
    assert panel.find.isHidden()
    page.find()
    for words, count in (('cancion', 1), ('CUNA tides', 1), ('01', 1), ('mp', 4), ('señal', 0)):
        panel.find.setText(words)
        assert len(panel.list.entries.shown) == count and panel.found.text() == f'{count} of 4', words
    panel.find.setText('')
    assert panel.found.text() == ''


# ----- shuffle -----

def test_shuffled_the_very_next_file_does_not_come_when_there_is_another():
    for start in range(4):
        queue = logic.Queue()
        queue.add([Path(f'/v/{name}.mp4') for name in 'abcde'])
        queue.shuffle = True
        queue.choose(queue.entries[start])
        assert {queue.following().path.stem for _ in range(60)} == set('abcde') - {'abcde'[start], 'abcde'[start + 1]}
    queue = logic.Queue()
    queue.add([Path(f'/v/{name}.mp4') for name in 'ab'])
    queue.shuffle = True
    queue.choose(queue.entries[0])
    assert queue.following() is queue.entries[1]


def test_a_file_added_at_the_end_of_a_long_queue_is_gone_to(many, tmp_path):
    """The list has grown in the same moment: it must know its new length already."""
    session = many.session
    new, _there = session.queue.add([tmp_path / f'new {number}.mp4' for number in range(60)])
    session._new_queue()
    session.open(new[-1])
    assert in_sight(many.queue.list, new[-1])


def test_the_words_leave_room_for_the_buttons(many):
    keys, entries = many.queue.list.keys, many.session.queue.entries
    assert keys.room(entries[2]) == 0
    over(many, 2)
    assert keys.room(entries[2]) == keys.width() > 50 and keys.room(entries[3]) == 0
    keys.away()
    assert keys.room(entries[2]) == 0
