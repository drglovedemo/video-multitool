"""Undo and redo of the list and of its pictures, and what the page offers after a batch. Made-up songs; nothing is played aloud."""
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt

from core import encode
from core.errors import MultitoolError
from core.widgets import shortcut_text
from tools.song_video import logic, rows, sound, steps, texts
from tools.song_video import ui as page_module
from tools.song_video.logic import Source
from tools.song_video.tests.test_page import add, folder, listed, over, page, settle  # noqa: F401 (fixtures)

pytestmark = pytest.mark.gui

CTRL, SHIFT = Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier


def names(page):
    return [row.song.path.name for row in listed(page)]


def pictures(song):
    return [one.path.stem for one in song.pictures]


def lines(page):
    """The songs of the lines as they stand on the page, from the top."""
    return [page.column.itemAt(number).widget() for number in range(page.column.count() - 1)]


def press_undo(page, qtbot):
    qtbot.keyClick(page, Qt.Key.Key_Z, CTRL)


def finished(page, row, tmp_path):
    """As if its video had been made."""
    row.made_from = row.song.order(page.look)
    row.set_state(rows.DONE, made=encode.Made(tmp_path / f'{row.song.path.stem}.mp4', 1, 1.0, ()))


@pytest.fixture
def counted(monkeypatch):
    """Every time a song is listened through."""
    read, real = [], sound.read_song

    def counting(path, token=None):
        read.append(path.name)
        return real(path, token)
    monkeypatch.setattr(sound, 'read_song', counting)
    return read


# ----- the list -----
def test_a_cleared_list_comes_back_as_it_was(page, qtbot, folder, tmp_path, counted):
    add(page, qtbot, folder / 'a.mp3', folder / 'b.mp3', folder / 'bare.wav', folder / 'red.png')
    first, second, third = listed(page)
    first.song.start, first.song.end, first.song.fade_in = 1.0, 3.0, 2
    finished(page, second, tmp_path)
    page.open_row(third)
    songs, made = [row.song for row in listed(page)], second.made
    page.clear.click()
    assert not page.rows and page.said[-1] == texts.CLEARED.format(keys=shortcut_text('Ctrl+Z'))
    press_undo(page, qtbot)
    settle(page, qtbot)
    assert [row.song for row in listed(page)] == songs and all(row.song is song for row, song in zip(listed(page), songs))
    assert lines(page) == listed(page) and page.row.song.path.name == 'bare.wav'
    assert [row.state for row in listed(page)] == [rows.READY, rows.DONE, rows.READY] and listed(page)[1].made is made
    assert (songs[0].start, songs[0].end, songs[0].fade_in) == (1.0, 3.0, 2) and pictures(songs[0]) == ['red']
    assert sorted(counted) == ['a.mp3', 'b.mp3', 'bare.wav']              # no file was read twice
    qtbot.keyClick(page, Qt.Key.Key_Y, CTRL)
    assert not page.rows and page.player.clip is None
    press_undo(page, qtbot)
    qtbot.keyClick(page, Qt.Key.Key_Z, CTRL | SHIFT)
    assert not page.rows and len(counted) == 3


def test_a_song_taken_from_the_middle_goes_back_there(page, qtbot, folder):
    add(page, qtbot, folder / 'a.mp3', folder / 'b.mp3', folder / 'bare.wav')
    page.open_row(listed(page)[1])
    page.take_off(page.row)
    assert names(page) == ['a.mp3', 'bare.wav']
    press_undo(page, qtbot)
    assert names(page) == ['a.mp3', 'b.mp3', 'bare.wav'] and lines(page) == listed(page) and page.row.song.path.name == 'b.mp3'
    page.redo()
    assert names(page) == ['a.mp3', 'bare.wav'] and page.row.song.path.name == 'bare.wav'


def test_adding_is_a_step_and_redo_keeps_what_was_done_to_the_song(page, qtbot, folder, counted):
    add(page, qtbot, folder / 'a.mp3')
    add(page, qtbot, folder / 'b.mp3')
    second = listed(page)[1]
    second.song.start, second.song.fade_out = 1.0, 3
    press_undo(page, qtbot)
    assert names(page) == ['a.mp3']
    page.redo()
    song = listed(page)[1].song
    assert names(page) == ['a.mp3', 'b.mp3'] and (song.start, song.fade_out) == (1.0, 3)
    press_undo(page, qtbot)
    press_undo(page, qtbot)
    press_undo(page, qtbot)                     # nothing left: nothing happens
    assert not page.rows and page.stack.currentIndex() == 0
    page.redo()
    assert names(page) == ['a.mp3'] and len(counted) == 2
    add(page, qtbot, folder / 'bare.wav')       # something new: what was undone cannot be done again
    page.redo()
    assert names(page) == ['a.mp3', 'bare.wav']


