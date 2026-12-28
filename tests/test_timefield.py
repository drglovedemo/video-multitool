"""The time of a mark that can be typed (core/timefield.py)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton, QStackedWidget, QWidget

from core import timefield, timefield_texts as texts
from core.timefield import TimeMark, read
from core.widgets import add_shortcut, tab_focus


@pytest.mark.parametrize('typed, seconds', [
    ('12:30', 750), ('1:02:03.5', 3723.5), ('90', 90), ('0:04,25', 4.25), (' 2 : 05 ', 125), (':30', 30), ('0:07.', 7), ('75:00', 4500), ('.5', 0.5),
    ('', None), ('.', None), ('abc', None), ('12:75', None), ('1:75:00', None), ('-3', None), ('1:2:3:4', None), ('1e3', None),
    ('nan', None), ('٣', None), ('5 s', None)])
def test_what_people_type_as_a_time(typed, seconds):
    assert read(typed) == seconds


@pytest.fixture
def mark(qtbot):
    held = QWidget()
    qtbot.addWidget(held)
    held.resize(300, 120)
    it = TimeMark('Start of part 1', held)
    it.move(40, 40)
    it.set_seconds(62.5, most=1800.0)
    it.got = []
    it.typed.connect(it.got.append)
    it.held = held
    held.show()
    held.activateWindow()
    qtbot.waitExposed(held)
    return it


def write(mark, text):
    QTest.keyClicks(mark.field, text)


@pytest.mark.gui
def test_a_click_makes_the_time_a_field_and_enter_takes_it(mark, app_look, in_language):
    assert mark.text() == '1:02.50' and mark.accessibleName() == 'Start of part 1: 1:02.50' and not mark.editing
    mark.click()
    assert mark.editing and mark.field.hasSelectedText() and mark.field.hasFocus()
    assert mark.held.rect().contains(mark.field.geometry())
    assert mark.field.fontMetrics().horizontalAdvance('30:00.00') < mark.field.contentsRect().width() - 8        # the longest one fits
    write(mark, '12:30')
    QTest.keyClick(mark.field, Qt.Key.Key_Return)
    assert mark.got == [750.0] and not mark.editing


@pytest.mark.gui
def test_a_wrong_time_stays_with_the_reason_and_esc_forgets_it(mark):
    mark.click()
    write(mark, '12:75')
    QTest.keyClick(mark.field, Qt.Key.Key_Return)
    assert mark.editing and mark.field.property('error') and mark.field.toolTip() == texts.WRONG and mark.got == []
    mark.field.selectAll()
    write(mark, '45:00')
    assert not mark.field.property('error')
    QTest.keyClick(mark.field, Qt.Key.Key_Return)
    assert mark.field.toolTip() == texts.TOO_LATE.format(time='30:00.00') and mark.got == []
    QTest.keyClick(mark.field, Qt.Key.Key_Escape)
    assert not mark.editing and mark.got == [] and mark.text() == '1:02.50'
    mark.click()
    assert mark.field.text() == '1:02.50' and not mark.field.property('error')


@pytest.mark.gui
def test_a_click_elsewhere_takes_a_time_and_what_is_none_stays_to_be_seen(mark):
    mark.click()
    write(mark, '5')
    mark.field.clearFocus()
    assert mark.got == [5.0] and not mark.editing
    mark.click()
    mark.field.clearFocus()                             # nothing typed
    assert mark.got == [5.0] and not mark.editing
    mark.click()
    write(mark, 'x')
    mark.field.clearFocus()
    assert mark.got == [5.0] and mark.editing and mark.field.property('error') and mark.field.toolTip() == texts.WRONG
    assert timefield.unsettled(mark.held) == texts.WRONG and mark.field.hasFocus()
    write(mark, '7')                                    # all of it is selected: the next words take its place
    assert timefield.unsettled(mark.held) == '' and mark.got == [5.0, 7.0] and not mark.editing


@pytest.mark.gui
def test_tab_takes_the_time(mark):
    other = QPushButton('Other', mark.held)
    tab_focus(other)
    other.show()
    mark.click()
    write(mark, '9')
    QTest.keyClick(mark.field, Qt.Key.Key_Tab)
    assert mark.got == [9.0] and not mark.editing


@pytest.mark.gui
def test_the_page_can_refuse_a_time_with_its_own_reason(mark):
    mark.check = lambda seconds: 'Taken' if seconds == 20 else ''
    mark.click()
    write(mark, '20')
    QTest.keyClick(mark.field, Qt.Key.Key_Return)
    assert mark.editing and mark.field.toolTip() == 'Taken' and mark.got == []
    assert timefield.unsettled(mark.held) == 'Taken'
    mark.move(80, 60)                                   # the words are elsewhere now: the field stays over them
    assert mark.field.geometry().contains(mark.geometry().center())


@pytest.mark.gui
def test_a_change_of_the_page_takes_the_time_and_keeps_what_is_none(mark, qtbot):
    stack = QStackedWidget()
    qtbot.addWidget(stack)
    stack.addWidget(mark.held)
    stack.addWidget(QWidget())
    stack.show()
    mark.click()
    write(mark, '11')
    stack.setCurrentIndex(1)
    assert mark.got == [11.0] and not mark.editing
    stack.setCurrentIndex(0)
    assert not mark.field.isVisible()
    mark.click()
    write(mark, 'x')
    stack.setCurrentIndex(1)
    assert mark.got == [11.0]
    stack.setCurrentIndex(0)
    assert mark.editing and mark.field.isVisible() and mark.field.property('error') and timefield.unsettled(stack) == texts.WRONG
    mark.held.setParent(None)                           # both close on their own


@pytest.mark.gui
def test_a_click_on_a_button_that_takes_no_keyboard_takes_the_time_first(mark):
    """Save never takes the keyboard: it saved the time from before, with the new one still to be seen in the field."""
    said = []
    save = QPushButton('Save', mark.held)
    tab_focus(save)
    save.setGeometry(200, 80, 80, 30)
    save.clicked.connect(lambda: said.append(list(mark.got)))
    save.show()
    mark.click()
    write(mark, '0:02')
    QTest.mouseClick(mark.field, Qt.MouseButton.LeftButton)
    assert mark.editing and mark.got == []                      # a click in the field itself only moves its cursor
    QTest.mouseClick(save, Qt.MouseButton.LeftButton)
    assert said == [[2.0]] and not mark.editing
    QTest.mouseClick(save, Qt.MouseButton.LeftButton)
    assert mark.got == [2.0]


@pytest.mark.gui
def test_the_pages_keys_wait_while_a_time_is_typed(mark, qtbot):
    pressed = []
    for keys in ('Space', 'I', 'Up', 'Left', 'Delete', 'Esc'):
        add_shortcut(mark.held, keys, lambda keys=keys: pressed.append(keys), what=keys)
    mark.click()
    for key in (Qt.Key.Key_Space, Qt.Key.Key_I, Qt.Key.Key_Up, Qt.Key.Key_Left, Qt.Key.Key_Delete, Qt.Key.Key_Escape):
        QTest.keyClick(mark.field, key)
    assert pressed == [] and not mark.editing
    QTest.keyClick(mark.held, Qt.Key.Key_I)
    assert pressed == ['I']


@pytest.mark.gui
def test_with_the_keyboard_the_focus_comes_back(mark):
    QTest.keyClick(mark.held, Qt.Key.Key_Tab)
    assert mark.hasFocus()
    QTest.keyClick(mark, Qt.Key.Key_Space)
    assert mark.editing
    write(mark, '7')
    QTest.keyClick(mark.field, Qt.Key.Key_Return)
    assert mark.got == [7.0] and mark.hasFocus()


@pytest.mark.gui
def test_a_time_a_little_after_the_end_is_the_end_and_a_hidden_mark_takes_its_field_along(mark):
    mark.set_seconds(1.0, most=4.98)
    mark.click()
    write(mark, '5')
    QTest.keyClick(mark.field, Qt.Key.Key_Return)
    assert mark.got == [4.98]
    mark.click()
    write(mark, '3')
    mark.hide()
    assert not mark.field.isVisible() and mark.got == [4.98]
    assert timefield.LINE == mark.height()


def test_it_is_wide_enough_for_its_figures(qtbot, app_look):
    from PySide6.QtWidgets import QWidget
    page = QWidget()
    qtbot.addWidget(page)
    mark = TimeMark('Start', page)
    page.show()
    for seconds in (1.2, 59.99, 754.5, 3723.45):
        mark.set_seconds(seconds)
        assert mark.width() >= mark.sizeHint().width(), seconds
