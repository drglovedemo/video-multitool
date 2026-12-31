"""Animations: the shared helpers (core/motion.py) and each animation, sampled in the middle and at the
end, interrupted half-way (it must still end in the right state with nothing left over), and switched off (Settings,
the computer's reduce-motion setting). Animations are switched on here only; every other test runs without them."""
from __future__ import annotations

import time

import pytest
import shiboken6
from PySide6.QtCore import QObject, QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QEnterEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QGraphicsOpacityEffect, QLabel, QLineEdit, QWidget

from core import motion, moves, settings, theme
from tests.pages import using

pytestmark = pytest.mark.gui


@pytest.fixture
def moving(monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')


def middle(animation):
    animation.setCurrentTime(animation.duration() // 2)


def finish(animation):
    animation.setCurrentTime(animation.duration())


# ----- the helpers -----

def test_on_off_follows_the_setting_and_the_computers_reduce_motion(monkeypatch, isolated_settings):
    monkeypatch.setenv(motion.ENV, 'off')
    assert not motion.enabled()
    monkeypatch.delenv(motion.ENV)
    assert motion.enabled()                                   # default: on
    settings.current().set(motion.SETTING, False)
    assert not motion.enabled()
    settings.current().set(motion.SETTING, True)
    monkeypatch.setattr(motion, 'system_reduces_motion', lambda: True)
    assert not motion.enabled()


def test_a_tween_eases_out_ends_exactly_and_an_interrupted_one_carries_on(qtbot, moving):
    owner, seen, ended = QObject(), [], []
    first = motion.tween(owner, 'x', 0, 100, seen.append, done=lambda: ended.append('first'))
    assert first.duration() == motion.NORMAL and 120 <= motion.NORMAL <= 250
    middle(first)
    assert 50 < seen[-1] < 100                                 # ease-out: past half-way at half the time, no overshoot
    second = motion.tween(owner, 'x', seen[-1], 0, seen.append, done=lambda: ended.append('second'))
    finish(second)
    assert seen[-1] == 0 and ended == ['second']               # the first one's end never runs
    assert motion.running(owner, 'x') is None and max(seen) <= 100


@pytest.mark.parametrize('every', [0.004, 0.017, 0.05, 0.12, 0.3], ids=lambda every: f'a picture every {every * 1000:.0f} ms')
def test_a_movement_arrives_after_twice_its_time_however_slow_the_computer_is(qtbot, moving, every):
    owner, seen = QObject(), []
    move = motion.tween(owner, 'x', 0, 100, seen.append)
    now, begun = 100.0, None
    while motion.running(owner, 'x') is move:
        move.advance(now)
        begun = now if begun is None else begun
        now += every
    assert seen[-1] == 100 and seen == sorted(seen)
    assert now - every - begun <= 2 * motion.NORMAL / 1000 + every
    if every <= 0.05:
        assert len({round(value) for value in seen}) >= 4           # it is still seen on its way


def test_without_animation_everything_jumps_to_the_end(qtbot):
    owner, seen, ended = QObject(), [], []
    assert motion.tween(owner, 'x', 0, 100, seen.append, done=lambda: ended.append(True)) is None
    assert seen == [100] and ended == [True]


def test_fade_in_removes_its_effect_at_the_end(qtbot, moving):
    widget = QWidget()
    qtbot.addWidget(widget)
    widget.setVisible(False)
    animation = motion.fade_in(widget)
    middle(animation)
    effect = widget.graphicsEffect()
    assert isinstance(effect, QGraphicsOpacityEffect) and 0 < effect.opacity() < 1 and not widget.isHidden()
    finish(animation)
    assert widget.graphicsEffect() is None


# ----- the animations -----

@pytest.fixture
def window(qtbot, moving, monkeypatch):
    from app.window import MainWindow
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1200, 800)
    win.show()
    qtbot.waitExposed(win)
    return win


def test_nothing_moves_while_the_window_opens(qtbot, window):
    assert not any(motion.running(w, key) for w in [window, *window.findChildren(QObject)]
                   for key in ('fade', 'cover', 'reveal', 'glide', 'change', 'page', 'slide', 'popup', 'hover'))
    assert all(w.graphicsEffect() is None for w in window.findChildren(QWidget))


def on_the_way(qtbot, window):
    """The picture that slides, once it is on its way."""
    qtbot.waitUntil(lambda: id(window.middle) in moves._sheets and not moves._sheets[id(window.middle)].fresh, timeout=5000)
    sheet = moves._sheets[id(window.middle)]
    return sheet, motion.running(sheet, 'change')


def test_activity_slides_open_and_closed_and_turns_round(qtbot, window):
    name = id(window.drawer)
    window.toggle_drawer()
    height = window.split.sizes()[1]
    assert window.drawer.isVisible() and height >= window.drawer.MIN_HEIGHT       # it is there at once; its picture slides
    sheet, animation = on_the_way(qtbot, window)
    assert sheet.old[name].top() == window.middle.height() and sheet._parts[-1] == name       # from below, over all else
    middle(animation)
    seen = sheet.places_now()[name]
    assert window.split.handle(1).y() < seen.top() < window.middle.height()
    looked, now = [], sheet.places_now                         # where it is seen when it turns, a picture or so later
    def places_now():
        looked.append(now())
        return looked[-1]
    sheet.places_now = places_now
    window.toggle_drawer()                                     # close again half-way: from where it is seen
    assert not window.drawer.isVisible()
    qtbot.waitUntil(lambda: sheet.new[name].top() == window.middle.height(), timeout=2000)
    assert sheet.old[name].top() == looked[0][name].top()
    assert window.split.handle(1).y() < looked[0][name].top() <= seen.top()        # still on its way up then, not somewhere else
    window.toggle_drawer()                                     # and open after all
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)
    assert window.drawer.isVisible() and window.split.sizes()[1] == height
    window.toggle_drawer()
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)
    assert not window.drawer.isVisible() and window.split.sizes()[0] == window.middle.height()