def test_a_returning_video_is_old_when_the_choices_changed(page, qtbot, folder, tmp_path):
    add(page, qtbot, folder / 'a.mp3', folder / 'b.mp3')
    finished(page, listed(page)[1], tmp_path)
    page.take_off(listed(page)[1])
    page._choose('shape', '1:1')
    press_undo(page, qtbot)
    assert listed(page)[1].state == rows.READY


# ----- pictures -----
def test_a_removed_picture_comes_back_and_nothing_else_is_reverted(page, qtbot, folder):
    add(page, qtbot, folder / 'a.mp3', folder / 'red.png', folder / 'lime.png')
    song = page.row.song
    page.remove.click()                         # red
    page._add_pictures([folder / 'other.png'])
    song.start = 1.0
    page.fades['fade_in'].picked.emit(2)
    press_undo(page, qtbot)
    assert pictures(song) == ['red', 'lime', 'other'] and (song.start, song.fade_in) == (1.0, 2)
    assert page.picture_words.text() == 'Picture 1 of 3: red.png'
    page.redo()
    assert pictures(song) == ['lime', 'other'] and (song.start, song.fade_in) == (1.0, 2)


def test_a_moved_picture_moves_back(page, qtbot, folder):
    add(page, qtbot, folder / 'a.mp3', folder / 'red.png', folder / 'lime.png')
    song = page.row.song
    page.later.click()
    page._add_pictures([folder / 'other.png'])
    press_undo(page, qtbot)
    assert pictures(song) == ['red', 'lime', 'other']
    page.redo()
    assert pictures(song) == ['lime', 'red', 'other']


def test_undoing_a_picture_opens_its_song(page, qtbot, folder):
    add(page, qtbot, folder / 'a.mp3', folder / 'b.mp3', folder / 'red.png')
    first, second = listed(page)
    page.remove.click()
    page.open_row(second)
    press_undo(page, qtbot)
    assert page.row is first and pictures(first.song) == ['red']


def test_the_steps_for_pictures():
    one, two, three = (Source(name) for name in ('1', '2', '3'))
    listed_ = [one, two, three]
    taken = steps.Taken(1, two, 1)
    assert taken.apply(listed_, back=False) == 1 and listed_ == [one, three]
    assert taken.apply(listed_, back=True) == 1 and listed_ == [one, two, three]
    assert taken.apply(listed_, back=True) is None and listed_ == [one, two, three]      # there already
    swapped = steps.Swapped(1, one, two)
    assert swapped.apply(listed_) == 1 and listed_ == [two, one, three]
    assert swapped.apply([one], back=True) is None


def test_nothing_is_undone_while_videos_are_made(page, qtbot, folder, monkeypatch):
    add(page, qtbot, folder / 'a.mp3', folder / 'red.png', folder / 'lime.png')
    page.later.click()
    with monkeypatch.context() as now:
        now.setattr(page, 'working', lambda: True)
        press_undo(page, qtbot)
        assert pictures(page.row.song) == ['lime', 'red'] and names(page) == ['a.mp3']
    press_undo(page, qtbot)
    assert pictures(page.row.song) == ['red', 'lime']


# ----- songs that are still on their way -----
def test_clearing_while_songs_still_come_in_loses_and_doubles_none(page, qtbot, folder, monkeypatch):
    monkeypatch.setattr(page._coming, '_turn', 0.0)
    jobs = []
    monkeypatch.setattr(page.ctx.jobs, 'submit', lambda *a, **k: jobs.append(a))
    many = [folder / f'song {number}.mp3' for number in range(1, 41)]
    page._found(many, [], '')                   # no job reads them: the test tells what was read
    assert 0 < len(page.rows) < 40 and len(page._coming) == 40 - len(page.rows)
    page.clear_list()
    assert not page.rows and not page._coming.left
    for path in many:                           # read while they are off the list
        page._read(path, MultitoolError(f'{path.stem} is broken'))
    assert not page._away
    press_undo(page, qtbot)
    assert 0 < len(page.rows) < 40              # little by little, not all at once
    page.clear_list()                           # again, in the middle of coming back
    press_undo(page, qtbot)
    qtbot.waitUntil(lambda: len(page.rows) == 40 and not page._coming.left, timeout=20000)
    assert names(page) == [path.name for path in many] and lines(page) == listed(page) and not jobs
    assert all(str(row.error) == f'{row.song.path.stem} is broken' for row in listed(page))


