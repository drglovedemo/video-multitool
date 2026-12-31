"""Jobs nobody asked for (core/jobs.py, ``quiet=True``): Activity lists them, and nothing else speaks of them."""
import threading

import pytest

from core.errors import MultitoolError
from core.jobs import DONE, FAILED, RUNNING, JobManager
from tests.test_waiting_jobs import Work

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot):
    from app.window import MainWindow
    made = MainWindow()
    qtbot.addWidget(made)
    made.show()
    qtbot.waitUntil(lambda: not made.jobs.active(), timeout=15000)
    return made


def running(qtbot, job):
    qtbot.waitUntil(lambda: job.state == RUNNING, timeout=5000)


def test_activity_lists_it_and_the_bottom_bar_says_nothing(qtbot, window):
    bar = window.bottom_bar
    qtbot.waitUntil(lambda: bool(bar.currentMessage()), timeout=15000)          # "Ready", once the programs were looked for
    before = bar.currentMessage()
    said, work = [], Work()
    bar.text.setText = lambda text, real=bar.text.setText: (said.append(text), real(text))
    job = window.jobs.submit('Fetch', 'Updates', work, quiet=True)
    running(qtbot, job)
    job.report(40, 'Downloading')
    qtbot.wait(30)
    assert job in window.drawer.panel.items and bar.currentMessage() == before and not bar.progress.isVisibleTo(bar)
    assert '1' not in bar.button.text()
    work.end.set()
    qtbot.waitUntil(lambda: job.state == DONE, timeout=5000)
    failed = window.jobs.submit('Fetch', 'Updates', lambda _job: (_ for _ in ()).throw(MultitoolError('No internet.')), quiet=True)
    qtbot.waitUntil(lambda: failed.state == FAILED, timeout=5000)
    qtbot.wait(30)
    assert set(said) <= {before} and bar.currentMessage() == before and 'No internet.' in str(
        [window.drawer.panel.items[failed].text(column) for column in range(6)])


def test_closing_asks_nothing_and_stops_it(qtbot, window, monkeypatch):
    from app import window as window_module
    asked = []
    monkeypatch.setattr(window_module, 'confirm', lambda *args, **more: asked.append(args) or False)
    job = window.jobs.submit('Fetch', 'Updates', Work(), quiet=True)
    running(qtbot, job)
    assert window.quit_app() and not asked and job.token.cancelled and not job.thread.is_alive()


def test_other_work_is_still_asked_about(qtbot, window, monkeypatch):
    from app import window as window_module
    asked = []
    monkeypatch.setattr(window_module, 'confirm', lambda *args, **more: asked.append(args) or False)
    window.jobs.submit('Fetch', 'Updates', Work(), quiet=True)
    work = Work()
    job = window.jobs.submit('Convert', 'Convert', work, heavy=True)
    running(qtbot, job)
    assert not window.quit_app() and '1' in asked[0][2]
    work.end.set()


def test_it_gives_no_sign_keeps_nothing_awake_and_holds_no_video_up(qtbot, window, monkeypatch):
    from app import window as window_module
    signs, awake = [], []
    monkeypatch.setattr(window_module, 'LONG_WORK_S', 0)
    monkeypatch.setattr(window_module.QApplication, 'activeWindow', staticmethod(lambda: None))
    monkeypatch.setattr(window, 'alert', lambda: signs.append(True))
    monkeypatch.setattr(window.jobs._awake, 'keep', awake.append)
    work, video = Work(), Work()
    job = window.jobs.submit('Fetch', 'Updates', work, quiet=True)
    running(qtbot, job)
    assert set(awake) <= {False}
    convert = window.jobs.submit('Convert', 'Convert', video, heavy=True)
    running(qtbot, convert)                         # beside it, not after it
    video.end.set()
    qtbot.waitUntil(lambda: len(signs) == 1, timeout=5000)          # a video that is done gives its sign, whatever goes on quietly
    work.end.set()
    qtbot.waitUntil(lambda: job.state == DONE, timeout=5000)
    qtbot.wait(50)
    assert len(signs) == 1


def test_what_makes_a_video_is_never_quiet(qtbot):
    manager = JobManager()
    with pytest.raises(ValueError):
        manager.submit('Convert', 'Convert', lambda job: None, quiet=True, heavy=True)
    end = threading.Event()
    quiet = manager.submit('Fetch', 'Updates', lambda job: end.wait(5), quiet=True)
    assert manager.active() == [quiet] and manager.at_work() == [] and not quiet.ask_before_close
    end.set()
    manager.stop(5)
