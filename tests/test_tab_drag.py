"""A tab of the bar at the top is pulled to another place, or goes there from its right-click menu: the bar alone. (The app's own bar and what
goes by its order: tests/test_tab_order.py. Real Windows: tests/test_tab_drag_windows.py.)"""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu, QStackedWidget, QVBoxLayout, QWidget

from app import bars, window_texts
from app.navigator import SETTINGS, Navigator
from core import motion, theme
from core.toolkit import EXTRAS, VIDEO
from tests.tab_hand import MOVE, NONE, Hand

pytestmark = pytest.mark.gui


@pytest.fixture
def bar(qtbot, app_look):
    """Six tabs of different widths, two pages under Extras, and Settings."""
    return make_bar(qtbot)


def make_bar(qtbot, wide: int = 900):
    host, stack = QWidget(), QStackedWidget()
    made = Navigator(stack)
    column = QVBoxLayout(host)
    column.setContentsMargins(0, 0, 0, 0)
    column.addWidget(made)
    column.addWidget(stack, 1)
    for title, section in (('One', VIDEO), ('Two, a long name', VIDEO), ('Three', VIDEO), ('Hidden', EXTRAS), ('Four', VIDEO), ('Five and more', VIDEO),
                           ('Six', VIDEO), ('Deep', EXTRAS), ('Settings', SETTINGS)):
        made.add_page(QWidget(), title, section, icon='gear' if section == SETTINGS else 'scissors')
    qtbot.addWidget(host)
    host.resize(wide, 300)
    host.show()
    qtbot.waitExposed(host)
    QApplication.processEvents()
    made.host, made.told = host, []             # (held: Python would take the window apart)
    made.ordered.connect(made.told.append)
    return made


def names(bar) -> list[str]:
    return [bar.title(number).split(',')[0].split(' ')[0] for number in bar.line]


def tab(bar, name: str):
    return next(page.button for page in bar.pages if page.title.startswith(name))


def places(bar) -> list[int]:
    return [bar.pages[number].button.x() for number in bar.seen_line()]


def in_place(bar) -> bool:
    """Side by side, without a gap, from the bar's left end, and nothing left of the way there."""
    x, right = bars.BAR.left, []
    for number in bar.seen_line():
        right.append(x)
        x += bar.pages[number].button.width() + bars.BAR.gap
    return places(bar) == right and bar.drag.front is None and not bar.drag._beside and not bar.drag.busy()


FIRST = ['One', 'Two', 'Three', 'Four', 'Five', 'Six']


def test_every_tab_goes_to_every_place(qtbot, bar):
    hand = Hand(bar)
    for start in range(len(FIRST)):
        for target in range(len(FIRST)):
            bar.set_line(bar.standard_line())
            QApplication.processEvents()
            button, there = tab(bar, FIRST[start]), places(bar)[target]
            aim = there if target <= start else there + tab(bar, FIRST[target]).width() - button.width()
            hand.press(button)
            for part in (0.3, 0.7, 1):
                hand.to(round(button.pos().x() + 20 + (aim - button.pos().x()) * part))
            hand.let_go()
            expected = [name for name in FIRST if name != FIRST[start]]
            expected.insert(target, FIRST[start])
            assert names(bar) == expected, (start, target)
            assert in_place(bar) and bar.lit() is button
    assert len(bar.told) == 30, 'once for each that changed something'


def test_the_tab_is_where_the_hand_is_and_goes_no_further_than_the_others(bar):
    hand, button = Hand(bar), tab(bar, 'Three')
    hand.press(button, grip=15)
    start = button.x()
    for far in (12, 31, 90, 40, -25, -100):
        hand.to(start + 15 + far)
        assert button.x() == start + far
    hand.to(-60)
    assert button.x() == bars.BAR.left and names(bar)[0] == 'Three'
    hand.to(860)
    assert names(bar)[-1] == 'Three'
    assert button.geometry().right() == max(tab(bar, name).geometry().right() for name in FIRST) < bar.extras.x()
    hand.let_go()
    assert in_place(bar)


