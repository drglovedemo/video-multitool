"""One video is made at a time (core/jobs.py, ``heavy=True``): the next job waits, says so, and can be cancelled, hurried or closed."""
import threading

import pytest

from core import awake, texts
from core.jobs import CANCELLED, DONE, FAILED, QUEUED, RUNNING, JobManager

pytestmark = pytest.mark.gui


class Work:
    """A job's work that goes on until ``end`` is set, or its job is cancelled."""

    def __init__(self):
        self.begun, self.end = threading.Event(), threading.Event()

    def __call__(self, job):
        self.begun.set()
        while not self.end.wait(0.01):
            job.token.check()
        return 'made'


@pytest.fixture
def manager(qtbot):
    made = JobManager()
    yield made
    made.stop(5)


def begin(manager, count, **options):
    works = [Work() for _ in range(count)]
    return works, [manager.submit(f'Convert {number}', 'Convert', work, heavy=True, **options) for number, work in enumerate(works, 1)]


def test_the_second_job_waits_says_for_what_and_then_works(qtbot, manager):
    works, jobs = begin(manager, 3)
    qtbot.waitUntil(lambda: jobs[0].state == RUNNING and all(job.waiting and job.message for job in jobs[1:]), timeout=5000)
    assert not jobs[0].waiting and not works[1].begun.is_set() and not works[2].begun.is_set()
    assert [job.state for job in jobs[1:]] == [QUEUED, QUEUED] and all(job.active for job in jobs)
    assert jobs[1].message == texts.JOB_WAITING.format(title='Convert 1')
    works[0].end.set()
    qtbot.waitUntil(works[1].begun.is_set, timeout=5000)            # in the order in which they came
    qtbot.waitUntil(lambda: jobs[2].message == texts.JOB_WAITING.format(title='Convert 2'), timeout=5000)
    assert not works[2].begun.is_set() and jobs[1].message == ''
    works[1].end.set()
    works[2].end.set()
    qtbot.waitUntil(lambda: all(job.state == DONE for job in jobs), timeout=5000)


def test_other_jobs_never_wait(qtbot, manager):
    begin(manager, 1)
    quick = manager.submit('Read', 'Convert', lambda job: 'read')
    qtbot.waitUntil(lambda: quick.state == DONE, timeout=5000)


def test_a_waiting_job_can_be_cancelled_and_never_begins(qtbot, manager):
    works, jobs = begin(manager, 3)
    told = []
    jobs[1].finished.connect(told.append)
    qtbot.waitUntil(lambda: jobs[1].waiting, timeout=5000)
    jobs[1].cancel()
    qtbot.waitUntil(lambda: told == [None], timeout=5000)
    assert jobs[1].state == CANCELLED and not works[1].begun.is_set() and jobs[0].state == RUNNING
    works[0].end.set()
    qtbot.waitUntil(works[2].begun.is_set, timeout=5000)


def test_start_now_does_not_wait(qtbot, manager):
    works, jobs = begin(manager, 2)
    qtbot.waitUntil(lambda: jobs[1].waiting, timeout=5000)
    jobs[1].start_now()
    qtbot.waitUntil(works[1].begun.is_set, timeout=5000)
    assert jobs[0].state == RUNNING and not jobs[1].waiting


def test_a_job_that_fails_or_hangs_while_it_is_cancelled_holds_nobody_up(qtbot, manager):
    def fails(_job):
        raise ValueError('a bug')
    stuck = threading.Event()
    failed = manager.submit('Fails', 'Convert', fails, heavy=True)
    hangs = manager.submit('Hangs', 'Convert', lambda job: stuck.wait(20), heavy=True)
    last = Work()
    waits = manager.submit('Waits', 'Convert', last, heavy=True)
    try:
        qtbot.waitUntil(lambda: failed.state == FAILED and hangs.state == RUNNING and waits.waiting, timeout=5000)
        hangs.cancel()
        qtbot.waitUntil(last.begun.is_set, timeout=5000)
    finally:
        stuck.set()


def test_closing_the_app_ends_the_waiting_ones_too(qtbot, manager):
    works, jobs = begin(manager, 3)
    qtbot.waitUntil(lambda: jobs[2].waiting, timeout=5000)
    assert manager.stop(5) is True
    assert not any(work.begun.is_set() for work in works[1:]) and not manager.active()


def test_activity_shows_that_it_waits(qtbot, manager):
    from app.activity import ActivityDrawer, LogView
    drawer = ActivityDrawer(manager, LogView())
    qtbot.addWidget(drawer)
    _works, jobs = begin(manager, 2)
    qtbot.waitUntil(lambda: 'Convert 1' in drawer.panel.items[jobs[1]].text(1), timeout=5000)
    assert drawer.panel.items[jobs[1]].text(1).startswith(texts.JOB_STATES[QUEUED])


# ---------- the computer stays awake meanwhile ----------

@pytest.fixture
def told(monkeypatch):
    seen = []
    monkeypatch.setattr(awake, '_wanted', set())
    monkeypatch.setattr(awake, '_tell', lambda computer, screen: seen.append((computer, screen)))
    return seen


def test_the_computer_stays_awake_while_the_users_work_runs(qtbot, told, manager):
    works, jobs = begin(manager, 2)
    qtbot.waitUntil(lambda: told == [(True, False)], timeout=5000)      # its screen may go dark
    works[0].end.set()
    works[1].end.set()
    qtbot.waitUntil(lambda: told == [(True, False), (False, False)], timeout=5000)
    assert all(job.state == DONE for job in jobs)


def test_a_quick_check_keeps_nothing_awake(qtbot, told, manager):
    work = Work()
    job = manager.submit('Check', 'app', work, ask_before_close=False)
    qtbot.waitUntil(lambda: job.state == RUNNING, timeout=5000)
    work.end.set()
    qtbot.waitUntil(lambda: job.state == DONE, timeout=5000)
    assert told == []


def test_a_job_and_a_film_together(told):
    """Before, the end of one would have let the computer sleep over the other."""
    job, film = awake.Awake(screen=False), awake.Awake()
    for one, on in ((job, True), (film, True), (film, True), (film, False), (job, False)):
        one.keep(on)
    assert told == [(True, False), (True, True), (True, False), (False, False)]


def test_hidden_runs_tell_the_computer_nothing(monkeypatch, qapp):
    import ctypes
    if hasattr(ctypes, 'windll'):
        monkeypatch.setattr(ctypes, 'windll', None)
    awake._tell(True, True)


def test_a_job_the_system_gives_no_thread_fails_and_holds_nobody_up(qtbot, manager, monkeypatch):
    def refuse(_thread):
        raise RuntimeError("can't start new thread")
    said = []
    with monkeypatch.context() as short:
        short.setattr(threading.Thread, 'start', refuse)
        lost = manager.submit('Convert 1', 'Convert', Work(), heavy=True)
    lost.finished.connect(said.append)              # as a page does, once it has the job
    lost.failed.connect(said.append)
    (work,), (after,) = begin(manager, 1)
    qtbot.waitUntil(work.begun.is_set, timeout=5000)
    qtbot.waitUntil(lambda: len(said) == 2, timeout=5000)
    assert lost.state == FAILED and said == [texts.UNEXPECTED, None] and 'thread' in lost.details
    assert manager.active() == [after]
    work.end.set()
    qtbot.waitUntil(lambda: after.state == DONE, timeout=5000)
