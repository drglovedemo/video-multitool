"""Animations: the shared helpers (core/motion.py) and each animation, sampled in the middle and at the
end, interrupted half-way (it must still end in the right state with nothing left over), and switched off (Settings,
the computer's reduce-motion setting). Animations are switched on here only; every other test runs without them."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QObject, QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QGraphicsOpacityEffect, QWidget

from core import motion, settings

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
                   for key in ('fade', 'cover', 'reveal', 'glide', 'drawer', 'page', 'slide', 'popup', 'hover'))
    assert all(w.graphicsEffect() is None for w in window.findChildren(QWidget))


def test_activity_slides_open_and_closed_and_turns_round(qtbot, window):
    window.toggle_drawer()
    animation = motion.running(window, 'drawer')
    target = animation.endValue()
    middle(animation)
    assert window.drawer.isVisible() and 0 < window.split.sizes()[1] < target
    finish(animation)
    assert window.split.sizes()[1] == pytest.approx(target, abs=1)
    assert window.drawer.minimumHeight() == window.drawer.MIN_HEIGHT
    window.toggle_drawer()                                     # close, and open again half-way
    middle(motion.running(window, 'drawer'))
    window.toggle_drawer()
    finish(motion.running(window, 'drawer'))
    assert window.drawer.isVisible() and window.split.sizes()[1] == pytest.approx(target, abs=1)
    window.toggle_drawer()
    finish(motion.running(window, 'drawer'))
    assert not window.drawer.isVisible() and window.drawer.minimumHeight() == window.drawer.MIN_HEIGHT


def test_with_animations_off_in_settings_nothing_moves(qtbot, window, monkeypatch, isolated_settings):
    monkeypatch.delenv(motion.ENV)
    window.settings_page.animations.setChecked(False)
    assert settings.current().get(motion.SETTING) is False
    window.toggle_drawer()
    window.show_tool('trim')
    assert motion.running(window, 'drawer') is None and motion.running(window.stack, 'page') is None
    assert window.drawer.isVisible()


def test_a_new_page_fades_in_and_rises_6_px(qtbot, window):
    window.show_tool('trim')
    page = window.tool_widgets['trim']
    animation = motion.running(window.stack, 'page')
    assert animation.duration() == motion.PAGE == 160
    middle(animation)
    assert 0 < page.graphicsEffect().opacity() < 1
    assert 0 < page.y() <= 6
    window.show_tool('convert')                    # switched again half-way: the page before ends at once
    assert page.graphicsEffect() is None and page.y() == 0
    finish(motion.running(window.stack, 'page'))
    convert = window.tool_widgets['convert']
    assert convert.graphicsEffect() is None and convert.y() == 0


def test_a_menu_fades_in_and_moves_4_px_as_it_opens(qtbot, moving):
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
    finish(animation)
    assert menu.windowOpacity() == 1.0
    menu.close()


def test_a_buttons_hover_colours_fade_in_three_steps(qtbot, moving):
    from PySide6.QtCore import QEvent
    from core import style, widgets
    button = widgets.button('Add files…')
    qtbot.addWidget(button)
    button.show()
    fade = style._hover_fade()
    fade.eventFilter(button, QEvent(QEvent.Type.Enter))
    animation = motion.running(button, 'hover')
    assert animation.duration() == motion.HOVER == 100 and button.property('hin') == '1'
    middle(animation)
    QApplication.processEvents()
    assert button.property('hin') == '2'
    finish(animation)
    assert button.property('hin') is None                     # the style sheet's own :hover look from here
    fade.eventFilter(button, QEvent(QEvent.Type.Leave))
    assert button.property('hout') == '2'
    fade.eventFilter(button, QEvent(QEvent.Type.MouseButtonPress))           # pressing ends it at once
    assert button.property('hout') is None and motion.running(button, 'hover') is None
    button.setCheckable(True)
    button.setChecked(True)
    fade.eventFilter(button, QEvent(QEvent.Type.Enter))                     # a checked button: its own look at once
    assert motion.running(button, 'hover') is None


def test_without_motion_buttons_menus_and_pages_jump(qtbot, monkeypatch):
    from PySide6.QtCore import QEvent
    from core import style, widgets
    monkeypatch.setenv(motion.ENV, 'off')
    button = widgets.button('Clear', role='outlined')
    qtbot.addWidget(button)
    style._hover_fade().eventFilter(button, QEvent(QEvent.Type.Enter))
    assert button.property('hin') is None and motion.running(button, 'hover') is None
    page = QWidget()
    qtbot.addWidget(page)
    assert motion.page_in(page) is None and page.graphicsEffect() is None
    assert motion.popup_in(page) is None