def test_the_press_opens_the_page_and_a_shaky_click_moves_nothing(bar):
    hand, button = Hand(bar), tab(bar, 'Four')
    before, changes = places(bar), []
    bar.changed.connect(changes.append)
    hand.press(button)
    number = bar.number_of(button)
    assert bar.current() == number and changes == [number]
    near = QApplication.startDragDistance() - 1
    for x, y in ((near, 0), (-near, 6), (near, 12), (0, 25)):
        hand.to(button.x() + 20 + x, button.y() + 10 + y)
        assert places(bar) == before and not bar.drag.busy()
    hand.let_go()
    assert names(bar) == FIRST and bar.told == [] and changes == [number], 'and the page was opened once'
    hand.press(button)
    hand.by(near + 1)
    assert bar.drag.busy()
    hand.let_go()
    assert names(bar) == FIRST and bar.told == [] and in_place(bar)


def test_pulled_out_and_back_changes_nothing(bar):
    hand, button = Hand(bar), tab(bar, 'Two')
    hand.press(button)
    hand.by(250)
    assert names(bar) != FIRST
    hand.by(-250)
    hand.let_go()
    assert names(bar) == FIRST and bar.told == [] and in_place(bar)


def test_esc_puts_everything_back_and_the_hand_must_take_the_tab_anew(bar):
    hand, button = Hand(bar), tab(bar, 'Six')
    hand.press(button)
    hand.to(30)
    assert names(bar)[0] == 'Six'
    hand.key()
    assert names(bar) == FIRST and in_place(bar)
    hand.key(again=True)                                    # held down: it means nothing else
    hand.to(200)
    assert names(bar) == FIRST and in_place(bar) and QWidget.keyboardGrabber() is bar
    hand.let_go()
    assert QWidget.keyboardGrabber() is None and bar.told == []
    hand.press(button)
    hand.to(30)
    hand.let_go()
    assert names(bar)[0] == 'Six'


def test_while_a_tab_is_in_the_hand_no_key_does_anything_else(bar, qtbot):
    from core.widgets import add_shortcut
    done = []
    for key in ('Escape', 'Space', 'Ctrl+1'):
        add_shortcut(bar.window(), key, lambda key=key: done.append(key), what=key)
    hand = Hand(bar)
    bar.window().activateWindow()
    hand.press(tab(bar, 'Six'))
    hand.to(30)
    for key, held in ((Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier), (Qt.Key.Key_1, Qt.KeyboardModifier.ControlModifier),
                      (Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)):
        QTest.keyClick(bar.window().windowHandle(), key, held)
    hand.let_go()
    assert done == [] and names(bar) == FIRST
    QTest.keyClick(bar.window().windowHandle(), Qt.Key.Key_Space)
    assert done == ['Space'], 'and afterwards they do again'


@pytest.mark.parametrize('x, y, back', [(30, 40, False), (30, 48 + 70, False), (30, -70, False), (30, 48 + 90, True), (30, -90, True),
                                        (-200, 20, False), (-260, 20, True)])
def test_let_go_far_outside_the_bar_it_goes_back(bar, x, y, back):
    hand = Hand(bar)
    hand.press(tab(bar, 'Five'))
    hand.to(30)
    assert names(bar)[0] == 'Five'
    hand.to(x, y)
    assert (names(bar) == FIRST) == back, 'it is seen before it is let go'
    hand.let_go()
    assert (names(bar) == FIRST) == back and in_place(bar) and bool(bar.told) != back


def test_from_far_away_it_comes_again(bar):
    hand = Hand(bar)
    hand.press(tab(bar, 'Five'))
    hand.to(30)
    hand.to(30, 250)
    hand.to(30, 20)
    assert names(bar)[0] == 'Five' and tab(bar, 'Five').x() == bars.BAR.left
    hand.let_go()
    assert names(bar)[0] == 'Five'


@pytest.mark.parametrize('how', ['resize', 'hide', 'other page', 'lost release'])
def test_what_comes_between_ends_it_and_puts_the_tab_back(bar, how):
    hand = Hand(bar)
    hand.press(tab(bar, 'Six'))
    hand.to(30)
    if how == 'resize':
        bar.window().resize(840, 300)
        QApplication.processEvents()
    elif how == 'hide':
        bar.window().hide()
    elif how == 'other page':
        bar.open(0)
    else:
        hand.send(MOVE, QPoint(60, 20), NONE, NONE)
    assert names(bar) == FIRST and in_place(bar) and QWidget.keyboardGrabber() is None and bar.told == []


