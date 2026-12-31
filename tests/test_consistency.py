"""What must look and read the same on every page."""
import importlib
import inspect
import re
import threading
import time
from pathlib import Path

import pytest
from PySide6.QtWidgets import QPushButton, QWidget

from app import autostart, texts, window_texts
from app.settings.computer import texts as computer_texts
from app.window import MainWindow
from core import jobs
from core.widgets import MenuButton, SettingRow, Switch

pytestmark = pytest.mark.gui


ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def window(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1280, 800)
    win.show()
    qtbot.waitUntil(lambda: not win.jobs.active(), timeout=20000)
    return win


def test_an_and_sign_in_a_menu_is_no_shortcut_mark(qtbot):
    arrow = MenuButton('Genre')
    qtbot.addWidget(arrow)
    assert arrow.add_action('R&B/Soul', lambda: None).text() == 'R&&B/Soul'       # Qt shows "&&" as "&"


def test_the_bottom_bar_shows_the_running_job_and_counts_waiting_ones_apart(window):
    bar, manager = window.bottom_bar, window.jobs
    running, waiting = (jobs.Job(title, 'Convert', None, manager, ask_before_close=False) for title in ('Converting', 'Waiting its turn'))
    running.state, running.progress = jobs.RUNNING, 64
    manager.jobs += [running, waiting]                              # the one that waits was added last
    bar.refresh()
    assert bar.text.text() == 'Converting · 64%'
    assert bar.button.text() == window_texts.ACTIVITY_BOTH.format(running=1, count=2) == 'Activity · 1 of 2 running'
    running.state = jobs.DONE
    bar.refresh()
    assert bar.text.text() == 'Waiting its turn' and bar.button.text() == window_texts.ACTIVITY_WAITING.format(count=1)
    waiting.state = jobs.RUNNING
    bar.refresh()
    assert bar.button.text() == window_texts.ACTIVITY_RUNNING.format(count=1)
    del manager.jobs[-2:]
    bar.refresh()


def test_a_switch_ends_where_other_controls_end(qtbot):
    holder = QWidget()
    qtbot.addWidget(holder)
    ends = []
    for control in (QPushButton('Choose'), Switch()):
        row = SettingRow('A setting', '', control)
        row.setParent(holder)
        row.resize(600, 60)
        row.layout().activate()
        room = Switch.MARGIN if isinstance(control, Switch) else 0          # its track is drawn inside this
        ends.append(control.geometry().right() - room)
    assert ends[0] == ends[1]


def test_a_start_set_up_for_another_copy_is_a_warning(qtbot, fake_run_registry, monkeypatch):
    monkeypatch.setattr('core.system.IS_WINDOWS', True)
    fake_run_registry.values[(autostart.RUN_KEY, autostart.NAME)] = r'"C:\old\pythonw.exe" "C:\old\run.pyw" --background'
    win = MainWindow()
    qtbot.addWidget(win)
    note = win.settings_page.computer.start_note
    assert note.text() == computer_texts.START_MOVED and note.property('role') == 'warning'


def test_every_page_is_built_inside_the_window(window):
    """A page moved in after it was built has its whole look worked out twice (20-60 ms a page)."""
    for page in window.tool_widgets.values():
        assert 'parent' in inspect.signature(type(page).__init__).parameters, type(page).__name__


# ---------- one word per thing ----------

def _strings(value):
    """Every text inside a constant of a texts module: plain, Plural, tuple or dictionary."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, (tuple, list)):
        for item in value:
            yield from _strings(item)
    elif hasattr(value, 'one'):
        yield value.one
        yield value.other


def _texts(name):
    module = importlib.import_module(name)
    return {key: list(_strings(value)) for key, value in vars(module).items() if key.isupper()}


SPANISH = sorted('.'.join(path.relative_to(ROOT).with_suffix('').parts) for folder in ('app', 'core', 'tools')
                 for path in (ROOT / folder).rglob('*texts_es_mx.py'))


@pytest.mark.parametrize('name', SPANISH)
def test_the_spanish_texts_use_one_word_per_thing(name):
    """The app is "la app", an unsaved edit is a "cambio", quotes are “ ” everywhere."""
    wrong = {key: text for key, texts in _texts(name).items() for text in texts
             if re.search(r'\bla aplicación\b|\besta aplicación\b|\bedici(?:ón|ones) sin guardar\b|[«»]', text)}
    assert wrong == {}


@pytest.mark.parametrize('name', SPANISH + [name.removesuffix('_es_mx') for name in SPANISH])
def test_no_job_is_named_after_a_file(name):
    """A job's title stands before each of its lines in the log, and the log never names a file."""
    wrong = {key: text for key, texts in _texts(name).items() if 'JOB' in key for text in texts
             if re.search(r'{(name|file|path|folder)}', text)}
    assert wrong == {}


def test_a_stopped_job_says_so_once(window, qtbot):
    started = threading.Event()

    def work(job):
        started.set()
        while True:
            job.token.check()
            time.sleep(0.005)
    cancel_all = window.drawer.cancel_all
    assert not cancel_all.isEnabled()                       # nothing runs
    job = window.jobs.submit('Stopped', 'test', work, ask_before_close=False)
    qtbot.waitUntil(started.is_set)
    qtbot.waitUntil(cancel_all.isEnabled)
    job.cancel()
    qtbot.waitUntil(lambda: job.state == jobs.CANCELLED)
    qtbot.waitUntil(lambda: window.drawer.panel.items[job].text(1) == 'Cancelled')
    assert not cancel_all.isEnabled()


def test_a_finished_job_on_top_does_not_cut_the_cancel_button_of_a_running_one(window, qtbot):
    """Every row of the job list is as high as the first one; a finished job's hidden Cancel keeps its place."""
    window.toggle_drawer()
    panel = window.drawer.panel
    running, short = (jobs.Job(title, 'Convert', None, window.jobs) for title in ('Converting', 'Read'))
    for job in (running, short):                                    # the newest job is shown on top
        job.state = jobs.RUNNING
        panel.add(job)
        panel.cancel_button(job).setMinimumHeight(32)               # higher than a line of text, as with the app's look
    button = panel.cancel_button(running)
    qtbot.waitUntil(button.isVisible, timeout=5000)
    short.state = jobs.DONE
    panel.update_job(short)
    panel.tree.doItemsLayout()                                      # as when a job is added or the window resized
    qtbot.wait(50)
    row = panel.tree.visualItemRect(panel.items[running])
    assert not panel.cancel_button(short).isVisible() and button.isVisible()
    assert row.height() >= 32
