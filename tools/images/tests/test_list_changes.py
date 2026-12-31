"""Undo and redo of the list, and its right-click menu."""
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QShortcut

from core import page_texts
from tools.images import texts
from tools.images.ui import RESULT, ImagesPage

from .test_page import listed, settle


@pytest.fixture
def page(qtbot, ctx):
    made = ImagesPage(ctx)
    qtbot.addWidget(made)
    made.resize(1100, 700)
    made.show()
    yield made
    for job in ctx.jobs.active():
        job.cancel()
    made.shutdown()


def names(page) -> list[str]:
    return [page.tree.topLevelItem(at).text(0) for at in range(page.tree.topLevelItemCount())]


def test_what_was_taken_out_comes_back_and_goes_again(qtbot, tmp_path, page):
    listed(qtbot, page, tmp_path)
    before = names(page)
    row = list(page.rows.values())[1]
    row.item.setSelected(True)
    page.remove_selected()
    assert names(page) == before[:1] + before[2:]
    page.undo()
    assert names(page) == before and list(page.rows.values())[1] is row and row.info is not None        # not read again
    page.redo()
    assert names(page) == before[:1] + before[2:]


def test_clearing_can_be_taken_back_and_is_said(qtbot, tmp_path, ctx, page):
    listed(qtbot, page, tmp_path)
    before, said = names(page), []
    ctx.bus.message.connect(said.append)
    page.clear_list()
    assert not page.rows and said and said[-1].startswith(texts.CLEARED.split('{')[0])
    page.undo()
    assert names(page) == before and page.main.isEnabled() and page.clear.isEnabled()
    page.undo()                                                     # the adding itself
    assert not page.rows and not page.clear.isEnabled()
    page.redo()
    assert names(page) == before


def test_the_keys(qtbot, tmp_path, page):
    listed(qtbot, page, tmp_path)
    keys = {shortcut.key().toString() for shortcut in page.findChildren(QShortcut)}
    assert {'Ctrl+Z', 'Ctrl+Y', 'Ctrl+Shift+Z'} <= keys


def test_no_undo_while_converting(qtbot, tmp_path, page):
    listed(qtbot, page, tmp_path)
    page.converting = True
    page.undo()
    assert page.rows
    page.converting = False


def test_taking_out_while_the_list_is_read_loses_nothing(qtbot, tmp_path, page):
    from tools.images.tests.scenes import samples
    folder = samples(tmp_path)
    page.accept_files([folder])
    qtbot.waitUntil(lambda: page.tree.topLevelItemCount() == 5)
    page.clear_list()
    settle(qtbot, page)
    page.undo()
    qtbot.waitUntil(lambda: len(page.ready()) == 4)


def spot(page, row):
    return page.tree.visualItemRect(row.item).center()


def said(menu) -> list[str]:
    return [action.text() for action in menu.actions() if not action.isSeparator()]


def test_the_menu_of_a_picture_that_waits(qtbot, tmp_path, page):
    listed(qtbot, page, tmp_path)
    row = next(iter(page.rows.values()))
    menu = page._menu(spot(page, row))
    assert said(menu)[0] == page_texts.SHOW_FILE and texts.REMOVE in said(menu) and row.item.isSelected()
    menu.close()
    for other in page.rows.values():
        other.item.setSelected(True)
    menu = page._menu(spot(page, row))
    assert page_texts.SHOW_FILE not in said(menu) and texts.REMOVE in said(menu)
    next(action for action in menu.actions() if action.text() == texts.REMOVE).trigger()
    assert not page.rows


def test_the_menu_of_a_converted_picture(qtbot, tmp_path, page):
    listed(qtbot, page, tmp_path)
    page.start()
    settle(qtbot, page)
    row = next(row for row in page.rows.values() if row.result is not None)
    assert row.item.text(RESULT)
    menu = page._menu(spot(page, row))
    assert said(menu)[0] == page_texts.SHOW_FILE and texts.SHOW_ORIGINAL in said(menu) and page_texts.COPY in said(menu)
    menu.close()


def test_no_menu_beside_the_rows(qtbot, tmp_path, page):
    from PySide6.QtCore import QPoint
    listed(qtbot, page, tmp_path)
    page.tree.clearSelection()
    page.tree.setCurrentItem(None)
    assert page._menu(QPoint(5, page.tree.viewport().height() - 2)) is None