def test_extras_settings_and_more_stay_where_they_are(qtbot, app_look):
    bar = make_bar(qtbot, wide=560)
    hidden = [bar.title(number) for number in bar.menu_pages(bar.more)]
    assert hidden and not bar.more.isHidden()
    ends = [button.geometry() for button in (bar.more, *bar.groups()[1])]
    hand = Hand(bar)
    for button in (bar.pages[-1].button,):
        hand.press(button)
        hand.by(-200)
        assert not bar.drag.busy()
        hand.let_go()
    button = tab(bar, 'One')
    hand.press(button)
    hand.to(550)
    seen = bar.seen_line()
    assert bar.title(seen[-1]) == 'One' and button.geometry().right() < bar.more.x(), 'the last place is the one before More'
    hand.let_go()
    assert [bar.title(number) for number in bar.menu_pages(bar.more)] == hidden
    assert ends == [button.geometry() for button in (bar.more, *bar.groups()[1])]


def test_a_page_in_more_comes_to_the_front(qtbot, app_look):
    bar = make_bar(qtbot, wide=560)
    last = bar.line[-1]
    assert last in bar.menu_pages(bar.more)
    bar.move_page(last, 0)
    assert bar.seen_line()[0] == last and last not in bar.menu_pages(bar.more) and bar.told == [last]
    assert set(bar.seen_line()) | set(bar.menu_pages(bar.more)) == set(bar.line) and in_place(bar)


# ----- the movement -----

@pytest.fixture
def moving(monkeypatch, bar):
    monkeypatch.setenv(motion.ENV, 'on')
    return bar


def test_the_others_glide_and_the_open_tabs_line_comes_along(qtbot, moving):
    bar, hand = moving, Hand(moving)
    button, other = tab(bar, 'Three'), tab(bar, 'Two')
    hand.press(button)
    qtbot.waitUntil(lambda: motion.at_rest() and not bar.mark_moves())
    start, home = other.x(), button.x()
    hand.by(-12)
    assert button.x() == home, 'it does not jump to the hand'
    hand.to(bars.BAR.left + 25)
    assert names(bar)[0] == 'Three' and other.x() == start, 'nothing jumps'
    move = motion.running(other, 'place')
    move.setCurrentTime(move.duration() / 3)
    assert start < other.x() < bar.drag.slots[other].x()
    assert bar.mark() == button.geometry() and bar.marks() == [(bar.mark(), 1.0)]
    qtbot.waitUntil(motion.at_rest)
    assert button.x() == bars.BAR.left + 5 and other.x() == bar.drag.slots[other].x()
    hand.let_go()
    assert button.x() == bars.BAR.left + 5 and bar.mark() == button.geometry()
    qtbot.waitUntil(motion.at_rest)
    assert in_place(bar) and bar.mark() == button.geometry()


def test_esc_glides_back_and_the_next_press_takes_over_half_way(qtbot, moving):
    bar, hand = moving, Hand(moving)
    button = tab(bar, 'Six')
    hand.press(button)
    hand.to(60)
    qtbot.waitUntil(motion.at_rest)
    seen = button.x()
    hand.key()
    assert button.x() == seen and names(bar) == FIRST
    move = motion.running(button, 'place')
    move.setCurrentTime(move.duration() / 4)
    half = button.x()
    assert seen < half < bar.drag.slots[button].x()
    hand.let_go()
    hand.press(button)
    hand.by(-60)
    assert abs(button.x() - half) <= 1
    hand.let_go()
    qtbot.waitUntil(motion.at_rest)
    assert in_place(bar)


def test_without_animations_everything_is_there_at_once(bar):
    hand, button = Hand(bar), tab(bar, 'Three')
    hand.press(button)
    hand.to(bars.BAR.left + 20)
    assert button.x() == bars.BAR.left and tab(bar, 'One').x() == bar.drag.slots[tab(bar, 'One')].x() and motion.at_rest()
    hand.let_go()
    assert in_place(bar) and motion.at_rest()


