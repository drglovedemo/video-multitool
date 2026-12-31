"""Undo and redo of the list, the list that is kept for the next start, and what the button says meanwhile."""
import shutil
import threading

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QShortcut

from core import unfinished
from tools.join import leftover, plan, texts
from tools.join.ui import JoinPage, remembered

from .helpers import flashing


@pytest.fixture(scope='module')
def clips(tmp_path_factory):
    folder = tmp_path_factory.mktemp('clips')
    return [flashing(folder / f'{name}.mp4', 1.2) for name in ('a', 'b', 'c')]


@pytest.fixture
def pages(ctx, qtbot):
    """Pages one after the other, as after closing and starting the app."""
    made = []

    def another():
        page = JoinPage(ctx)
        qtbot.addWidget(page)
        page.resize(960, 640)
        page.show()
        made.append(page)
        return page
    yield another
    for page in made:
        page.shutdown()


def wait(page, qtbot):
    qtbot.waitUntil(lambda: not len(page._coming) and all(row.ready or row.error for row in page.list.rows)
                    and not page._soon.isActive(), timeout=20000)


def add(page, qtbot, paths):
    count = len(page.list.rows) + len(paths)
    assert page.accept_files(paths) is None
    qtbot.waitUntil(lambda: len(page.list.rows) == count, timeout=20000)
    wait(page, qtbot)


def names(page) -> list[str]:
    return [row.path.stem for row in page.list.rows]


def test_every_change_of_the_list_can_be_taken_back(pages, qtbot, clips, monkeypatch):
    page = pages()
    add(page, qtbot, clips[:2])
    add(page, qtbot, clips[2:])
    reads = []
    real = plan.look
    monkeypatch.setattr(plan, 'look', lambda path, **more: reads.append(path) or real(path, **more))
    page.list.rows[0].down.click()
    assert names(page) == ['b', 'a', 'c']
    page.take_off(page.list.rows[1])
    page.add_again(page.list.rows[0])
    assert names(page) == ['b', 'b', 'c']
    page.undo()
    assert names(page) == ['b', 'c']
    page.undo()
    assert names(page) == ['b', 'a', 'c'] and page.list.rows[1].ready and page.decision.how == plan.COPY
    assert [row.number for row in page.list.rows] == [1, 2, 3]
    page.undo()
    assert names(page) == ['a', 'b', 'c']
    page.undo()
    assert names(page) == ['a', 'b']                        # the second adding
    page.redo()
    page.redo()
    assert names(page) == ['b', 'a', 'c'] and not reads     # what was read before is not read again
    keys = {shortcut.key().toString() for shortcut in page.findChildren(QShortcut)}
    assert {'Ctrl+Z', 'Ctrl+Y', 'Ctrl+Shift+Z'} <= keys


def test_clearing_is_said_and_taken_back(pages, qtbot, ctx, clips):
    page = pages()
    add(page, qtbot, clips[:2])
    said = []
    ctx.bus.message.connect(said.append)
    page.clear_list()
    assert not page.list.rows and page.empty.isVisible() and said[-1].startswith(texts.CLEARED.split('{')[0])
    page.undo()
    assert names(page) == ['a', 'b'] and not page.empty.isVisible() and page.main.isEnabled()
    page.redo()
    assert not page.list.rows


def test_no_undo_while_joining(pages, qtbot, clips, monkeypatch):
    page = pages()
    add(page, qtbot, clips[:2])
    monkeypatch.setattr(page, 'working', lambda: True)
    page.undo()
    assert names(page) == ['a', 'b']


def test_the_button_says_how_many_it_joins_also_while_they_are_read(pages, qtbot, clips, monkeypatch):
    page = pages()
    assert page.main.text() == texts.JOIN
    wait_here = threading.Event()
    real = plan.look
    monkeypatch.setattr(plan, 'look', lambda path, **more: wait_here.wait(10) and real(path, **more))
    page.accept_files(clips)
    try:
        qtbot.waitUntil(lambda: len(page.list.rows) == 3)
        assert page.main.text() == texts.JOB_JOIN.format(count=3) and not page.main.isEnabled()
    finally:
        wait_here.set()
    wait(page, qtbot)
    assert page.main.text() == texts.JOB_JOIN.format(count=3) and page.main.isEnabled()
    page.take_off(page.list.rows[0])
    page.take_off(page.list.rows[0])
    assert page.main.text() == texts.JOIN and not page.main.isEnabled()