def test_activity_turns_round_while_the_last_news_of_the_page_fades_in(qtbot, window):
    name = id(window.drawer)
    news = QLabel('news', window.stack.currentWidget())
    window.toggle_drawer()
    sheet, animation = on_the_way(qtbot, window)
    news.setGeometry(40, 40, 200, 30)
    news.setStyleSheet('background: red')
    news.show()                                                # something happens on the page while it moves
    finish(animation)
    assert sheet._last and not sheet.over                      # that comes in softly afterwards
    stands = sheet.places_now()[name]
    window.toggle_drawer()
    qtbot.waitUntil(lambda: not sheet._last, timeout=2000)
    assert sheet.old[name] == stands and sheet.new[name].top() == window.middle.height()       # it slides down from where it stands
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)
    assert not window.drawer.isVisible()


def test_activity_closes_when_what_had_the_focus_is_gone(qtbot, window):
    box = QLineEdit(window.stack.currentWidget())
    window._focus_before_drawer = box
    window.toggle_drawer()
    window._focus_before_drawer = box
    shiboken6.delete(box)
    window.toggle_drawer()
    assert not window.drawer.isVisible() and window._focus_before_drawer is None


def test_the_height_that_was_dragged_is_kept_however_it_was_closed(qtbot, window):
    window.toggle_drawer()
    page, activity = window.split.sizes()
    window.split.setSizes([page - 60, activity + 60])
    for _ in range(2):
        window.toggle_drawer()                                 # closed and opened quickly, half-way
        window.toggle_drawer()
    assert window.split.sizes()[1] == activity + 60


@using('trim')
def test_with_animations_off_in_settings_nothing_moves(qtbot, window, monkeypatch, isolated_settings):
    monkeypatch.delenv(motion.ENV)
    window.settings_page.look.animations.setChecked(False)
    assert settings.current().get(motion.SETTING) is False
    window.toggle_drawer()
    window.show_tool('trim')
    assert not moves._sheets and motion.running(window.stack, 'page') is None
    assert window.drawer.isVisible()


