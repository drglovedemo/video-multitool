"""The list of Convert: long lists cost no more than short ones, several videos are selected, what was taken out comes back, and what one
does with all results. Tests that count work, not time, keep a long list quick on every computer."""
from __future__ import annotations

import threading
from dataclasses import replace

import pytest
from PySide6.QtCore import QItemSelectionModel, QPoint, Qt
from PySide6.QtGui import QAccessible
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu

from conftest import make_clip
from core import encode, media, moves, page_texts, result as results, strip
from core.toolkit import ToolSpec
from core.widgets import shortcut_text
from tools.convert import listing, logic, rows, texts, ui, videos
from tools.convert.tests.test_page import add, folder, over, page, seen, states   # noqa: F401 (fixtures)

pytestmark = pytest.mark.gui
CTRL, SHIFT, NONE = Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.NoModifier
MANY = 2000


@pytest.fixture(scope='module')
def clip(tmp_path_factory):
    return media.read(make_clip(tmp_path_factory.mktemp('clip') / 'one.mp4', seconds=1))


@pytest.fixture
def fill(page, clip, folder):       # noqa: F811
    """``fill(3)``: so many videos that have been read, without files."""
    def fill(count: int, read: bool = True) -> list:
        paths = [folder / f'{number:04}.mp4' for number in range(count)]
        page._found([(path, ()) for path in paths])
        for path in paths if read else ():
            page._read(path, replace(clip, path=path))
        page._refresh()
        QApplication.processEvents()            # everything has found its place
        return list(page.rows.values())
    return fill


@pytest.fixture
def made(tmp_path):
    """``made(video, 1)``: it is done, and there is a new file."""
    def made(page, video, turn: int):       # noqa: F811
        path = tmp_path / 'new' / f'{video.path.stem} new.mp4'
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b'x')
        page._ended(video.key, encode.Made(path, 1000, 1.0, ()))
        page._refresh()
        assert video.turn == turn
        return path
    return made


