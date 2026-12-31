"""The page with small made-up songs and pictures. Nothing is played aloud."""
import threading

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QColorDialog, QFileDialog

from conftest import snapshot
from core import media
from core import texts as core_texts
from core.bus import busy_note
from core import unfinished
from core.errors import MultitoolError
from tools.song_video import leftover, logic, rows, sound, texts
from tools.song_video import ui as page_module
from tools.song_video.logic import Source
from tools.song_video.songstrip import TOP
from tools.song_video.tests import samples

pytestmark = pytest.mark.gui


@pytest.fixture
def page(qtbot, ctx):
    made = page_module.SongVideoPage(ctx)
    made.said = []
    ctx.bus.message.connect(made.said.append)
    qtbot.addWidget(made)
    made.resize(1000, 640)
    made.show()
    yield made
    made.shutdown()


@pytest.fixture
def folder(tmp_path):
    """Two songs with a cover, one without, and two pictures."""
    made = tmp_path / 'Mine'
    made.mkdir()
    cover = samples.picture(tmp_path / 'cover.png', 'blue')
    samples.song(made / 'a.mp3', 4, cover=cover)
    samples.song(made / 'b.mp3', 2, cover=cover)
    samples.song(made / 'bare.wav', 2)
    for name in ('red', 'lime'):
        samples.picture(made / f'{name}.png', name)
    return made


def add(page, qtbot, *paths):
    assert page.accept_files([str(path) for path in paths]) is None
    qtbot.waitUntil(lambda: not page.ctx.jobs.active(), timeout=30000)
    settle(page, qtbot)


def settle(page, qtbot):
    qtbot.waitUntil(lambda: page.rows and all(row.state != rows.READING for row in page.rows.values()), timeout=30000)
    qtbot.waitUntil(lambda: not page.drawer.busy(), timeout=30000)
    qtbot.wait(20)


def over(page, qtbot):
    qtbot.waitUntil(lambda: page.job is not None and not page.working(), timeout=120000)
    qtbot.wait(20)


def listed(page):
    return list(page.rows.values())