def test_rows_still_to_come_count_and_hold_the_button(pages, qtbot, clips, monkeypatch):
    """A long list comes in groups: the button counts all of them, and does nothing until all are there."""
    page = pages()
    add(page, qtbot, clips[:2])
    monkeypatch.setattr(type(page._coming), '__len__', lambda self: 5)
    page._show()
    assert page.main.text() == texts.JOB_JOIN.format(count=7) and not page.main.isEnabled()


def test_the_list_and_its_order_are_there_at_the_next_start(pages, qtbot, clips):
    first = pages()
    add(first, qtbot, [clips[2], clips[0]])
    add(first, qtbot, [clips[2]])                           # a clip may be in it twice
    first.list.rows[0].down.click()
    first.choose_size((320, 180))
    first.shutdown()
    again = pages()
    wait(again, qtbot)
    assert names(again) == ['a', 'c', 'c'] and again.main.text() == texts.JOB_JOIN.format(count=3) and again.job is None
    again.undo()
    assert names(again) == ['a', 'c', 'c']                  # no way back to the empty page it began with
    again.clear_list()                                      # one click, and the next start begins empty
    again.shutdown()
    assert not pages().list.rows


def test_new_files_go_behind_the_list_of_the_last_start(pages, qtbot, clips, ctx):
    ctx.settings.update_section('join', clips=[str(clips[0])], size=[])
    page = JoinPage(ctx)
    qtbot.addWidget(page)                                   # not shown yet: a file sent from another page
    page.accept_files([clips[1]])
    qtbot.waitUntil(lambda: len(page.list.rows) == 2, timeout=20000)
    assert names(page) == ['a', 'b']
    page.shutdown()


def test_a_file_that_is_gone_stays_in_the_list_and_says_so(pages, qtbot, clips, tmp_path):
    here = shutil.copyfile(clips[0], tmp_path / 'stays.mp4')
    gone = shutil.copyfile(clips[0], tmp_path / 'leaves.mp4')
    first = pages()
    add(first, qtbot, [here, gone])
    first.shutdown()
    gone.unlink()
    again = pages()
    wait(again, qtbot)
    row = again.list.rows[1]
    assert names(again) == ['stays', 'leaves'] and str(row.error) == texts.GONE
    assert not again.main.isEnabled() and again.result.text() == texts.SOME_GONE
    shutil.copyfile(clips[0], gone)                         # the drive is back: it is read at the next start
    again.shutdown()
    third = pages()
    wait(third, qtbot)
    assert all(row.ready for row in third.list.rows)


def test_odd_settings_are_left_out():
    assert remembered({'clips': 'a.mp4', 'size': [1]}) == ([], None)
    assert remembered({'clips': ['a.mp4', 3, ''], 'size': [320, 180]}) == (['a.mp4'], (320, 180))


def crash():
    unfinished._at_work.clear()


def test_after_a_crash_the_offer_comes_in_place_of_the_kept_list(pages, qtbot, ctx, clips):
    listed = [str(path) for path in clips[:2]]
    ctx.settings.update_section('join', clips=listed, size=[])
    leftover.begin(listed, None)
    crash()
    page = pages()
    assert not page.list.rows and page.offer.isVisible()
    qtbot.mouseClick(page.put_back, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: len(page.list.rows) == 2, timeout=20000)
    wait(page, qtbot)
    assert names(page) == ['a', 'b']


def test_no_thanks_also_forgets_the_kept_list(pages, ctx, clips):
    listed = [str(path) for path in clips[:2]]
    ctx.settings.update_section('join', clips=listed, size=[])
    leftover.begin(listed, None)
    crash()
    page = pages()
    page.forget.click()
    page.shutdown()
    assert not pages().list.rows