def test_no_letter_of_another_tab_is_seen_through_the_one_in_the_hand(qtbot, bar):
    """The tab over the others looks as it does alone."""
    hand, button = Hand(bar), tab(bar, 'Six')
    hand.press(button)
    hand.let_go()

    def letters():
        QApplication.processEvents()
        place = button.geometry().translated(bar.mapTo(bar.window(), QPoint(0, 0))).adjusted(2, 0, -2, 0)
        return bar.window().grab(place).toImage()
    alone = letters()
    hand.press(button)
    under = tab(bar, 'Two')
    bar.drag._nearest = lambda: list(bar.line)              # nobody makes room
    hand.to(under.x() + 50)
    assert under.geometry().contains(button.geometry().center())
    assert letters() == alone
    hand.key()
    hand.let_go()


# ---------- the right-click menu ----------

@pytest.fixture
def menus(monkeypatch):
    """Menus are made and filled as always, only not opened over the screen."""
    monkeypatch.setattr(QMenu, 'popup', lambda *_: None)


def lines(menu) -> dict[str, bool]:
    return {action.text(): action.isEnabled() for action in menu.actions() if not action.isSeparator()}


def choose(menu, words: str):
    next(action for action in menu.actions() if action.text() == words).trigger()


T = window_texts


def test_the_menu_of_a_tab(bar, menus):
    usual = {T.TAB_LEFT: True, T.TAB_RIGHT: True, T.TAB_FIRST: True, T.TAB_TO_EXTRAS: True, T.TAB_STANDARD: False}
    assert lines(bar.ask_about(tab(bar, 'Three'), QPoint())) == usual
    assert lines(bar.ask_about(tab(bar, 'One'), QPoint())) == usual | {T.TAB_LEFT: False, T.TAB_FIRST: False}
    assert lines(bar.ask_about(tab(bar, 'Six'), QPoint())) == usual | {T.TAB_RIGHT: False}
    choose(bar.ask_about(tab(bar, 'Three'), None), T.TAB_LEFT)
    assert names(bar) == ['One', 'Three', 'Two', 'Four', 'Five', 'Six'] and in_place(bar)
    choose(bar.ask_about(tab(bar, 'Three'), None), T.TAB_RIGHT)
    assert names(bar) == FIRST
    choose(bar.ask_about(tab(bar, 'Five'), None), T.TAB_FIRST)
    assert names(bar)[0] == 'Five' and bar.current() == 0, 'the open page stays open'
    menu = bar.ask_about(tab(bar, 'Five'), QPoint())
    assert lines(menu)[T.TAB_STANDARD] and menu.accessibleName() == 'Five and more'
    wanted = []
    bar.standard_wanted.connect(lambda: wanted.append(1))
    choose(menu, T.TAB_STANDARD)
    assert wanted == [1]
    assert bar.ask_about(bar.pages[-1].button, QPoint()) is None, 'the gear stays where it is'


@pytest.mark.parametrize('reason', [QContextMenuEvent.Reason.Mouse, QContextMenuEvent.Reason.Keyboard])
def test_right_click_and_the_menu_key_open_it(bar, monkeypatch, reason):
    spots = []
    monkeypatch.setattr(QMenu, 'popup', lambda _menu, spot, *_: spots.append(spot))
    button = tab(bar, 'Two')
    at = QPoint(12, 9)
    event = QContextMenuEvent(reason, at, button.mapToGlobal(at))
    QApplication.sendEvent(button, event)
    under = button.mapToGlobal(QPoint(0, button.height() + theme.MENU_GAP))
    assert event.isAccepted() and spots == [button.mapToGlobal(at) if reason == QContextMenuEvent.Reason.Mouse else under]


