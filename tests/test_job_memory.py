"""Finished jobs do not pile up in memory in a long session."""
import gc
import weakref
from types import SimpleNamespace

import pytest

from core import jobs as jobs_module
from core.jobs import DONE, JobManager

pytestmark = pytest.mark.gui


class Result:
    """Stands for a big result, and for what a job's function holds on to."""


def test_a_finished_job_lets_go_of_its_result_after_everyone_had_it(qtbot):
    manager, seen = JobManager(), []
    held = Result()

    def work(job, held=held):
        job.log('read it')
        return Result()
    job = manager.submit('Read', 'Convert', work, on_done=lambda result: seen.append(weakref.ref(result)), start=False)
    job.finished.connect(lambda _result: seen.append(type(job.result)))         # one that was added later, as Settings does
    kept = weakref.ref(held)
    del work, held
    job.start()
    qtbot.waitUntil(lambda: len(seen) == 2 and job.fn is None, timeout=5000)
    job.thread.join(5)
    assert seen[1] is Result                                   # still there while the handlers ran
    gc.collect()
    assert seen[0]() is None and kept() is None and job.result is None
    assert job.state == DONE and job.lines() == ['read it'] and manager.jobs == [job]      # Details still work


def test_a_result_is_kept_while_the_job_still_tells_others_that_it_finished(qtbot):
    """On a busy computer the first listener was served, and the result forgotten, before the last one was told."""
    manager, telling = JobManager(), [True]
    job = manager.submit('Read', 'Convert', lambda job: None, start=False)
    job.state, job.result, job.thread = DONE, 'videos', SimpleNamespace(is_alive=lambda: telling[0])
    manager._let_go(job)
    assert job.result == 'videos'
    telling[0] = False
    qtbot.waitUntil(lambda: job.result is None and job.fn is None, timeout=5000)


def test_only_the_newest_finished_jobs_stay_in_activity(qtbot, monkeypatch):
    from app.activity import ActivityDrawer, LogView
    monkeypatch.setattr(jobs_module, 'KEPT_JOBS', 3)
    manager = JobManager()
    drawer = ActivityDrawer(manager, LogView())
    qtbot.addWidget(drawer)
    waiting = manager.submit('waiting', 'Convert', lambda job: None, start=False)
    for number in range(6):
        job = manager.submit(f'job {number}', 'Convert', lambda job: None)
        qtbot.waitUntil(lambda job=job: job.fn is None, timeout=5000)
    assert [job.title for job in manager.jobs] == ['waiting', 'job 3', 'job 4', 'job 5']
    rows = [drawer.tree.topLevelItem(n).text(0) for n in range(drawer.tree.topLevelItemCount())]
    assert rows == ['job 5', 'job 4', 'job 3', 'waiting'] and len(drawer.panel.items) == 4
    assert waiting.active                                       # a job that has not ended is never taken away
    drawer.panel.clear_finished()
    assert manager.jobs == [waiting] and list(drawer.panel.items) == [waiting]


def test_the_log_names_no_file(qtbot, tmp_path):
    from core import media
    lines, name = [], tmp_path / 'private.mp4'
    manager = JobManager(lines.append)

    def unexpected(job):
        raise ValueError(f'odd: {name}')
    ended = [manager.submit('Reading', 'test', work) for work in (lambda job: media.read(name), unexpected)]
    qtbot.waitUntil(lambda: all(job.state == jobs_module.FAILED for job in ended) and len(lines) >= 2)
    log = '\n'.join(lines)
    assert 'private' not in log and str(tmp_path) not in log
    assert 'private.mp4' in ended[0].error and 'test_job_memory.py' in log          # said on the page; where it happened stays


def test_a_late_listener_finds_the_result_even_when_the_window_was_busy_all_the_time(qtbot):
    """The worst order: the job ended and was let go of before the window told anybody."""
    manager, seen = JobManager(), []
    job = manager.submit('Read', 'Convert', lambda job: Result(), on_done=lambda _result: None, start=False)
    job.finished.connect(lambda _result: seen.append(type(job.result)))
    job.start()
    job.thread.join(5)                      # every answer waits in the window's queue now
    manager._let_go(job)
    assert seen == [] and job.result is not None
    qtbot.waitUntil(lambda: job.fn is None, timeout=5000)
    assert seen == [Result] and job.result is None
