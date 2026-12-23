"""The window around the pages, background jobs, and pages kept apart from each other (hidden windows; no mouse or keyboard)."""
import time

import pytest

from app import registry
from app.window import MainWindow, ToolError
from core.errors import MultitoolError
from core.jobs import CANCELLED, DONE, FAILED, JobManager

pytestmark = pytest.mark.gui


def test_job_runs_and_reports(qtbot):
    manager = JobManager()

    def work(job):
        for i in range(5):
            job.report(i * 20, f'step {i}')
        return 'result'

    job = manager.submit('test', 'tests', work, start=False)
    with qtbot.waitSignal(job.finished, timeout=5000) as blocker:
        job.start()     # listen first: a quick job could otherwise finish before the wait begins
    assert blocker.args == ['result'] and job.state == DONE and job.progress == 100


def test_finished_jobs_have_no_cancel_in_activity_even_after_the_list_is_laid_out(qtbot):
    """The list shows every widget in a row again whenever it lays its rows out: a finished job's Cancel must not come back."""
    import threading
    from app.activity import ActivityDrawer, LogView
    manager = JobManager()
    drawer = ActivityDrawer(manager, LogView())
    qtbot.addWidget(drawer)
    release = threading.Event()
    quick = manager.submit('Quick job', 'tests', lambda job: True, start=False, ask_before_close=False)
    slow = manager.submit('Slow job', 'tests', lambda job: release.wait(10), start=False, ask_before_close=False)
    with qtbot.waitSignal(quick.finished, timeout=5000):
        quick.start()
    slow.start()
    drawer.resize(800, 300)
    drawer.show()
    qtbot.waitExposed(drawer)
    qtbot.wait(50)                              # the list lays its rows out
    assert quick.state == DONE and drawer.panel.cancel_button(quick).isHidden()
    assert drawer.panel.cancel_button(slow).isVisible()
    with qtbot.waitSignal(slow.finished, timeout=5000):
        release.set()
    drawer.resize(820, 320)                     # laid out again
    qtbot.wait(50)
    assert drawer.panel.cancel_button(slow).isHidden()


def test_job_failure_and_cancel(qtbot):
    manager = JobManager()

    def fails(job):
        raise MultitoolError('nope')

    job = manager.submit('fail', 'tests', fails)
    qtbot.waitUntil(lambda: job.state == FAILED, timeout=5000)
    assert job.error == 'nope'

    def slow(job):
        while True:
            job.token.check()
            time.sleep(0.01)

    job = manager.submit('slow', 'tests', slow)
    qtbot.waitUntil(lambda: job.state == 'Running', timeout=5000)
    job.cancel()
    qtbot.waitUntil(lambda: job.state == CANCELLED, timeout=5000)


def opened_window(qtbot) -> MainWindow:
    window = MainWindow()
    qtbot.addWidget(window)
    return window


def test_every_page_found_is_in_the_bar_in_order_and_settings_comes_last(qtbot):
    window = opened_window(qtbot)
    found = [loaded.spec for loaded in registry.discover()]
    assert found, 'no pages in tools/'
    assert [page.title for page in window.tabs.pages] == [spec.title for spec in found] + ['Settings']
    assert list(window.tool_widgets) == [spec.id for spec in found]
    broken = {name: page.details for name, page in window.tool_widgets.items() if isinstance(page, ToolError)}
    assert broken == {}
    assert window.stack.widget(window.stack.count() - 1) is window.settings_page


def test_a_page_whose_folder_is_broken_does_not_stop_the_others(qtbot, monkeypatch):
    real = registry.discover()
    monkeypatch.setattr(registry, 'discover', lambda: [*real, registry.LoadedTool('broken', None, 'Traceback: boom')])
    window = opened_window(qtbot)
    titles = [page.title for page in window.tabs.pages]
    assert titles == [loaded.spec.title for loaded in real] + ['broken', 'Settings']
    shown = window.stack.widget(titles.index('broken'))
    assert isinstance(shown, ToolError) and shown.details == 'Traceback: boom'
    window.tabs.pages[titles.index('broken')].button.click()
    assert window.stack.currentWidget() is shown
    for loaded in real:
        window.show_tool(loaded.name)
        assert window.current_id() == loaded.name


@pytest.mark.parametrize('failing', [loaded.name for loaded in registry.discover()])
def test_a_page_that_fails_while_it_is_built_shows_its_error_and_the_rest_works(qtbot, monkeypatch, failing):
    original = registry.widget_class

    def load(spec):
        if spec.id == failing:
            raise ImportError('a part is missing')
        return original(spec)

    monkeypatch.setattr(registry, 'widget_class', load)
    window = opened_window(qtbot)
    assert isinstance(window.tool_widgets[failing], ToolError)
    assert 'a part is missing' in window.tool_widgets[failing].details
    assert [name for name, page in window.tool_widgets.items() if isinstance(page, ToolError)] == [failing]
    window.show_tool(failing)
    assert window.stack.currentWidget() is window.tool_widgets[failing]
    window.show_tool('settings')
    assert window.stack.currentWidget() is window.settings_page


def test_pages_are_told_when_they_are_shown_and_hidden_and_one_that_fails_at_it_is_only_logged(qtbot, monkeypatch):
    window = opened_window(qtbot)
    first = next(iter(window.tool_widgets.values()))
    told, lines = [], []

    def fails():
        told.append('hidden')
        raise RuntimeError('no sound card')
    monkeypatch.setattr(first, 'shown', lambda: told.append('shown'), raising=False)
    monkeypatch.setattr(first, 'hidden', fails, raising=False)
    monkeypatch.setattr(window.sink, 'write', lines.append)
    window.show_tool('settings')
    assert told == ['hidden'] and window.stack.currentWidget() is window.settings_page
    assert len(lines) == 1 and 'no sound card' in lines[0]
    window.tabs.open(0)
    assert told == ['hidden', 'shown']


def test_no_part_of_the_window_is_shown_as_a_window_of_its_own_while_it_is_built(qtbot):
    """Showing a widget before it is put into the page makes it a separate window for a moment, which costs time at every
    start and can flash on the screen."""
    from PySide6.QtCore import QEvent, QObject
    from PySide6.QtWidgets import QApplication, QWidget

    stray = []

    class Spy(QObject):
        def eventFilter(self, watched, event):
            if (event.type() == QEvent.Type.Show and isinstance(watched, QWidget) and watched.isWindow()
                    and watched.windowType().name not in ('ToolTip', 'Popup')):
                stray.append(f'{type(watched).__name__} {watched.objectName()!r}')
            return False

    spy = Spy()
    QApplication.instance().installEventFilter(spy)
    try:
        win = MainWindow()
        qtbot.addWidget(win)
    finally:
        QApplication.instance().removeEventFilter(spy)
    assert stray == []