def test_pages_go_under_extras_and_into_the_bar(bar, menus):
    two, deep = bar.number_of(tab(bar, 'Two')), 7
    choose(bar.ask_about(tab(bar, 'Two'), None), T.TAB_TO_EXTRAS)
    assert names(bar) == ['One', 'Three', 'Four', 'Five', 'Six'] and bar.menu_pages(bar.extras) == [3, deep, two]
    assert bar.pages[two].button is None and in_place(bar)
    menu = bar.page_menu(deep, QPoint())
    assert lines(menu) == {T.TAB_TO_BAR: True, T.TAB_STANDARD: True}
    choose(menu, T.TAB_TO_BAR)
    assert names(bar)[-1] == 'Deep' and bar.menu_pages(bar.extras) == [3, two]
    hand = Hand(bar)
    QApplication.processEvents()
    hand.press(tab(bar, 'Deep'))
    assert bar.current() == deep
    hand.to(20)
    hand.let_go()
    assert names(bar)[0] == 'Deep' and bar.told == [two, deep, deep]
    bar.open(two)
    assert bar.lit() is bar.extras and bar.extras.words().startswith('Two')
    choose(bar.ask_about(bar.extras, None), T.TAB_TO_BAR)           # the menu's button shows this page's name: it is about that page
    assert bar.lit() is tab(bar, 'Two') and in_place(bar)
    assert lines(bar.ask_about(bar.extras, None)) == {T.TAB_STANDARD: True}


def test_one_tab_always_stays_in_the_bar_and_extras_may_be_empty(bar, menus):
    for number in list(bar.line[1:]):
        choose(bar.page_menu(number, QPoint()), T.TAB_TO_EXTRAS)
    assert names(bar) == ['One'] and lines(bar.ask_about(tab(bar, 'One'), None)) == {
        T.TAB_LEFT: False, T.TAB_RIGHT: False, T.TAB_FIRST: False, T.TAB_TO_EXTRAS: False, T.TAB_STANDARD: True}
    for number in bar.menu_pages(bar.extras):
        choose(bar.page_menu(number, QPoint()), T.TAB_TO_BAR)
    assert len(bar.line) == 8 and bar.extras.isHidden()
    choose(bar.page_menu(3, QPoint()), T.TAB_TO_EXTRAS)
    assert not bar.extras.isHidden() and bar.menu_pages(bar.extras) == [3]


def test_a_page_shown_in_a_full_bar_is_really_seen(qtbot, app_look, menus):
    bar = make_bar(qtbot, wide=560)
    choose(bar.page_menu(7, QPoint()), T.TAB_TO_BAR)
    assert 7 in bar.seen_line() and bar.seen_line()[-1] == 7 and bar.menu_pages(bar.more)


def test_the_lines_of_more_and_extras_have_the_menu_too(qtbot, app_look, monkeypatch):
    bar = make_bar(qtbot, wide=560)
    asked = []
    monkeypatch.setattr(bar, 'page_menu', lambda number, spot, button=None: asked.append(number) or QMenu(bar))
    for button in (bar.more, bar.extras):
        menu = bar.open_menu(button)
        numbers, here = bar.menu_pages(button), bar.current()
        for action, number in zip(menu.actions(), numbers, strict=True):
            QTest.mouseClick(menu, Qt.MouseButton.RightButton, pos=menu.actionGeometry(action).center())
            assert asked.pop() == number and menu.isVisible() and bar.current() == here, 'the right button opens no page'
        menu.setActiveAction(menu.actions()[-1])
        QApplication.sendEvent(menu, QContextMenuEvent(QContextMenuEvent.Reason.Keyboard, QPoint(), QPoint()))
        assert asked.pop() == numbers[-1] and not asked
        menu.close()


def test_what_was_chosen_there_closes_both_menus(qtbot, app_look):
    bar = make_bar(qtbot, wide=560)
    menu, last = bar.open_menu(bar.more), bar.line[-1]
    QTest.mouseClick(menu, Qt.MouseButton.RightButton, pos=menu.actionGeometry(menu.actions()[-1]).center())
    about = QApplication.activePopupWidget()
    assert about is not menu
    choose(about, T.TAB_FIRST)
    assert bar.line[0] == last and not menu.isVisible()
    about.close()


def test_the_keyboard_stays_with_a_tab_that_was_moved(bar, menus):
    bar.window().activateWindow()
    button = tab(bar, 'Three')
    button.setFocus(Qt.FocusReason.TabFocusReason)
    choose(bar.ask_about(button, None), T.TAB_FIRST)
    assert button.hasFocus()
    choose(bar.ask_about(button, None), T.TAB_TO_EXTRAS)
    assert bar.extras.hasFocus()