def press(page, video, keys=NONE, *, on=None, button=Qt.MouseButton.LeftButton):       # noqa: F811
    """A click on the row of this video, where its frames are, as it comes from the mouse: the window finds out what is there."""
    row = seen(page, video)
    part = on or row.strip
    QTest.mouseClick(part, button, keys, QPoint(part.width() // 2, part.height() // 2))


def named(chosen) -> list[str]:
    return [video.path.stem for video in chosen]


# ---------- a long list costs what a short one does ----------

def counted(monkeypatch, holder, name: str) -> list:
    calls, real = [], getattr(holder, name)

    def count(*args, **more):
        calls.append(args)
        return real(*args, **more)
    monkeypatch.setattr(holder, name, count)
    return calls


def test_only_the_rows_in_sight_are_made_and_worked_out(page, fill, monkeypatch):       # noqa: F811
    page.shown()
    built, asked = counted(monkeypatch, rows.Row, '__init__'), counted(monkeypatch, logic, 'foresee')
    monkeypatch.setattr(type(page.command), 'engine', property(lambda self: object()))
    monkeypatch.setattr(encode, 'plan', lambda *_: encode.Plan)
    monkeypatch.setattr(logic, 'foresee', lambda *args: asked.append(args) or logic.Foreseen(1000))
    fill(MANY)
    in_sight = page.list.height() // page.list.row_height() + 2
    assert len(page.list.rows) <= in_sight and len(built) <= in_sight
    assert len(asked) <= 2 * in_sight
    bar = page.list.verticalScrollBar()
    for part in range(1, 21):
        bar.setValue(bar.maximum() * part // 20)
        assert len(page.list.rows) <= in_sight
    assert len(built) <= in_sight + 1 and len(asked) <= 24 * in_sight
    assert list(page.rows.values())[-1] in page.list.rows


def test_taking_out_many_brings_the_page_up_to_date_once(page, fill, monkeypatch):       # noqa: F811
    listed = fill(MANY)
    refreshed, resets = counted(monkeypatch, page, '_refresh'), []
    page.list.videos.modelReset.connect(lambda: resets.append(1))
    page.list.choice.disconnect()               # (connected to the real one)
    page.list.choice.connect(page._refresh)
    page._leave(listed[::2], back=True)
    assert len(resets) == 1 and len(refreshed) <= 2 and len(page.rows) == MANY // 2
    page.clear_list()
    assert len(resets) == 2 and len(refreshed) <= 4 and not page.rows and not page.list.rows
    page.undo()
    assert len(resets) == 3 and len(refreshed) <= 7 and len(page.rows) == MANY // 2


def test_reading_many_brings_the_page_up_to_date_now_and_then(page, fill, monkeypatch, clip, qtbot):       # noqa: F811
    fill(300, read=False)
    refreshed = counted(monkeypatch, page, '_refresh')
    page.count_timer.timeout.disconnect()
    page.count_timer.timeout.connect(page._refresh)
    for video in list(page.rows.values()):
        page._read(video.path, replace(clip, path=video.path))
    assert not refreshed and page.count_timer.isActive()
    qtbot.waitUntil(lambda: len(refreshed) == 1, timeout=5000)
    assert set(states(page)) == {videos.READY} and page.command.main.isEnabled()


def test_many_leave_the_queue_in_one_go():
    from tools.convert.tests.test_logic import SimpleNamespace
    queue = logic.Queue(encode.Settings(), 'Converted', None)
    for key in range(MANY):
        queue.add(key, SimpleNamespace(seconds=1.0))
    gone = [key for key in range(MANY) if key % 3]
    queue.take_out(*gone)
    assert queue.total == len(queue._waiting) == MANY - len(gone)
    queue.take_out(*range(MANY))
    assert queue.total == 0


def test_what_is_out_of_sight_changes_without_any_work_on_the_page(page, fill):       # noqa: F811
    listed = fill(100)
    last = listed[-1]
    last.set_state(videos.WORKING)
    last.moved(40, 10)
    assert last not in page.list.rows
    page.list.verticalScrollBar().setValue(page.list.verticalScrollBar().maximum())
    assert seen(page, last).how.text() == '40%' and seen(page, last).strip.done == 0.4


def test_pictures_stay_for_a_while_and_go_with_the_list(page, fill, monkeypatch):       # noqa: F811
    monkeypatch.setattr(listing, 'HELD', 5)
    listed = fill(60)
    frames = seen(page, listed[0]).strip.frames
    bar = page.list.verticalScrollBar()
    bar.setValue(page.list.row_height() * 3)
    assert listed[0] not in page.list.rows and page.list._held[listed[0]] is frames
    bar.setValue(0)
    assert seen(page, listed[0]).strip.frames is frames and listed[0] not in page.list._held
    for spot in range(0, bar.maximum(), page.list.row_height()):
        bar.setValue(spot)
    assert len(page.list._held) == 5
    page.clear_list()
    assert not page.list._held and all(row.strip.frames is None for row in page.list._spare)


# ---------- rows ----------

@pytest.mark.parametrize('wide', [400, 961, 1240])
def test_rows_are_as_high_with_the_scroll_bar_as_without(app_look, qtbot, clip, tmp_path, wide):
    """Rows that grew when the bar goes would bring it back, and so on without an end."""
    made = listing.List()
    qtbot.addWidget(made)
    made.resize(wide, 2000)
    made.add([videos.Video(number, tmp_path / f'{number}.mp4') for number in range(5)])
    made.show()
    QApplication.processEvents()
    high = made.row_height()
    seen_ = set()
    for more in range(-30, 30):
        made.resize(wide, 5 * high + more)
        QApplication.processEvents()
        seen_.add((made.verticalScrollBar().maximum() > 0, made.row_height()))
        assert all(row.height() == high and row.strip.height() == rows.strip_height(made.viewport().width(), made._gives())
                   for row in made.rows.values())
    assert seen_ == {(True, high), (False, high)}


def test_each_row_stands_where_the_list_says(page, fill):       # noqa: F811
    listed = fill(40)
    bar = page.list.verticalScrollBar()
    for spot in (0, 7, 333, bar.maximum()):
        bar.setValue(spot)
        for video, row in page.list.rows.items():
            place = page.list.visualRect(page.list.videos.index(listed.index(video), 0))
            assert row.isVisible() and (row.y(), row.height()) == (place.y(), place.height()) and row.name.text() == video.path.name
    bar.setValue(9 * page.list.row_height() + 5)
    top = min(page.list.rows.values(), key=lambda row: row.y()).video
    page.resize(700, 700)                       # narrower: lower rows, and the same video at the top
    QApplication.processEvents()
    assert min(page.list.rows.values(), key=lambda row: row.y()).video in listed[listed.index(top) - 1:listed.index(top) + 2]


def test_a_screen_reader_hears_every_video(page, fill):       # noqa: F811
    listed = fill(50)
    listed[40].set_state(videos.STOPPED)
    model = page.list.videos
    assert model.data(model.index(40, 0), Qt.ItemDataRole.AccessibleTextRole) == texts.ROW_NAME.format(name='0040.mp4', state=texts.STOPPED)
    heard = QAccessible.queryAccessibleInterface(page.list)
    assert heard.text(QAccessible.Text.Name) == texts.LIST_NAME and heard.childCount() == 50
    assert heard.child(40).text(QAccessible.Text.Name).startswith('0040.mp4')
    assert seen(page, listed[0]).accessibleName() == '0000.mp4, Ready'


def test_tab_goes_through_the_current_row_only(page, fill):       # noqa: F811
    listed = fill(4)
    page.list.setCurrentIndex(page.list.videos.index(1, 0))
    stops = {video: [key.focusPolicy() for key in seen(page, video).buttons] for video in listed}
    assert set(stops[listed[1]]) == {Qt.FocusPolicy.TabFocus}
    assert all(set(stops[video]) == {Qt.FocusPolicy.NoFocus} for video in listed if video is not listed[1])
    after, chain = page.list.nextInFocusChain(), []
    while after is not page.list:
        chain.append(after)
        after = after.nextInFocusChain()
    cross = seen(page, listed[1]).cross
    assert chain.index(cross) < chain.index(page.result.show_button)        # as the page is read


def test_the_keyboard_stays_in_the_list_when_its_row_goes_out_of_sight(page, fill):       # noqa: F811
    page.window().activateWindow()
    listed = fill(60)
    page.list.setCurrentIndex(page.list.videos.index(0, 0))
    seen(page, listed[0]).cross.setFocus()
    page.list.verticalScrollBar().setValue(page.list.verticalScrollBar().maximum())
    assert QApplication.focusWidget() is page.list


# ---------- several are selected ----------

def test_clicks_select_rows(page, fill):       # noqa: F811
    one, two, three, four = fill(4)
    press(page, two)
    assert page.list.chosen() == [two]
    press(page, four, SHIFT)
    assert page.list.chosen() == [two, three, four]
    press(page, three, CTRL)
    assert page.list.chosen() == [two, four]
    press(page, one, on=seen(page, one).facts)          # on its words, too
    assert page.list.chosen() == [one]
    assert page.count.text() == texts.COUNT_CHOSEN.format(count=1, total=4, size=page.count.text().split(', ')[1])
    QTest.keyClick(page.list, Qt.Key.Key_A, CTRL)
    assert page.list.chosen() == [one, two, three, four]
    QTest.keyClick(page.list, Qt.Key.Key_Escape)
    assert not page.list.chosen() and ' of ' not in page.count.text()


def test_the_arrows_and_shift_select_too_and_letters_do_not(page, fill):       # noqa: F811
    listed = fill(5)
    page.list.setFocus()
    press(page, listed[0])
    QTest.keyClick(page.list, Qt.Key.Key_Down)
    QTest.keyClick(page.list, Qt.Key.Key_Down, SHIFT)
    assert page.list.chosen() == listed[1:3] and page.list.shows_focus()
    QTest.keyClick(page.list, Qt.Key.Key_0)
    assert page.list.chosen() == listed[1:3]


def test_delete_takes_out_all_that_are_selected(page, fill):       # noqa: F811
    page.window().activateWindow()
    one, two, three, four, five = fill(5)
    press(page, two)
    press(page, four, CTRL)
    page.list.setFocus()
    QTest.keyClick(page.list, Qt.Key.Key_Delete)
    assert list(page.rows.values()) == page.list.videos.shown == [one, three, five]
    assert not page.list.chosen() and page.list.focused() is three      # the next one can go too
    QTest.keyClick(page.list, Qt.Key.Key_Delete)
    assert list(page.rows.values()) == [one, five]


def test_a_cross_takes_out_its_own_row_whatever_is_selected(page, fill):       # noqa: F811
    one, two, three = fill(3)
    press(page, one)
    seen(page, three).cross.click()
    assert list(page.rows.values()) == [one, two] and page.list.chosen() == [one]


def test_the_main_button_says_how_many(app_look, page, fill, made):       # noqa: F811
    page.resize(1300, 700)
    said = page.command.main
    assert said.text() == texts.CONVERT and not said.isEnabled()
    one, two, three = fill(3)
    assert said.text() == 'Convert 3 videos' and said.isEnabled()
    press(page, two)
    assert said.text() == 'Convert 1 video'
    page.list.clearSelection()
    one.made_with = logic.way_of(page.command.choice)
    made(page, one, 1)
    assert said.text() == 'Convert 2 videos'            # one is done already
    page.command._set('preset', logic.PHONE)
    assert said.text() == 'Convert 3 videos'            # not like this
    for wide in range(1300, 700, -20):                  # less room: less of it, and never cut
        page.command.resize(wide, 60)
        words = said.fontMetrics().horizontalAdvance(said.text())
        assert said.text() in ('Convert 3 videos', 'Convert 3', 'Convert') and said.accessibleName() == 'Convert 3 videos'
        assert words + page.command.line.sizeHint().width() - said.sizeHint().width() < wide or said.text() == 'Convert'
    assert said.text() == 'Convert'


def test_convert_makes_the_selected_ones_also_those_that_are_done(page, qtbot, folder):       # noqa: F811
    one, two = add(page, qtbot, *(make_clip(folder / f'{name}.mp4', seconds=1) for name in ('one', 'two')))
    press(page, one)
    page.press()
    over(page, qtbot)
    assert states(page) == [videos.DONE, videos.READY]
    first = one.made.path
    page.press()                                        # still selected: once more
    over(page, qtbot)
    assert one.made.path != first and first.is_file() and one.made.path.is_file() and two.state == videos.READY
    page.list.clearSelection()
    page.press()
    over(page, qtbot)
    assert states(page) == [videos.DONE, videos.DONE]


def test_the_menu_is_about_all_that_are_selected(page, fill, made, monkeypatch):       # noqa: F811
    one, two, three = fill(3)
    started = []
    monkeypatch.setattr(page, 'start', lambda chosen, **_: started.append(chosen))

    def entries(*chosen):
        menu = page._menu(list(chosen), QPoint(0, 0))
        menu.close()
        return {action.text(): action for action in menu.actions() if action.text()}
    both = entries(one, two)
    assert 'Convert 2 videos' in both and 'Details…' not in both and texts.SHOW_ORIGINAL not in both
    both['Convert 2 videos'].trigger()
    for turn, video in enumerate((one, two), 1):
        made(page, video, turn)
    assert list(entries(one, two))[0] == page_texts.OPEN_FOLDER
    entries(one)[texts.CONVERT_AGAIN].trigger()
    assert started == [[one, two], [one]]
    entries(one, three)[texts.TAKE_OFF].trigger()
    assert list(page.rows.values()) == [two]


def test_a_right_click_selects_and_opens_the_menu(page, fill, monkeypatch):       # noqa: F811
    one, two = fill(2)
    shown = []
    monkeypatch.setattr(QMenu, 'popup', lambda menu, *_: shown.append(menu))
    press(page, two, button=Qt.MouseButton.RightButton)
    page.list.customContextMenuRequested.emit(QPoint(10, 10))
    assert page.list.chosen() == [two] and len(shown) == 1
    assert not page.list.viewport().acceptDrops()       # files held over it are the window's matter


# ---------- Undo ----------

def test_what_was_taken_out_comes_back_where_it_was(page, fill, ctx):       # noqa: F811
    said = []
    ctx.bus.message.connect(said.append)
    listed = fill(6)
    one, two, three, four, five, six = listed
    page._leave([two, five], back=True)
    page.take_off(one)
    assert said[-1] == texts.TAKEN_OFF.format(count=1, keys=shortcut_text('Ctrl+Z'))
    page.clear_list()
    assert not page.rows and page.empty.isVisibleTo(page)
    page.undo()
    assert list(page.rows.values()) == [three, four, six] and not page.empty.isVisibleTo(page)
    page.undo()
    page.undo()
    assert list(page.rows.values()) == page.list.videos.shown == listed and set(states(page)) == {videos.READY}
    assert [page.rows[key].key for key in page.rows] == list(page.rows)
    page.undo()                                         # nothing is left: nothing happens
    page.redo()
    assert list(page.rows.values()) == [one, three, four, six]
    page.redo()
    page.redo()
    page.redo()
    assert not page.rows


def test_undo_after_the_same_video_was_added_again(page, fill, folder):       # noqa: F811
    one, two = fill(2)
    page.clear_list()
    page._found([(one.path, ())])
    page.undo()
    assert named(page.rows.values()) == ['0001', '0000'] or named(page.rows.values()) == ['0000', '0001']
    assert len(page.list.videos.shown) == 2 and one not in page.rows.values()


def test_what_was_done_is_still_done_after_undo(page, fill, made):       # noqa: F811
    one, two = fill(2)
    path = made(page, one, 1)
    page.clear_list()
    assert not page.done.isVisibleTo(page)
    page.undo()
    assert one.state == videos.DONE and page.result.paths == [path] and page.done.isVisibleTo(page)


def test_of_a_long_list_what_was_read_is_read_again(page, qtbot, folder, monkeypatch):       # noqa: F811
    monkeypatch.setattr(ui, 'READ_KEPT', 1)
    listed = add(page, qtbot, *(make_clip(folder / f'{name}.mp4', seconds=1) for name in ('one', 'two')))
    page.clear_list()
    assert all(video.clip is None for video in listed)
    page.undo()
    assert list(page.rows.values()) == listed and states(page) == [videos.READING] * 2
    qtbot.waitUntil(lambda: states(page) == [videos.READY] * 2 and page._reading == 0, timeout=20000)


def test_a_video_taken_out_while_it_is_read_comes_back_read(page, fill, clip, folder):       # noqa: F811
    one, two = fill(2, read=False)
    page.take_off(one)
    page._read(one.path, replace(clip, path=one.path))
    page.undo()
    assert states(page) == [videos.READY, videos.READING] and not page._reading


def test_undo_while_it_works_puts_them_back_into_the_queue(page, qtbot, folder, monkeypatch):       # noqa: F811
    go, real = threading.Event(), encode.make

    def make(*args, cancel, **more):
        while not go.wait(0.01):
            cancel.check()
        return real(*args, cancel=cancel, **more)
    monkeypatch.setattr(encode, 'make', make)
    listed = add(page, qtbot, *(make_clip(folder / f'{name}.mp4', seconds=1) for name in ('one', 'three', 'two')))
    page.press()
    qtbot.waitUntil(lambda: listed[0].state == videos.WORKING, timeout=10000)
    page._leave(listed[:2], back=True)                  # the one at work, and one that waits
    qtbot.waitUntil(lambda: listed[2].state == videos.WORKING, timeout=10000)
    assert page.queue.total == 1
    page.undo()
    assert states(page) == [videos.WAITING, videos.WAITING, videos.WORKING] and page.queue.total == 3
    go.set()
    over(page, qtbot)
    assert states(page) == [videos.DONE] * 3 and page.job.message == texts.SUMMARY.format(count=3)


def test_the_way_back_does_not_grow_without_an_end(page, fill, monkeypatch):       # noqa: F811
    monkeypatch.setattr(ui, 'MOST_KEPT', 5)
    listed = fill(9)
    page._leave(listed[:4], back=True)
    page._leave(listed[4:8], back=True)
    page.undo()
    page.undo()
    assert list(page.rows.values()) == listed[4:]


# ---------- all results ----------

@pytest.fixture
def bus(ctx):
    ctx.bus.tools = [ToolSpec(id=name, title=name.title(), order=10, widget='', accepts=('video',)) for name in ('convert', 'player', 'trim')]
    ctx.bus.sent = []
    ctx.bus.receiver = lambda target, paths, play=False: ctx.bus.sent.append((target, paths, play))
    return ctx.bus


def test_the_line_under_the_list_is_about_all_results_or_the_selected_ones(page, fill, made, bus, monkeypatch):       # noqa: F811
    shown = []
    monkeypatch.setattr(results, 'show_file', lambda path, _parent: shown.append(path))
    one, two, three, four = fill(4)
    assert not page.done.isVisibleTo(page)
    second, first, third = made(page, two, 1), made(page, one, 2), made(page, three, 3)
    line = page.result
    assert page.done.isVisibleTo(page) and line.paths == [first, second, third] and line.text().startswith('3 done')
    assert line.send_button.text() == page_texts.SEND_ALL.format(count=3) == line.send_button.accessibleName()
    line.play_button.click()
    line.send_button.menu.actions()[-1].trigger()
    line.show_button.click()
    everything = [str(path) for path in (first, second, third)]
    assert bus.sent == [('player', everything, True), ('trim', everything, False)] and shown == [third]     # the newest
    press(page, one)
    press(page, two, CTRL)
    assert line.paths == [first, second] and line.send_button.text() == page_texts.SEND_CHOSEN.format(count=2)
    line.show_button.click()
    assert shown[-1] == first                           # the newest of these
    press(page, four)                                   # nothing was made of it: all of them again
    assert line.paths == [first, second, third] and line.send_button.text() == page_texts.SEND_ALL.format(count=3)
    page.take_off(three)
    page.take_off(two)
    assert line.paths == [first] and line.send_button.text() == page_texts.SEND_TO and line.show_button.text() == page_texts.SHOW_FILE


def test_a_double_click_and_enter_play_the_new_file_or_the_original(page, fill, made, bus):       # noqa: F811
    one, two = fill(2)
    for video in (one, two):
        video.path.write_bytes(b'x')
    new = made(page, one, 1)
    strip_ = seen(page, two).strip
    QTest.mouseClick(strip_, Qt.MouseButton.LeftButton)
    QTest.mouseDClick(strip_, Qt.MouseButton.LeftButton)
    QTest.mouseRelease(strip_, Qt.MouseButton.LeftButton)       # (it leaves the button down)
    assert bus.sent == [('player', [str(two.path)], True)]
    QTest.keyClick(page.list, Qt.Key.Key_A, CTRL)
    QTest.keyClick(page.list, Qt.Key.Key_Return)
    assert bus.sent[1:] == [('player', [str(new), str(two.path)], True)]


# ---------- movement ----------

def test_rows_glide_and_nothing_is_left_over_the_page(page, fill, monkeypatch, qtbot):       # noqa: F811
    from core import motion
    monkeypatch.setenv(motion.ENV, 'on')
    listed = fill(30)
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=8000)
    page._leave(listed[1:3], back=True)
    assert id(page.list) in moves._sheets
    page.undo()
    seen(page, listed[0]).changed()
    page.list.verticalScrollBar().setValue(500)
    page.clear_list()
    page.undo()
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=8000)
    assert list(page.rows.values()) == listed and page.list.rows


def test_a_row_in_motion_that_gets_another_video_stops_at_once(page, fill, monkeypatch):       # noqa: F811
    from core import motion
    monkeypatch.setenv(motion.ENV, 'on')
    listed = fill(60)
    row = seen(page, listed[0])
    listed[0].set_state(videos.STOPPED)
    page.list.verticalScrollBar().setValue(page.list.verticalScrollBar().maximum())
    assert id(row) not in moves._sheets
    strip.stop_all()


def test_the_selection_stays_when_others_come_and_go(page, fill, folder):       # noqa: F811
    one, two, three = fill(3)
    page.list.selectionModel().select(page.list.videos.index(2, 0), QItemSelectionModel.SelectionFlag.Select)
    page.take_off(one)
    page._found([(folder / 'late.mp4', ())])
    assert page.list.chosen() == [three]
    page.undo()
    assert page.list.chosen() == [three] and page.list.videos.shown[:3] == [one, two, three]
