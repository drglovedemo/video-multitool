"""Drop-downs and menus open out of their own button and never cover it; the mouse wheel changes nothing ."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QComboBox, QMenu, QPushButton, QScrollArea, QTabBar, QToolTip,
                               QVBoxLayout, QWidget)

from core import motion, style
from core.stepper import Stepper
from core.widgets import MenuButton, Segmented, drop_menu

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, app_look, isolated_settings):
    from app.window import MainWindow
    win = MainWindow()
    qtbot.addWidget(win)
    win.build_all()
    win.resize(1100, 760)
    win.show()
    qtbot.waitExposed(win)
    return win


def turn(widget, steps=-1):
    """As Qt does for a real wheel: a widget that does not want it hands it on to what it stands in."""
    while widget is not None:
        middle = QPointF(widget.rect().center())
        event = QWheelEvent(middle, QPointF(widget.mapToGlobal(middle.toPoint())), QPoint(), QPoint(0, 120 * steps),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(widget, event)
        if event.isAccepted() or widget.isWindow():
            return
        widget = widget.parentWidget()


def on_screen(widget) -> QRect:
    return QRect(widget.mapToGlobal(QPoint(0, 0)), widget.size())


def open_list(qtbot, box) -> QRect:
    QTest.mouseClick(box, Qt.MouseButton.LeftButton, pos=box.rect().center())
    qtbot.waitUntil(lambda: box.view().isVisible())
    place = box.view().window().geometry()
    box.hidePopup()
    return place


@pytest.fixture
def page(qtbot, app_look):
    """A drop-down in the middle, one at the bottom right corner of the screen, and a number box, on a page that scrolls."""
    inside, boxes = QWidget(), []
    column = QVBoxLayout(inside)
    for _number in range(2):
        box = QComboBox()
        box.addItems(['One', 'Two', 'Three is longer', 'Four'])
        box.setFixedWidth(90)
        box.setCurrentIndex(2)
        boxes.append(box)
    number = Stepper()
    number.setRange(0, 9)
    number.setValue(5)
    for widget in (*boxes, number):
        column.addWidget(widget)
    column.addSpacing(3000)
    area = QScrollArea()
    qtbot.addWidget(area)
    area.setWidget(inside)
    area.resize(600, 400)
    area.move(60, 60)
    area.show()
    qtbot.waitExposed(area)
    return area, boxes, number


def test_a_list_opens_right_under_its_box_and_shows_long_names_whole(qtbot, page):
    _area, (box, _), _number = page
    place, own = open_list(qtbot, box), on_screen(box)
    assert place.top() == own.bottom() + 1 + style.DROP_GAP and place.left() == own.left()
    words = box.fontMetrics().horizontalAdvance(box.itemText(2))
    assert words < place.width() < words + 80 and own.width() == 90     # as wide as "Three is longer"
    assert not place.intersects(own)


def test_a_list_without_room_below_opens_over_its_box(qtbot, page):
    area, (box, _), _number = page
    screen = area.screen().availableGeometry()
    area.move(60, screen.bottom() - 60)
    QApplication.processEvents()
    place, own = open_list(qtbot, box), on_screen(box)
    assert place.bottom() == own.top() - 1 - style.DROP_GAP and not place.intersects(own)


def test_a_wide_list_at_the_windows_right_edge_ends_with_its_box(qtbot, page):
    area, (box, _), _number = page
    area.resize(130, 400)
    QApplication.processEvents()
    place, own = open_list(qtbot, box), on_screen(box)
    assert place.right() == own.right()


def test_the_wheel_scrolls_the_page_and_changes_no_box(page):
    area, (box, _), number = page
    bar = area.verticalScrollBar()
    turn(box)
    assert box.currentIndex() == 2 and bar.value() > 0           # what is behind the box scrolls
    bar.setValue(0)
    turn(number.box)
    assert number.value() == 5 and bar.value() > 0
    box.setFocus()
    turn(box)
    assert box.currentIndex() == 2                              # not even right after it was used
    number.box.setFocus()
    turn(number.box, 1)
    assert number.value() == 6                                  # a number somebody is working on: as before


def test_every_box_in_the_app_keeps_still_and_opens_out_of_its_box(qtbot, window):
    boxes = window.findChildren(QComboBox)
    assert boxes and window.findChildren(QAbstractSpinBox)
    for box in boxes:
        box.ensurePolished()
        chosen = box.currentIndex()
        turn(box)
        turn(box, 1)
        assert box.currentIndex() == chosen, box.accessibleName()
        assert box.style().styleHint(box.style().StyleHint.SH_ComboBox_Popup, None, box) == 0, box.accessibleName()
    for box in window.findChildren(QAbstractSpinBox):
        box.ensurePolished()
        value = box.text()
        turn(box)
        assert box.text() == value and box.focusPolicy() != Qt.FocusPolicy.WheelFocus
    for choice in window.findChildren(Segmented):
        value = choice.value()
        for button in choice.buttons.values():
            turn(button)
        assert choice.value() == value
    for tabs in window.findChildren(QTabBar):
        tabs.ensurePolished()
        here = tabs.currentIndex()
        turn(tabs)
        assert tabs.currentIndex() == here


def test_a_menu_never_covers_the_button_it_comes_out_of(qtbot, app_look):
    button = QPushButton('More')
    qtbot.addWidget(button)
    screen = button.screen().availableGeometry()
    for top, over in ((100, False), (screen.bottom() - 40, True)):
        button.move(100, top)
        button.show()
        qtbot.waitExposed(button)
        menu = QMenu(button)
        for name in 'abcdef':
            menu.addAction(name)
        drop_menu(menu, button)
        own, place = on_screen(button), menu.geometry()
        menu.close()
        assert not place.intersects(own) and (place.bottom() < own.top()) == over


@pytest.mark.parametrize('align', ['left', 'right'])
def test_a_menu_buttons_menu_is_in_line_with_it(qtbot, app_look, align):
    holder = QWidget()
    qtbot.addWidget(holder)
    button = MenuButton('MP4', 'menu', align=align, parent=holder)
    for name in ('MP4, plays everywhere', 'MKV'):
        button.add_action(name, lambda: None)
    holder.move(200, 200)
    holder.resize(200, 60)
    button.move(60, 10)
    holder.show()
    qtbot.waitExposed(holder)
    qtbot.mousePress(button, Qt.MouseButton.LeftButton)
    own, place = on_screen(button), button.menu.geometry()
    button.menu.close()
    assert place.top() == own.bottom() + 1 + 4 and (place.left() == own.left() if align == 'left' else place.right() == own.right())


def test_a_menu_that_is_filled_as_it_opens_finds_its_place_too(qtbot, app_look):
    button = QPushButton('Add')
    qtbot.addWidget(button)
    screen = button.screen().availableGeometry()
    button.move(400, screen.bottom() - 120)
    button.show()
    qtbot.waitExposed(button)
    menu = QMenu(button)
    menu.addAction('Files')
    menu.aboutToShow.connect(lambda: [menu.addAction(f'A folder with a long name {number}') for number in range(6)])
    drop_menu(menu, button, right=True)
    own, place = on_screen(button), menu.geometry()
    menu.close()
    assert not place.intersects(own) and place.bottom() < own.top() and place.right() == own.right()


def test_the_queues_menu_does_not_cover_its_button(qtbot, window):
    pytest.importorskip('tools.player')
    window.show_tool('player')
    queue = window.tool_widgets['player'].queue
    queue.show()
    QApplication.processEvents()
    queue.more.pressed.emit()
    own, place = on_screen(queue.more), queue.menu.geometry()
    queue.menu.close()
    assert not place.intersects(own)


def test_windows_own_sliding_is_off_and_a_list_only_fades(qtbot, app_look, page, monkeypatch):
    """Else every list opens twice: Windows' picture of it rolls out, then the list itself appears."""
    for effect in style.SYSTEM_EFFECTS:
        assert not QApplication.isEffectEnabled(effect)
    monkeypatch.setenv(motion.ENV, 'on')
    _area, (box, _), _number = page
    QTest.mouseClick(box, Qt.MouseButton.LeftButton, pos=box.rect().center())
    popup = box.view().window()
    fade = motion.running(popup, 'popup')
    places = {popup.geometry().getRect()}
    for part in (0.1, 0.4, 0.8, 1):
        fade.setCurrentTime(fade.duration() * part)
        places.add(popup.geometry().getRect())
    assert len(places) == 1 and popup.windowOpacity() == 1
    box.hidePopup()


def test_a_tooltips_words_stand_close_to_its_edge(qtbot, app_look):
    button = QPushButton('Play')
    qtbot.addWidget(button)
    button.show()
    QToolTip.showText(QPoint(100, 100), 'Watch it in the Player.', button)
    tip = next(window for window in QApplication.topLevelWidgets() if window.inherits('QTipLabel') and window.isVisible())
    words = tip.fontMetrics().size(0, tip.text())
    beside, over = (tip.width() - words.width()) / 2, (tip.height() - words.height()) / 2
    tip.hide()
    assert 7 <= beside <= 9 and 4 <= over <= 6
