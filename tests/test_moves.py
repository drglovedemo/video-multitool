"""Changes on the pages seen as movements (core/moves.py): the page itself is right from the first moment, whatever is still moving over
it; interrupted, scrolled, typed into, built again half-way; and nothing is left over."""
from __future__ import annotations

import gc

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QApplication, QLabel, QLineEdit, QListWidget, QMainWindow, QPushButton, QScrollArea, QStackedWidget,
                               QStyledItemDelegate, QVBoxLayout, QWidget)

from core import motion, moves

pytestmark = pytest.mark.gui


@pytest.fixture
def moving(monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')


@pytest.fixture
def page(qtbot):
    holder = QWidget()
    lines = QVBoxLayout(holder)
    holder.rows = [QPushButton(f'Row {number}') for number in range(4)]
    for row in holder.rows:
        lines.addWidget(row)
    lines.addStretch()
    holder.resize(400, 300)
    qtbot.addWidget(holder)
    holder.show()
    QTest.qWait(20)
    return holder


def at_rest(qtbot):
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets and not moves.ghosts, timeout=5000)
    QApplication.sendPostedEvents(None, 52)             # what is to be deleted goes now (QEvent.DeferredDelete)


def sheets(widget):
    return [child for child in widget.findChildren(QWidget) if isinstance(child, (moves._Sheet, moves._Ghost))]


def first_row_goes(page):
    with moves.change(page, lambda: moves.parts(page)):
        page.rows[0].hide()


def test_the_page_is_right_at_once_and_its_picture_moves_over_it(page, qtbot, moving):
    was = page.rows[1].geometry()
    first_row_goes(page)
    qtbot.waitUntil(lambda: motion.running(moves._sheets[id(page)], 'change') is not None, timeout=2000)
    assert page.rows[0].isHidden() and page.rows[1].y() < was.y()                   # there already
    sheet = moves._sheets[id(page)]
    assert sheet.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)     # a click goes to the page
    assert sheet.testAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)              # else all under it is painted for every picture
    at_rest(qtbot)
    assert sheets(page) == []


def test_a_click_half_way_reaches_what_is_there_now(page, qtbot, moving):
    pressed = []
    page.rows[1].clicked.connect(lambda: pressed.append(1))
    first_row_goes(page)
    QTest.qWait(30)
    assert page.childAt(page.rows[1].geometry().center()) is page.rows[1]
    page.rows[1].click()
    assert pressed == [1]


def test_a_change_on_top_of_a_change_goes_on_from_what_is_seen(page, qtbot, moving):
    first_row_goes(page)
    qtbot.waitUntil(lambda: moves._sheets[id(page)]._part > 0.3, timeout=2000)
    sheet = moves._sheets[id(page)]
    name = id(page.rows[1])
    seen = sheet.places_now()[name]
    with moves.change(page, lambda: moves.parts(page)):
        page.rows[0].show()
    sheet.go()
    assert moves._sheets[id(page)] is sheet and abs(sheet.old[name].y() - seen.y()) <= 12     # no jump back to where it began
    at_rest(qtbot)
    assert not page.rows[0].isHidden() and sheets(page) == []


def test_the_same_change_again_does_not_start_it_afresh(page, qtbot, moving):
    first_row_goes(page)
    qtbot.waitUntil(lambda: moves._sheets[id(page)]._part > 0.2, timeout=2000)
    part = moves._sheets[id(page)]._part
    first_row_goes(page)
    moves._sheets[id(page)].go()
    assert moves._sheets[id(page)]._part >= part


def test_switched_off_there_is_never_a_sheet(page):
    first_row_goes(page)
    assert not moves._sheets and sheets(page) == [] and page.rows[0].isHidden() and motion.at_rest()


@pytest.mark.parametrize('unseen', ['hidden', 'mouse'])
def test_nothing_moves_that_nobody_sees_or_that_the_hand_holds(page, moving, monkeypatch, unseen):
    if unseen == 'hidden':
        page.hide()
    else:
        monkeypatch.setattr(QApplication, 'mouseButtons', staticmethod(lambda: Qt.MouseButton.LeftButton))
    first_row_goes(page)
    assert not moves._sheets


