"""A silent sign when long work is done and the user is in another app. Nothing real is shown: the call is replaced."""
import subprocess
import sys
from pathlib import Path

import pytest

from app import window as window_module
from app.window import MainWindow
from core import settings, system

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, monkeypatch):
    made = MainWindow()
    qtbot.addWidget(made)
    made.signs = []
    monkeypatch.setattr(made, 'alert', lambda: made.signs.append(1))
    monkeypatch.setattr(window_module, 'LONG_WORK_S', 0)
    monkeypatch.setattr(window_module.QApplication, 'activeWindow', lambda: None)       # another app is in front
    return made


def run(qtbot, window, work=lambda job: None, **options):
    ended = []
    window.jobs.ended.connect(ended.append)
    job = window.jobs.submit('Convert 9 videos', 'Convert', work, **options)
    qtbot.waitUntil(lambda: job in ended, timeout=5000)
    return job


def test_the_end_of_long_work_shows_a_sign(qtbot, window):
    assert window_module.LONG_WORK_S == 0 and settings.DEFAULTS[settings.TELL_WHEN_DONE] is True
    assert run(qtbot, window).worked_s > 0 and window.signs == [1]

    def fails(_job):
        raise ValueError('broken')
    run(qtbot, window, fails)
    assert window.signs == [1, 1]


def test_no_sign_for_what_is_short_quick_cancelled_or_seen(qtbot, window, monkeypatch):
    run(qtbot, window, ask_before_close=False)
    run(qtbot, window, lambda job: (job.cancel(), job.token.check()))
    monkeypatch.setattr(window_module.QApplication, 'activeWindow', lambda: window)
    run(qtbot, window)
    monkeypatch.setattr(window_module.QApplication, 'activeWindow', lambda: None)
    monkeypatch.setattr(window_module, 'LONG_WORK_S', 30)
    run(qtbot, window)
    window.settings.set(settings.TELL_WHEN_DONE, False)
    monkeypatch.setattr(window_module, 'LONG_WORK_S', 0)
    run(qtbot, window)
    assert window.signs == []


def test_one_sign_when_the_last_of_several_is_done(qtbot, window):
    import threading
    end = threading.Event()
    last = window.jobs.submit('Second', 'Convert', lambda job: end.wait(10))
    run(qtbot, window)
    assert window.signs == []
    end.set()
    qtbot.waitUntil(lambda: window.signs == [1], timeout=5000)
    assert not last.active


def test_the_program_ends_at_once_whatever_its_threads_do():
    """Closing while a job hangs."""
    code = 'import sys, threading, time; sys.path.insert(0, sys.argv[1]); from core import system;' \
           'threading.Thread(target=time.sleep, args=(60,)).start(); system.end_program(7)'
    from core import hidden
    ended = hidden.run([sys.executable, '-c', code, str(Path(__file__).parents[1])], timeout=20, stdout=subprocess.DEVNULL)
    assert ended.returncode == 7 and system.end_program.__doc__
