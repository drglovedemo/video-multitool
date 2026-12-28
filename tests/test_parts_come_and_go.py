"""What appears, goes or changes its size on a page does it as a movement (core/moves.py), also the first time a page is filled; what was
done counts at once, and with animations off nothing moves."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from app import navigator, taborder
from app.activity import ActivityDrawer, BottomBar, LogView
from app.window import MainWindow
from core import jobs, motion, moves, theme
from core.result import ResultRow
from core.timefield import TimeMark
from core.widgets import button, set_action
from tests.pages import using

pytestmark = pytest.mark.gui


@pytest.fixture(autouse=True)
def moving(monkeypatch, app_look):
    monkeypatch.setenv(motion.ENV, 'on')


@pytest.fixture
def holder(qtbot):
    made = QWidget()
    made.lines = QVBoxLayout(made)
    made.resize(400, 300)
    qtbot.addWidget(made)
    return made


def shown(widget, *parts):
    for part in parts:
        widget.lines.addWidget(part)
    widget.show()
    QTest.qWait(20)
    return widget


def at_rest(qtbot):
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)
    QApplication.sendPostedEvents(None, 52)             # what is to be deleted goes now (QEvent.DeferredDelete)


def ghosts(widget) -> list:
    return [child for child in widget.children() if isinstance(child, moves._Ghost)]


# ----- the movements themselves -----

def test_a_page_that_is_laid_out_twice_and_given_its_colours_keeps_its_movement(holder, qtbot):
    shown(holder, QLabel('empty'))
    with moves.change(holder):
        filled = QLabel('filled')
        holder.lines.addWidget(filled)
        filled.show()                                   # (Qt does so before ``go``, which is called by hand here)
        size = holder.size()
        holder.resize(size + QSize(0, 40))              # Qt does so on the way to the place the page has in the end
        holder.resize(size)
        QApplication.sendEvent(holder, QEvent(QEvent.Type.PaletteChange))
    sheet = moves._sheets[id(holder)]
    sheet.go()
    assert not sheet.over and motion.running(sheet, 'change') is not None
    at_rest(qtbot)


def test_other_colours_and_another_size_still_end_it(holder, monkeypatch):
    shown(holder, QLabel('empty'))
    with moves.change(holder):
        holder.lines.addWidget(QLabel('filled'))
        holder.resize(420, 340)
    sheet = moves._sheets[id(holder)]
    sheet.go()
    assert sheet.over and not moves._sheets
    with moves.change(holder):
        holder.lines.addWidget(QLabel('more'))
    sheet = moves._sheets[id(holder)]
    monkeypatch.setitem(theme.PALETTE, 'ground', '#123456')
    QApplication.sendEvent(holder, QEvent(QEvent.Type.PaletteChange))
    assert sheet.over and not moves._sheets


def test_a_stack_does_not_put_its_new_page_over_the_movement(holder):
    stack = QStackedWidget()
    for words in ('one', 'two'):
        stack.addWidget(QLabel(words))
    shown(holder, stack)
    with moves.change(stack):
        stack.setCurrentIndex(1)
    assert [child for child in stack.children() if child.isWidgetType()][-1] is moves._sheets[id(stack)]


def test_a_movement_takes_over_what_was_still_fading_there(holder, qtbot):
    goes, comes = QLabel('goes'), QLabel('comes')
    shown(holder, goes, comes)
    comes.hide()
    moves.show(goes, False)
    moves.show(comes, True)
    assert ghosts(holder) and comes.graphicsEffect() is not None
    with moves.change(holder):
        holder.lines.addWidget(QLabel('more'))
    assert comes.graphicsEffect() is None and all(ghost.opacity == 0 for ghost in ghosts(holder))       # else it would be seen again after it
    at_rest(qtbot)
    assert not ghosts(holder)


# ----- the bar at the bottom, and Activity -----

@pytest.fixture
def bar(qtbot):
    window = QMainWindow()
    made = BottomBar(jobs.JobManager())
    made.window_ = window
    window.setCentralWidget(QWidget())
    window.statusBar().hide()
    window.setMenuWidget(made)
    window.resize(900, 200)
    qtbot.addWidget(window)
    window.show()
    made.show_message('Ready', announce=False)
    made.show_output('C:/Videos/Results')
    QTest.qWait(20)
    at_rest(qtbot)
    return made


def test_the_bars_words_and_buttons_go_over_into_the_next_ones(bar, qtbot):
    bar.show_message('Added 3 files.')
    sheet = moves._sheets[id(bar)]
    assert bar.text.text() == 'Added 3 files.'                      # there at once, for screen readers too
    sheet.go()
    bar.show_note('Update available: 9.9.9')
    sheet.go()
    motion.running(sheet, 'change').setCurrentTime(40)
    seen = bar.grab().toImage()
    place = bar.change.geometry()
    assert seen.pixelColor(place.x() + 1, place.y() + 1) == QColor(theme.PALETTE['raised'])      # no darker box behind what glides
    at_rest(qtbot)


def test_a_job_that_goes_on_starts_no_movement_in_the_bar(bar, qtbot):
    let = SimpleNamespace(go=False)

    def work(job):
        for percent in range(1, 6):
            job.report(percent * 10)
            QTest.qSleep(5)
        while not let.go:
            QTest.qSleep(5)
    job = bar.manager.submit('Convert', 'test', work)
    qtbot.waitUntil(lambda: job.progress == 50, timeout=5000)
    at_rest(qtbot)
    began = []
    job.changed.connect(lambda: began.append(id(bar) in moves._sheets))
    job.report(60)
    qtbot.waitUntil(lambda: bool(began), timeout=5000)
    assert began == [False] and '60%' in bar.text.text()
    let.go = True
    qtbot.waitUntil(lambda: not bar.manager.active(), timeout=5000)
    at_rest(qtbot)


def test_the_rows_of_activity_glide_when_a_job_comes_and_goes(qtbot):
    manager = jobs.JobManager()
    drawer = ActivityDrawer(manager, LogView())
    qtbot.addWidget(drawer)
    drawer.resize(800, 300)
    drawer.show()
    QTest.qWait(20)
    job = manager.submit('Convert', 'test', lambda _job: None)
    assert id(drawer.tree) in moves._sheets and drawer.tree.topLevelItemCount() == 1
    qtbot.waitUntil(lambda: not job.active, timeout=5000)
    at_rest(qtbot)
    drawer.panel.clear_finished()
    assert drawer.tree.topLevelItemCount() == 0 and not drawer.panel._states
    at_rest(qtbot)


# ----- small parts -----

def test_the_field_of_a_time_fades_and_what_was_typed_counts_at_once(holder, qtbot):
    mark, got = TimeMark('Start'), []
    mark.set_seconds(5.0, most=100.0)
    mark.typed.connect(got.append)
    shown(holder, mark)
    mark.edit()
    assert mark.editing and mark.field.graphicsEffect() is not None
    QTest.keyClicks(mark.field, '12')                               # it takes letters from the first moment
    QTest.keyClick(mark.field, Qt.Key.Key_Return)
    assert got == [12.0] and not mark.editing and ghosts(holder)
    at_rest(qtbot)
    assert not ghosts(holder)


def test_copied_goes_over_into_copy(holder, qtbot, tmp_path):
    row = ResultRow(SimpleNamespace(can_show=lambda *_: False), 'trim', room=30)
    row.keys.show()
    shown(holder, row)
    row._name_copy('Copied')
    assert row.copy_button.text() == 'Copied' and id(row) in moves._sheets
    at_rest(qtbot)


@pytest.mark.parametrize('app_look', ['monitors', 'monochrome'], indirect=True)
def test_stop_is_as_high_as_the_action_it_stands_for(qtbot, app_look):
    key = button('Join', lambda: None, 'main')
    qtbot.addWidget(key)
    high = key.sizeHint().height()
    set_action(key, True)
    assert key.sizeHint().height() == high


# ----- pages -----

@using('trim', 'convert')
def test_a_page_change_does_not_look_for_the_next_control(qtbot, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.show_tool('trim')
    at_rest(qtbot)
    key = QPushButton('inside', window.tool_widgets['trim'])
    key.show()
    key.setFocus()
    asked = []
    monkeypatch.setattr(taborder, 'move', lambda *_args: asked.append(1) or True)
    window.show_tool('convert')
    assert not asked and window.tabs.turning is False
    focus = QApplication.focusWidget()
    assert focus is None or focus.isVisible()                       # not on the page that is gone
    at_rest(qtbot)
    window.focusNextPrevChild(True)
    assert asked == [1]                                             # Tab does


def test_with_animations_off_all_of_it_is_there_at_once(holder, bar, monkeypatch):
    mark = TimeMark('Start')
    shown(holder, mark)
    monkeypatch.setenv(motion.ENV, 'off')
    bar.show_message('Added 3 files.')
    mark.edit()
    assert mark.field.graphicsEffect() is None
    mark.close_field()
    assert not moves._sheets and not ghosts(holder) and motion.at_rest()


def test_the_room_the_pages_ask_for_is_not_worked_out_for_those_that_are_not_seen(qtbot):
    """It is asked for twice at every page change, and laying out the words of all pages takes longer than opening one."""
    class Wrapped(QWidget):
        asked = 0

        def hasHeightForWidth(self):        # noqa: N802 (Qt's names)
            return True

        def heightForWidth(self, _width):   # noqa: N802
            Wrapped.asked += 1
            return 100
    pages = navigator.Pages()
    qtbot.addWidget(pages)
    for _ in range(3):
        pages.addWidget(Wrapped())
    pages.show()
    Wrapped.asked = 0
    assert pages.sizeHint() == pages.layout().sizeHint() and Wrapped.asked == 0