def test_something_that_goes_wrong_inside_leaves_no_picture_behind(page, qtbot, moving):
    with pytest.raises(ValueError):
        with moves.change(page):
            raise ValueError
    assert not moves._sheets
    at_rest(qtbot)


def test_the_box_that_is_typed_in_is_never_covered(page, qtbot, moving):
    box = QLineEdit()
    page.layout().insertWidget(0, box)
    page.activateWindow()
    box.setFocus()
    qtbot.waitUntil(box.hasFocus, timeout=2000)
    QTest.qWait(20)
    with moves.change(page, lambda: moves.parts(page)):
        page.rows[3].hide()
    moves._sheets[id(page)].go()
    assert not moves._sheets[id(page)].mask().contains(box.geometry().center())
    assert moves._sheets[id(page)].mask().contains(page.rows[1].geometry().center())


def test_a_new_size_ends_it_at_once(page, qtbot, moving):
    first_row_goes(page)
    QTest.qWait(30)
    page.resize(500, 300)
    assert not moves._sheets


def test_scrolling_and_choosing_end_it_at_once(qtbot, moving):
    view = QListWidget()
    view.addItems([str(number) for number in range(80)])
    view.resize(200, 200)
    qtbot.addWidget(view)
    view.show()
    QTest.qWait(20)
    for act in (lambda: view.verticalScrollBar().setValue(300), lambda: view.setCurrentRow(4)):
        with moves.change(view):
            view.takeItem(0)
        QTest.qWait(30)
        assert moves._sheets
        act()
        assert not moves._sheets


def test_a_list_that_is_built_again_during_the_change(page, qtbot, moving):
    """Its scroll bar was touched after it was gone: the app was gone too."""
    area = QScrollArea()
    page.layout().addWidget(area)
    QTest.qWait(20)
    with moves.change(page, lambda: moves.parts(page)):
        area.setParent(None)
        area.deleteLater()
        page.layout().addWidget(QScrollArea())
        QApplication.sendPostedEvents(None, 52)
    gc.collect()
    at_rest(qtbot)


def test_what_the_window_painted_last_is_what_a_new_picture_would_show(page, moving):
    page.rows[2].setText('Changed a moment ago')
    assert moves.as_it_was(page) == moves.picture_of(page)
    assert moves.as_it_was(page.rows[2]) == moves.picture_of(page.rows[2])


def test_parts_of_a_page_with_a_size_of_its_own(page, qtbot, moving):
    page.size = 'a control that Join calls so'
    first_row_goes(page)
    at_rest(qtbot)


def test_turn_and_show(page, qtbot, moving):
    stack = QStackedWidget()
    stack.addWidget(QLabel('one'))
    stack.addWidget(QLabel('two'))
    page.layout().addWidget(stack)
    QTest.qWait(20)
    moves.turn(stack, 1)
    moves.show(page.rows[0], False)
    assert stack.currentIndex() == 1 and page.rows[0].isHidden()
    moves.show(page.rows[0], True)
    assert not page.rows[0].isHidden()
    at_rest(qtbot)
    assert sheets(page) == [] and page.rows[0].graphicsEffect() is None


def test_a_row_below_is_scrolled_to_and_one_in_sight_is_left(qtbot, moving):
    view = QListWidget()
    view.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
    view.addItems([str(number) for number in range(80)])
    view.resize(200, 200)
    qtbot.addWidget(view)
    view.show()
    QTest.qWait(20)
    moves.scroll_to_row(view, view.model().index(1, 0))
    assert view.verticalScrollBar().value() == 0 and motion.at_rest()
    moves.scroll_to_row(view, view.model().index(24, 0))
    assert view.verticalScrollBar().value() < 40            # it goes there, it does not jump
    at_rest(qtbot)
    assert QRect(0, 0, 200, view.viewport().height()).contains(view.visualRect(view.model().index(24, 0)).center())