@using('convert', 'library')
def test_the_open_pages_mark_slides_to_the_next_name(qtbot, app_look, window):
    window.show_tool('convert')
    names = window.tabs
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)
    start, still = names.mark(), window.title_bar.grab().toImage()
    window.show_tool('library')
    there = QRectF(names.lit().geometry())
    assert names.lit().words() == 'Library' and names.mark().left() == start.left() < there.left()
    qtbot.waitUntil(lambda: motion.running(names, 'mark') is not None, timeout=2000)       # it starts with the page
    middle(motion.running(names, 'mark'))
    seen = names.mark()
    assert start.left() < seen.left() < there.left()
    assert window.title_bar.grab().toImage() != still
    window.show_tool('convert')                                 # back again half-way: from where it is seen
    assert names.mark().left() == pytest.approx(seen.left(), abs=1)
    qtbot.waitUntil(lambda: motion.running(names, 'mark') is not None, timeout=2000)
    finish(motion.running(names, 'mark'))
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)
    assert names.mark() == start and not names.mark_moves() and window.title_bar.grab().toImage() == still
    window.show_tool('library')
    window.resize(window.width() - 40, window.height())         # everything gets another place: it is there at once
    qtbot.waitUntil(lambda: not names.mark_moves(), timeout=100)
    assert names.mark() == QRectF(names.lit().geometry())


@using('convert')
def test_the_mark_fades_over_the_empty_gap_to_settings(qtbot, app_look, window):
    names = window.tabs
    window.show_tool('convert')
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)
    first, before = names.lit(), window.title_bar.grab().toImage()
    window.show_tool('settings')
    start, there = QRectF(first.geometry()), QRectF(names.lit().geometry())
    qtbot.waitUntil(lambda: motion.running(names, 'mark') is not None, timeout=2000)
    middle(motion.running(names, 'mark'))
    (gone, weak), (comes, strong) = names.marks()
    assert (gone, comes) == (start, there) and 0 < weak < 1 and weak + strong == pytest.approx(1)      # at both ends, and nowhere between
    assert first.opened() == pytest.approx(weak) and names.lit().opened() == pytest.approx(strong)
    empty = QRect(QPoint(round(names.groups()[0][-1].geometry().right()) + 14, 2), QSize(40, names.height() - 6)).translated(
        names.mapTo(window.title_bar, QPoint(0, 0)))
    assert window.title_bar.grab(empty).toImage() == before.copy(empty)
    finish(motion.running(names, 'mark'))
    assert names.marks() == [(there, 1.0)] and not names.mark_moves()
    window.show_tool('settings')
    names.open(names.menu_pages(names.extras)[0])               # Extras stands beside Settings: there it slides
    assert len(names.marks()) == 1


@using('convert', 'trim')
def test_a_new_page_takes_the_place_of_the_last_one_and_is_there_at_once(qtbot, window):
    window.show_tool('trim')
    page = window.tool_widgets['trim']
    assert page.y() == 0 and page.isVisible()       # the page itself is there and takes keys and clicks; a picture of it moves
    sheet = moves._sheets[id(window.page_area)]
    assert sheet.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    sheet.go()
    animation = motion.running(sheet, 'change')
    assert animation.duration() == motion.PAGE == 160
    middle(animation)
    window.show_tool('convert')                     # switched again half-way: the same picture goes on to the other page
    assert moves._sheets[id(window.page_area)] is sheet
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)
    convert = window.tool_widgets['convert']
    assert convert.isVisible() and convert.graphicsEffect() is None and convert.y() == 0


def test_a_menu_fades_in_right_in_its_place(qtbot, moving):
    from PySide6.QtWidgets import QMenu
    from core import style
    holder = QWidget()
    qtbot.addWidget(holder)
    holder.resize(200, 200)
    holder.show()
    menu = QMenu(holder)
    menu.addAction('Open')
    style.round_menu(menu)
    assert menu.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    QTest.qWait(10)
    menu.popup(holder.mapToGlobal(QPoint(10, 10)))
    qtbot.waitUntil(menu.isVisible)
    animation = motion.running(menu, 'popup')
    assert animation is not None and animation.duration() == motion.MENU == 120
    place = menu.pos()
    middle(animation)
    assert menu.pos() == place              # (a window moves by whole pixels: a few of them look like jitter)
    finish(animation)
    assert menu.windowOpacity() == 1.0 and menu.pos() == place
    menu.close()


