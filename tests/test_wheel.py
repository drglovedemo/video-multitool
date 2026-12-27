"""The mouse wheel (core/wheel.py): the page goes as far as Qt would let it jump, on its way there."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QLabel, QListWidget, QScrollArea, QTreeWidget, QTreeWidgetItem

from core import motion, wheel

pytestmark = pytest.mark.gui


@pytest.fixture
def page(qtbot, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    area = QScrollArea()
    area.setWidget(QLabel('\n'.join(map(str, range(300)))))
    qtbot.addWidget(area)
    area.resize(200, 300)
    area.show()
    wheel.follow(area)
    return area


def turn(view, notches: float, pixels: int = 0, keys=Qt.KeyboardModifier.NoModifier) -> bool:
    middle = view.viewport().rect().center()
    event = QWheelEvent(QPointF(middle), QPointF(view.viewport().mapToGlobal(middle)), QPoint(0, pixels), QPoint(0, round(120 * notches)),
                        Qt.MouseButton.NoButton, keys, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(view.viewport(), event)
    return event.isAccepted()


def as_far_as_qt(view, monkeypatch, notches) -> int:
    monkeypatch.setenv(motion.ENV, 'off')
    before = view.verticalScrollBar().value()
    turn(view, notches)
    after = view.verticalScrollBar().value()
    view.verticalScrollBar().setValue(before)
    monkeypatch.setenv(motion.ENV, 'on')
    return after


@pytest.mark.parametrize('notches', [-1, -2, -20])
def test_it_goes_as_far_as_qt_would_jump(page, qtbot, monkeypatch, notches):
    bar = page.verticalScrollBar()
    there = as_far_as_qt(page, monkeypatch, notches)
    assert there > 0 and turn(page, notches)
    assert bar.value() == 0                                     # on its way
    qtbot.waitUntil(motion.at_rest, timeout=3000)
    assert bar.value() == there


def test_notch_after_notch_adds_up_and_the_other_way_turns_round(page, qtbot, monkeypatch):
    bar = page.verticalScrollBar()
    one = as_far_as_qt(page, monkeypatch, -1)
    for _ in range(3):
        turn(page, -1)
    qtbot.waitUntil(lambda: bar.value() > one, timeout=3000)
    turn(page, 1)
    qtbot.waitUntil(motion.at_rest, timeout=3000)
    assert bar.value() == 2 * one


def test_at_the_end_the_page_around_it_gets_the_wheel(page, qtbot):
    bar = page.verticalScrollBar()
    bar.setValue(bar.maximum())
    assert not turn(page, -1) and motion.at_rest()
    turn(page, 1)
    turn(page, -1)                                              # still on its way: it stays with this one
    qtbot.waitUntil(motion.at_rest, timeout=3000)
    assert bar.value() == bar.maximum()


def test_a_touchpad_a_fine_wheel_and_the_hand_on_the_bar_are_left_alone(page, qtbot):
    bar = page.verticalScrollBar()
    turn(page, -1, pixels=-40)
    turn(page, -0.25)
    assert motion.running(bar, 'scroll') is None and bar.value() > 0
    turn(page, -3)
    qtbot.wait(30)
    bar.setValue(500)                                           # the bar is dragged meanwhile
    qtbot.waitUntil(motion.at_rest, timeout=3000)
    assert bar.value() == 500


def test_a_list_that_goes_by_rows_stays_as_it_is_and_lists_get_it_from_the_style(qtbot, monkeypatch, app_look):
    monkeypatch.setenv(motion.ENV, 'on')
    rows = QTreeWidget()
    rows.addTopLevelItems([QTreeWidgetItem([str(number)]) for number in range(300)])
    pixels = QListWidget()
    pixels.addItems(list(map(str, range(300))))
    pixels.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
    for view in (rows, pixels):
        qtbot.addWidget(view)
        view.resize(200, 200)
        view.show()
        turn(view, -1)
    assert motion.running(rows.verticalScrollBar(), 'scroll') is None and rows.verticalScrollBar().value() == 3
    assert motion.running(pixels.verticalScrollBar(), 'scroll') is not None