def test_a_hundred_changes_leave_nothing(page, qtbot, moving):
    first_row_goes(page)
    at_rest(qtbot)
    before = len(page.findChildren(QWidget)), len(QApplication.allWidgets())
    for number in range(100):
        with moves.change(page, lambda: moves.parts(page)):
            page.rows[0].setVisible(bool(number % 2))
        if number % 7 == 0:
            QTest.qWait(5)
    at_rest(qtbot)
    assert (len(page.findChildren(QWidget)), len(QApplication.allWidgets())) == before


def test_a_small_window_fades_only_while_the_app_is_there(qtbot, moving):
    app, small = QMainWindow(), QWidget()
    for window in (app, small):
        qtbot.addWidget(window)
        window.show()
    moves.close_softly(small)
    assert len(moves.ghosts) == 1 and moves.ghosts[0].windowFlags() & Qt.WindowType.WindowTransparentForInput
    at_rest(qtbot)
    app.hide()                              # it is closing: nothing may stay behind on the screen
    moves.close_softly(small)
    assert moves.ghosts == []


def test_a_page_comes_in_and_one_that_is_left_at_once_leaves_nothing(qtbot, moving):
    stack = QStackedWidget()
    stack.resize(300, 200)
    for word in ('one page', 'another'):
        stack.addWidget(QLineEdit(word))
    qtbot.addWidget(stack)
    stack.show()
    QTest.qWait(20)
    moves.open_page(stack, 1)
    sheet = moves._sheets[id(stack)]
    stack.widget(1).setFocus()
    sheet.go()
    assert sheet.mask().isNull()                # no hole in it where the focus is
    moves.open_page(stack, 0)
    assert stack.currentIndex() == 0 and moves._sheets == {id(stack): sheet}
    moves.open_page(stack, 0)                   # the page that is open already: what moves goes on
    assert moves._sheets == {id(stack): sheet}
    at_rest(qtbot)
    assert sheets(stack) == [] and stack.widget(0).graphicsEffect() is None


def test_a_list_that_goes_far_paints_only_the_rows_near_the_start_and_the_end(qtbot, moving):
    painted = set()

    class Rows(QStyledItemDelegate):
        def paint(self, painter, option, index):
            painted.add(index.row())

    view = QListWidget()
    view.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
    view.setItemDelegate(Rows(view))
    view.addItems([str(number) for number in range(3000)])
    view.resize(200, 200)
    qtbot.addWidget(view)
    view.show()
    qtbot.waitUntil(lambda: 0 in painted, timeout=5000)
    page = len(painted)
    for row in (2999, 0):
        painted.clear()
        moves.scroll_to_row(view, view.model().index(row, 0))
        assert motion.running(view.verticalScrollBar(), 'scroll') is not None       # the last stretch is a movement
        at_rest(qtbot)
        assert view.viewport().rect().contains(view.visualRect(view.model().index(row, 0)))
        assert row in painted and len(painted) <= 3 * page + 3


@pytest.mark.parametrize('when', [2, 3])         # on the way there, and at the end of the way
def test_an_error_on_the_way_leaves_no_picture_over_the_page(page, qtbot, moving, when):
    asked = []

    def items():
        asked.append(1)
        if len(asked) == when:
            raise ValueError('made up')
        return moves.parts(page)
    with qtbot.capture_exceptions() as told:
        with moves.change(page, items):
            page.rows[0].hide()
        qtbot.waitUntil(lambda: len(asked) >= when, timeout=5000)
        at_rest(qtbot)
    assert [str(error[1]) for error in told] == ['made up'] and not sheets(page) and page.rows[0].isHidden()
    first = page.rows[1]
    with moves.change(page, lambda: moves.parts(page)):         # the next change moves as ever
        first.hide()
    qtbot.waitUntil(lambda: motion.running(moves._sheets[id(page)], 'change') is not None, timeout=2000)
    at_rest(qtbot)
    assert not sheets(page)