def test_a_reading_that_was_stopped_while_the_song_was_away_is_done_again(page, qtbot, folder, counted, monkeypatch):
    with monkeypatch.context() as now:
        now.setattr(page.ctx.jobs, 'submit', lambda *a, **k: None)
        page._found([folder / 'a.mp3'], [], '')
    page.take_off(listed(page)[0])
    page._all_read(None, [folder / 'a.mp3'])
    press_undo(page, qtbot)
    settle(page, qtbot)
    assert page.row.state == rows.READY and counted == ['a.mp3']


def test_songs_dropped_by_a_stopped_reading_are_passed_over(page, qtbot, folder, monkeypatch):
    add(page, qtbot, folder / 'a.mp3')
    with monkeypatch.context() as now:
        now.setattr(page.ctx.jobs, 'submit', lambda *a, **k: None)
        page._found([folder / 'b.mp3'], [], '')
    page._all_read(None, [folder / 'b.mp3'])
    assert names(page) == ['a.mp3']
    press_undo(page, qtbot)                     # not the song that is gone by itself: the step before it
    assert not page.rows


# ----- after a batch -----
@pytest.fixture
def instant(monkeypatch, tmp_path):
    """Videos are "made" at once. Songs named in ``broken`` fail."""
    broken = set()

    def make_all(job, orders, guard, folder_, tell):
        for key, order in orders.items():
            name = order.clip.path.stem
            tell.began(key)
            tell.ended(key, MultitoolError(f'{name} failed') if name in broken else encode.Made(tmp_path / f'{name}.mp4', 1, 1.0, ()))
        return len(orders)
    monkeypatch.setattr(page_module.maker, 'make_all', make_all)
    return SimpleNamespace(broken=broken, made=lambda *names_: [tmp_path / f'{name}.mp4' for name in names_])


def make(page, qtbot):
    page.press()
    over(page, qtbot)


def test_after_a_batch_the_line_offers_all_its_videos(page, qtbot, folder, instant):
    add(page, qtbot, folder / 'a.mp3', folder / 'b.mp3')
    make(page, qtbot)
    assert page.note.paths == instant.made('a', 'b') and page.note.text() == texts.SUMMARY.format(count=2)
    assert not page.note.keys.isHidden() and page.row.act.isVisibleTo(page)
    page.open_row(listed(page)[1])                                              # another song: its own words
    assert page.note.paths == instant.made('b') and page.note.text() == 'b.mp4'
    page.open_row(listed(page)[0])
    assert page.note.paths == instant.made('a')


@pytest.mark.parametrize('change', [
    lambda page, folder_: page._choose('shape', '1:1'),
    lambda page, folder_: page.take_off(listed(page)[1]),
    lambda page, folder_: page._found([folder_ / 'bare.wav'], [], ''),
])
def test_the_news_of_all_goes_when_something_changes(page, qtbot, folder, instant, monkeypatch, change):
    add(page, qtbot, folder / 'a.mp3', folder / 'b.mp3')
    make(page, qtbot)
    monkeypatch.setattr(page.ctx.jobs, 'submit', lambda *a, **k: None)
    change(page, folder)
    assert len(page.note.paths) < 2 and page.note.text() != texts.SUMMARY.format(count=2)


def test_one_video_is_offered_as_before(page, qtbot, folder, instant):
    add(page, qtbot, folder / 'a.mp3')
    make(page, qtbot)
    assert page.note.paths == instant.made('a') and page.note.text() == 'a.mp4'


def test_a_failure_is_not_hidden_behind_the_news_of_all(page, qtbot, folder, instant):
    add(page, qtbot, folder / 'a.mp3', folder / 'b.mp3', folder / 'bare.wav', folder / 'red.png')
    page.open_row(listed(page)[2])
    page._add_pictures([folder / 'red.png'])
    instant.broken.add('a')
    page.open_row(listed(page)[0])
    make(page, qtbot)
    assert page.note.paths == instant.made('b', 'bare')
    assert page.note.text() == f'{texts.SUMMARY.format(count=2)} {texts.THIS_FAILED.format(reason="a failed")}'
    page._batch = None
    instant.broken.clear()
    instant.broken.add('bare')
    page._choose('shape', '1:1')
    make(page, qtbot)                           # the open one is made now, another one fails
    assert page.note.paths == instant.made('a', 'b') and page.note.text() == texts.SUMMARY_FAILED.format(done=2, failed=1)


def test_the_remembered_choices_are_not_steps(page, qtbot, folder):
    add(page, qtbot, folder / 'a.mp3')
    page._choose('shape', '4:5')
    press_undo(page, qtbot)
    assert not page.rows and page.choice['shape'] == '4:5' and page.look == logic.Look('4:5', 'blur', 'black')