def colour(image) -> str:
    found = image.pixelColor(image.width() // 2, image.height() // 2)
    return max((found.red(), 'red'), (found.green(), 'lime'), (found.blue(), 'blue'))[1]


def test_empty_then_a_song_with_its_cover(page, qtbot, folder):
    assert page.stack.currentIndex() == 0 and not page.main.isEnabled() and page.main.toolTip() == texts.NOTHING_TO_MAKE
    add(page, qtbot, folder / 'a.mp3')
    assert page.stack.currentIndex() == 1 and page.main.isEnabled() and page.main.text() == 'Make video'
    assert page.row.state == rows.READY and page.row.facts.text() == '0:04' and page.length.text() == 'Whole song, 4.0 s'
    assert page.picture_words.text() == texts.THE_COVER and colour(page.preview.image) == 'blue'
    assert page.note.text() == texts.HINT_SHORT and '2026-12-22' in page.note.words.toolTip()


def test_songs_and_pictures_together(page, qtbot, folder):
    """The pictures go to the first of the songs that came with them; later ones to the open song."""
    add(page, qtbot, folder / 'red.png', folder / 'a.mp3', folder / 'b.mp3', folder / 'lime.png')
    first, second = listed(page)
    assert page.row is first and [one.path.name for one in first.song.pictures] == ['red.png', 'lime.png'] and not second.song.pictures
    assert page.main.text() == 'Make 2 videos'
    page.open_row(second)
    add(page, qtbot, folder / 'lime.png')
    assert [one.path.name for one in second.song.pictures] == ['lime.png'] and len(listed(page)) == 2
    assert colour(page.preview.image) == 'lime'


def test_a_folder_brings_both(page, qtbot, folder):
    add(page, qtbot, folder)
    assert [row.song.path.name for row in listed(page)] == ['a.mp3', 'b.mp3', 'bare.wav'] and len(page.row.song.pictures) == 2


def test_a_picture_alone_needs_a_song_first(page, folder):
    opened = []
    page.ctx.bus.show_tool.connect(opened.append)
    assert page.accept_files([str(folder / 'red.png')]) == texts.SONG_FIRST and not page.rows
    assert opened == ['song_video']                     # sent from another page: this is where the song is added


def test_only_a_damaged_song_is_not_called_none(page, qtbot, folder):
    assert page.main.toolTip() == texts.NOTHING_TO_MAKE
    (folder / 'broken.mp3').write_bytes(b'words ' * 99)
    add(page, qtbot, folder / 'broken.mp3')
    assert not page.main.isEnabled() and page.main.toolTip() == texts.NONE_READABLE


def test_what_is_not_added_is_said(page, qtbot, folder):
    add(page, qtbot, folder / 'a.mp3')
    page.accept_files([str(folder / 'a.mp3')])
    qtbot.waitUntil(lambda: page.said == [texts.ALREADY.format(count=1)], timeout=10000)
    (folder / 'old.tif').write_bytes(b'x')
    page.accept_files([str(folder / 'old.tif')])
    qtbot.waitUntil(lambda: page.said[-1] == texts.PICTURE_KIND.format(name='old.tif'), timeout=10000)
    page.accept_files([str(folder / 'gone')])
    qtbot.waitUntil(lambda: 'gone could not be found' in page.said[-1], timeout=10000)
    assert len(page.rows) == 1


def test_a_song_without_any_picture_asks_for_one(page, qtbot, folder):
    add(page, qtbot, folder / 'bare.wav')
    assert page.row.how.text() == texts.NO_PICTURE and page.preview.ask.isVisibleTo(page) and page.preview.image is None
    assert not page.main.isEnabled() and page.main.toolTip() == texts.PICTURE_FIRST and page.note.text() == texts.NO_PICTURE_NOTE
    add(page, qtbot, folder / 'red.png')
    assert page.main.isEnabled() and not page.preview.ask.isVisibleTo(page) and page.row.how.text() == texts.READY
    page.remove.click()
    assert not page.main.isEnabled() and page.preview.ask.isVisibleTo(page)


def test_broken_files_stay_in_the_list_with_their_reason(page, qtbot, folder):
    (folder / 'broken.mp3').write_bytes(b'words ' * 99)
    add(page, qtbot, folder / 'broken.mp3', folder / 'a.mp3')
    broken, good = listed(page)
    assert broken.state == rows.FAILED and page.row is broken and page.note.text() == texts.NOT_A_SONG
    assert page.main.isEnabled() and page.main.text() == 'Make video'              # the other one
    page.open_row(good)
    (folder / 'broken.png').write_bytes(b'words')
    page.accept_files([str(folder / 'broken.png')])
    qtbot.waitUntil(lambda: page.said == [texts.PICTURE_BROKEN.format(name='broken.png')], timeout=10000)
    assert page.row.song.pictures == [] and page.picture_words.text() == texts.THE_COVER


def test_the_pictures_can_be_put_in_order(page, qtbot, folder):
    add(page, qtbot, folder / 'a.mp3', folder / 'red.png', folder / 'lime.png')
    names = lambda: [one.path.stem for one in page.row.song.pictures]           # noqa: E731
    assert page.picture_words.text() == 'Picture 1 of 2: red.png' and not page.earlier.isEnabled()
    page.later.click()
    assert names() == ['lime', 'red'] and page.picture_words.text() == 'Picture 2 of 2: red.png'       # it stays the one that is seen
    page._go(0.5)
    settle(page, qtbot)
    assert page.picture_words.text() == 'Picture 1 of 2: lime.png' and colour(page.preview.image) == 'lime'
    page.remove.click()
    assert names() == ['red']


def test_the_times_of_the_part_can_be_typed(page, qtbot, folder):
    add(page, qtbot, folder / 'a.mp3', folder / 'b.mp3')
    song = page.row.song
    for mark, text in ((page.begins, '0:01,5'), (page.ends, '3')):
        qtbot.mouseClick(mark, Qt.MouseButton.LeftButton)
        qtbot.keyClicks(mark.field, text)
        qtbot.keyClick(mark.field, Qt.Key.Key_Return)
        assert not mark.editing
    assert (song.start, song.end) == (1.5, 3.0) and page.length.text() == '1.5 s'
    qtbot.mouseClick(page.ends, Qt.MouseButton.LeftButton)
    qtbot.keyClicks(page.ends.field, '9:00')
    qtbot.keyClick(page.ends.field, Qt.Key.Key_Return)
    assert page.ends.editing and song.end == 3.0            # later than the song: refused, with the reason
    page.open_row(listed(page)[1])
    assert not page.ends.editing and page.ends.text() == '0:02.0' and page.length.text() == 'Whole song, 2.0 s'


def test_a_click_on_make_takes_the_time_that_still_stands_in_its_field(page, qtbot, folder):
    add(page, qtbot, folder / 'a.mp3')
    qtbot.mouseClick(page.ends, Qt.MouseButton.LeftButton)
    qtbot.keyClicks(page.ends.field, '0:01')
    window, place = page.main.window(), page.main.mapTo(page.main.window(), page.main.rect().center())
    QTest.mousePress(window.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, place)       # as the system sends it: to the window
    assert page.row.song.end == 1.0 and not page.ends.editing
    QTest.mouseRelease(window.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, place - QPoint(place.x(), 60))       # beside it: nothing is made, and no later test finds it held


def test_a_wrong_time_is_said_and_nothing_is_made(page, qtbot, folder):
    add(page, qtbot, folder / 'a.mp3')
    said = []
    page.ctx.bus.message.connect(said.append)
    for typed in ('soon', '9:00'):
        page.ends.edit()
        page.ends.field.setText(typed)
        qtbot.mouseClick(page.main, Qt.MouseButton.LeftButton)
        assert not page.working() and len(said) == 1 and page.ends.editing and page.ends.field.property('error'), typed
        said.clear()


def test_marking_a_part_with_the_buttons_and_the_strip(page, qtbot, folder):
    add(page, qtbot, folder / 'a.mp3')
    page._go(1.0)
    page.start.click()
    page._go(3.0)
    page.end.click()
    song = page.row.song
    assert (song.start, song.end) == (1.0, 3.0) and page.row.facts.text() == '0:02 of 0:04'
    assert (page.begins.text(), page.ends.text(), page.length.text()) == ('0:01.0', '0:03.0', '2.0 s') and page.whole.isVisibleTo(page)
    strip, y = page.strip, TOP + 20
    qtbot.mousePress(strip, Qt.MouseButton.LeftButton, pos=QPoint(round(strip.x_of(3.0)), y))
    qtbot.mouseMove(strip, QPoint(round(strip.x_of(2.5)), y))
    qtbot.mouseRelease(strip, Qt.MouseButton.LeftButton, pos=QPoint(round(strip.x_of(2.5)), y))
    assert song.end == pytest.approx(2.5, abs=0.02) and song.start == 1.0
    qtbot.mouseClick(strip, Qt.MouseButton.LeftButton, pos=QPoint(round(strip.x_of(1.7)), y))
    assert page.player.position == pytest.approx(1.7, abs=0.02) and song.end == pytest.approx(2.5, abs=0.02)
    page.whole.click()
    assert song.whole and not page.whole.isVisibleTo(page)


def test_the_part_is_heard_with_its_fades_and_starts_again(page, qtbot, folder, monkeypatch):
    add(page, qtbot, folder / 'a.mp3')
    song = page.row.song
    song.start, song.end, song.fade_in = 1.0, 3.0, 2
    page.to_start()
    levels = []
    monkeypatch.setattr(page.player, 'set_volume', levels.append)
    monkeypatch.setattr(type(page.player), 'playing', property(lambda self: True))
    paused = []
    monkeypatch.setattr(page.player, 'pause', lambda: paused.append(True))
    page._player_moved(2.0)
    page._player_moved(2.99)
    assert levels == [0.5, pytest.approx(0.995)] and not paused
    page._player_moved(3.01)                                    # over the end of the part
    assert paused and page.player.position == 1.0
    page._go(3.5)                                               # somewhere behind it: plays on, to find another place
    paused.clear()
    page._player_moved(3.6)
    assert not paused and levels[-1] == 1.0


def test_making_two_videos(page, qtbot, folder, ctx):
    before = snapshot(folder)
    add(page, qtbot, folder / 'a.mp3', folder / 'b.mp3')
    page.shape.set_value('1:1')
    page._choose('shape', '1:1')
    lines = []
    ctx.bus.status.connect(lambda name, text: lines.append((name, text)))
    page.press()
    assert page.main.text() == texts.STOP and not page.shape.isEnabled() and not page.start.isEnabled() and not page.fit.isEnabled()
    assert page.accept_files([str(folder / 'bare.wav')]) == busy_note(texts.TITLE)
    page.take_off(listed(page)[0])
    assert len(page.rows) == 2
    over(page, qtbot)
    assert [row.state for row in listed(page)] == [rows.DONE] * 2 and page.row.act.isVisibleTo(page)
    assert sorted(path.name for path in ctx.guard().folder('Song videos').glob('*')) == ['a 1x1.mp4', 'b 1x1.mp4']
    assert media.read(page.row.made.path).seconds == pytest.approx(4, abs=0.1) and snapshot(folder) == before
    assert lines[0][0] == 'song_video' and any('1 of 2' in text for _, text in lines) and lines[-1][1] == ''
    # only what is asked for differently is made again
    page.fades['fade_out'].picked.emit(3)
    first, second = listed(page)
    assert first.state == rows.READY and second.state == rows.DONE and page.main.text() == 'Make video'


def test_stopping(page, qtbot, folder, ctx):
    samples.song(folder / 'long.wav', 90)
    add(page, qtbot, folder / 'long.wav', folder / 'red.png')
    page.press()
    qtbot.waitUntil(lambda: page.row.percent > 8, timeout=60000)
    assert page.strip.percent is not None
    page.press()
    assert page.main.text() == texts.STOPPING and not page.main.isEnabled()
    over(page, qtbot)
    assert page.row.state == rows.STOPPED and page.strip.percent is None and page.main.isEnabled()
    assert list(ctx.guard().folder('Song videos').iterdir()) == []


def test_it_waits_while_another_video_is_made_and_can_be_stopped_then(page, qtbot, folder, ctx):
    add(page, qtbot, folder / 'b.mp3')
    end = threading.Event()
    other = ctx.jobs.submit('Convert 1 video', 'Convert', lambda job: end.wait(30), heavy=True)
    page.press()
    qtbot.waitUntil(lambda: page.note.text() == core_texts.JOB_WAITING.format(title=other.title), timeout=5000)
    assert page.row.state == rows.WAITING
    page.press()
    over(page, qtbot)
    assert page.row.state == rows.STOPPED and not page._waits and page.note.text() != core_texts.JOB_WAITING.format(title=other.title)
    end.set()


def test_one_that_fails_says_why(page, qtbot, folder):
    add(page, qtbot, folder / 'a.mp3', folder / 'b.mp3')
    samples.song(folder / 'b.mp3', 3)               # (the open one is in use by the player)
    page.press()
    over(page, qtbot)
    first, second = listed(page)
    page.open_row(second)
    assert second.state == rows.FAILED and page.note.text() == texts.SONG_CHANGED and first.state == rows.DONE


def test_a_failed_song_has_details(page, qtbot, folder, monkeypatch):
    (folder / 'broken.mp3').write_bytes(b'words ' * 99)
    add(page, qtbot, folder / 'broken.mp3', folder / 'a.mp3')
    broken, good = listed(page)
    menus = [[action.text() for action in page._menu(row, QPoint(5, 5)).actions()] for row in (good, broken)]
    assert core_texts.DETAILS_MENU not in menus[0] and core_texts.DETAILS_MENU in menus[1]
    broken.error.details = 'Header missing'
    window = broken.show_details()
    qtbot.addWidget(window)
    text = window.body.toPlainText()
    assert window.summary.text() == f'broken.mp3: {texts.FAILED}'
    assert texts.NOT_A_SONG in text and 'Header missing' in text and str(folder / 'broken.mp3') in text
    window.close()
    seen = []
    for row in (broken, good):
        monkeypatch.setattr(row, 'show_details', lambda row=row: seen.append(row))
        page.open_row(row)
        row.setFocus()
        qtbot.keyClick(row, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    assert seen == [broken]


def test_the_keys_for_files_and_for_the_start(page, qtbot, folder, monkeypatch):
    made, chosen = [], []
    monkeypatch.setattr(page, '_make', lambda rows_: made.append([row.song.end for row in rows_]))
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *_: chosen.append(1) or ([], ''))
    qtbot.keyClick(page, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
    qtbot.keyClick(page, Qt.Key.Key_O, Qt.KeyboardModifier.ControlModifier)
    assert not made and chosen == [1]
    add(page, qtbot, folder / 'a.mp3')
    qtbot.mouseClick(page.ends, Qt.MouseButton.LeftButton)
    qtbot.keyClicks(page.ends.field, '0:01')
    qtbot.keyClick(page.ends.field, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
    assert made == [[1.0]]                          # the time that still stood in its field counts
    with monkeypatch.context() as now:
        now.setattr(page, 'working', lambda: True)
        page._start_key()                           # it would stop the work
    assert len(made) == 1


def test_choices_are_remembered(page, qtbot, folder, ctx, monkeypatch):
    from PySide6.QtGui import QColor
    monkeypatch.setattr(QColorDialog, 'getColor', lambda *a, **k: QColor('#2f4858'))
    page.shape.set_value('4:5')
    page.fit.picked.emit('plain')
    assert page.colour.isVisibleTo(page)
    page._pick_colour('other')
    page.fades['fade_in'].picked.emit(2)
    assert ctx.settings.section('song_video', logic.DEFAULTS) == {'shape': '4:5', 'fit': 'plain', 'colour': '#2f4858', 'fade_in': 2,
                                                                 'fade_out': 0}
    assert page.colour.text() == '#2f4858'
    monkeypatch.setattr(QColorDialog, 'getColor', lambda *a, **k: QColor())         # closed without choosing
    page._pick_colour('other')
    assert page.choice['colour'] == '#2f4858'
    again = page_module.SongVideoPage(ctx)
    qtbot.addWidget(again)
    assert again.shape.value() == '4:5' and again.look.colour == '#2f4858' and again.fades['fade_in'].value == 2
    again.shutdown()


def test_the_dialog_for_pictures_gives_them_to_the_open_song(page, qtbot, folder, monkeypatch):
    add(page, qtbot, folder / 'a.mp3')
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([str(folder / 'red.png')], ''))
    page.add_pictures.click()
    qtbot.waitUntil(lambda: page.row.song.pictures == [Source(folder / 'red.png')], timeout=10000)


def test_taking_songs_off_the_list(page, qtbot, folder):
    add(page, qtbot, folder / 'a.mp3', folder / 'b.mp3', folder / 'bare.wav')
    first, second, third = listed(page)
    page._step_song(1)
    assert page.row is second
    page.take_off(second)
    assert page.row is third
    page.take_off(first)
    page.clear.click()
    assert not page.rows and page.row is None and page.stack.currentIndex() == 0 and page.player.clip is None


@pytest.mark.parametrize('shape', logic.SHAPES)
def test_the_preview_has_the_shape_of_the_video(page, qtbot, folder, shape):
    add(page, qtbot, folder / 'a.mp3')
    page._choose('shape', shape)
    settle(page, qtbot)
    place, (wide, high) = page.preview.place(), logic.SHAPES[shape]
    assert place.width() / place.height() == pytest.approx(wide / high, abs=0.02) and page.preview.width() <= page.width() / 2
    assert (page.preview.image.width(), page.preview.image.height()) == (wide, high)


def test_a_very_long_name_is_shortened_where_it_is_shown(page, qtbot, folder):
    path = samples.song(folder / f'{"Sunday session " * 9}.wav', 1)
    add(page, qtbot, path, folder / 'red.png')
    assert page.row.name.shown_text() != path.name and page.row.name.text() == path.name
    assert page.row.width() <= page.scroll.viewport().width()


def test_many_songs_are_put_in_little_by_little_and_none_is_forgotten(page, qtbot, folder, monkeypatch):
    """Songs are read while their rows are still coming, so what was read may be there first."""
    monkeypatch.setattr(page._coming, '_turn', 0.0)
    monkeypatch.setattr(sound, 'read_song', lambda path, token=None: (_ for _ in ()).throw(MultitoolError(f'{path.stem} is broken')))
    many = [folder / f'song {number}.mp3' for number in range(1, 41)]
    for path in many:
        path.write_bytes(b'x')
    page.accept_files([str(path) for path in many])
    qtbot.waitUntil(lambda: len(page.rows) == 40 and all(row.state == rows.FAILED for row in page.rows.values()), timeout=20000)
    assert [row.song.path.name for row in page.rows.values()] == [path.name for path in many] and page.row is listed(page)[0]
    assert all(str(row.error) == f'{row.song.path.stem} is broken' for row in page.rows.values()) and not page._early
    page.open_row(listed(page)[5])
    page.take_off(listed(page)[5])
    assert page.row.song.path.name == 'song 7.mp3'                  # the one below it
    page.clear_list()
    assert not page.rows and page.row is None and page.stack.currentIndex() == 0


# ----- after a crash -----

def another_start(ctx, qtbot):
    unfinished._at_work.clear()                 # nothing of the app that crashed runs any more
    page = page_module.SongVideoPage(ctx)
    qtbot.addWidget(page)
    page.resize(1000, 640)
    page.show()
    return page


def test_after_a_crash_the_songs_come_back_as_they_were(page, ctx, qtbot, folder, monkeypatch):
    add(page, qtbot, folder / 'a.mp3', folder / 'b.mp3', folder / 'bare.wav')
    first, second, third = page.rows.values()
    first.song.pictures = [Source(folder / 'red.png'), Source(folder / 'lime.png')]
    first.song.start, first.song.end, first.song.fade_out = 1.0, 3.0, 2
    third.song.pictures = [Source(folder / 'lime.png')]
    page._choose('shape', '1:1')
    monkeypatch.setattr(page_module.maker, 'make_all', lambda job, orders, guard, name, tell: tell.ended(second.key, MultitoolError('x')))
    monkeypatch.setattr(unfinished.Work, 'end', lambda self: None)              # the crash: nobody tidies up
    page.press()
    qtbot.waitUntil(lambda: not page.working(), timeout=10000)
    page._choose('shape', '16:9')
    (folder / 'red.png').rename(folder / 'moved.png')
    again = another_start(ctx, qtbot)
    try:
        assert again.offer.isVisible() and again.offer_words.text() == texts.LEFT_SOME.format(count=2, total=3)
        qtbot.mouseClick(again.put_back, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: len(again.rows) == 2, timeout=30000)
        settle(again, qtbot)
        assert [row.song.path.name for row in again.rows.values()] == ['a.mp3', 'bare.wav']
        song = next(iter(again.rows.values())).song
        assert (song.start, song.end, song.fade_out) == (1.0, 3.0, 2) and again.shape.value() == '1:1' == again.look.shape
        assert [one.path.name for one in song.pictures] == ['lime.png']         # the other one is gone
        assert again.job is None and not again.offer.isVisible() and leftover.found() is None
    finally:
        again.shutdown()


def test_an_odd_note_does_no_harm_and_no_thanks_is_final(ctx, qtbot):
    unfinished.begin(leftover.PAGE, ['a.mp3', 'b.mp3'], {'look': 7, 'songs': {'a.mp3': {'pictures': [1], 'start': 'x', 'fade_in': 99}}})
    again = another_start(ctx, qtbot)
    try:
        song = logic.Song('a.mp3')
        assert len(again.before.songs) == 2 and again.before.choice == logic.DEFAULTS
        for one in again.before.songs.values():
            one.onto(song)
            assert (one.pictures, one.fade_in, song.start, song.end) == ((), 0, 0.0, 0.0)
        again.forget.click()
        assert not again.rows and leftover.found() is None
    finally:
        again.shutdown()