def under_mouse(button, on: bool):
    from PySide6.QtCore import QEvent
    from core import style
    button.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, on)
    style._hover_fade().eventFilter(button, QEvent(QEvent.Type.Enter if on else QEvent.Type.Leave))


def test_a_buttons_hover_colours_fade(qtbot, moving):
    from PySide6.QtCore import QEvent
    from core import style, widgets
    button = widgets.button('Add files…')
    qtbot.addWidget(button)
    button.show()
    under_mouse(button, True)
    animation = motion.running(button, 'hover')
    assert animation.duration() == motion.HOVER == 100 and button.property('hover_at') == 0
    middle(animation)
    part = button.property('hover_at')
    assert 0.5 < part < 1
    under_mouse(button, False)                                              # turned round half-way: on from there, in as much less time
    back = motion.running(button, 'hover')
    assert button.property('hover_at') == part and back.duration() == pytest.approx(100 * part)
    middle(back)
    assert 0 < button.property('hover_at') < part
    style._hover_fade().eventFilter(button, QEvent(QEvent.Type.MouseButtonPress))           # pressing ends it at once
    assert button.property('hover_at') is None and motion.running(button, 'hover') is None
    under_mouse(button, True)
    finish(motion.running(button, 'hover'))
    assert button.property('hover_at') is None and motion.running(button, 'hover') is None
    button.setCheckable(True)
    button.setChecked(True)
    under_mouse(button, True)                                               # a checked button: its own look at once
    assert motion.running(button, 'hover') is None


def test_without_motion_buttons_menus_and_pages_jump(qtbot, monkeypatch):
    from PySide6.QtCore import QEvent
    from core import style, widgets
    monkeypatch.setenv(motion.ENV, 'off')
    button = widgets.button('Clear', role='outlined')
    qtbot.addWidget(button)
    style._hover_fade().eventFilter(button, QEvent(QEvent.Type.Enter))
    assert button.property('hover_at') is None and motion.running(button, 'hover') is None
    page = QWidget()
    qtbot.addWidget(page)
    assert motion.popup_in(page) is None and not page.children()


@using('trim')
@pytest.mark.parametrize('what', ['page', 'activity', 'full screen', 'button'])
def test_light_and_dark_while_something_moves(qtbot, app_look, window, what):
    def calm():
        QTest.qWait(50)
        qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets and not window.title_bar.flight.under_way, timeout=5000)
        QTest.qWait(50)
    # the start-up check says Ready in the bar when it is done, which on a slow computer may be between the two pictures
    qtbot.waitUntil(lambda: window._programs_missing is not None, timeout=15000)
    calm()
    button = window.bottom_bar.button
    start = {'page': lambda: window.show_tool('trim'), 'activity': window.toggle_drawer, 'full screen': window.title_bar.toggle_fullscreen,
             'button': lambda: QApplication.sendEvent(button, QEnterEvent(QPointF(5, 5), QPointF(5, 5), QPointF(5, 5)))}[what]
    start()
    QTest.qWait(60)
    theme.apply('light')
    calm()
    seen = window.grab().toImage()
    theme.apply('dark')                                     # the same again with nothing on its way
    calm()
    theme.apply('light')
    calm()
    assert theme.current() == 'light' and window.grab().toImage() == seen


@pytest.mark.alone
def test_work_for_later_lets_a_large_movement_pass_and_goes_on_by_itself(qtbot, moving, monkeypatch):
    start = time.perf_counter()
    motion.let_pass()                                           # nothing large moves: no waiting
    assert time.perf_counter() - start < 0.05
    motion.comes_first(120)
    motion.let_pass()
    assert 0.1 < time.perf_counter() - start < 1
