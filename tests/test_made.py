"""Activity shows what a finished job made, whichever page it belongs to."""
import threading

import pytest
from PySide6.QtWidgets import QLabel

from app import activity, made, window_texts
from core import safety, widgets
from core.jobs import JobManager

pytestmark = pytest.mark.gui


@pytest.fixture
def activity_with(qtbot, isolated_settings):
    manager = JobManager()
    drawer = activity.ActivityDrawer(manager, activity.LogView())
    qtbot.addWidget(drawer)
    drawer.resize(900, 300)
    drawer.show()

    def run(work, title='Trim x'):
        job = manager.submit(title, 'tests', work, start=False)
        with qtbot.waitSignal(job.finished, timeout=8000):
            job.start()
        return job
    yield drawer.panel, run


def makes(*names, guard=None):
    def work(_job):
        mine = guard or made.guard()
        paths = []
        for name in names:
            with mine.workspace('test') as space:
                (space / 'result').write_bytes(name.encode())
                paths.append(mine.finalize(space / 'result', mine.folder('Trimmed'), name, kind='test'))
        return paths
    return work


@pytest.mark.parametrize('given', [True, False], ids=['guard of the page', 'guard made in the job'])
def test_show_file_takes_the_place_of_cancel_when_a_job_made_something(activity_with, monkeypatch, given):
    panel, run = activity_with
    shown = []
    monkeypatch.setattr(activity, 'show_file', lambda path, parent: shown.append(path))
    job = run(makes('a.mp4', guard=made.guard() if given else None))
    key = panel.cancel_button(job)
    assert key.isVisible() and key.text() == window_texts.JOB_SHOW_FILE and job.title in key.accessibleName()
    key.click()
    assert shown == made.files(job) and shown[0].name == 'a.mp4'
    menu = panel.menu_of(panel.items[job])
    assert menu.actions()[0].text() == window_texts.JOB_SHOW_FILE
    menu.actions()[0].trigger()
    assert len(shown) == 2


def test_of_several_files_the_last_one_is_shown(activity_with, monkeypatch):
    panel, run = activity_with
    shown = []
    monkeypatch.setattr(activity, 'show_file', lambda path, parent: shown.append(path.name))
    job = run(makes('a.png', 'b.png'))
    assert panel.cancel_button(job).text() == window_texts.JOB_SHOW_FILES
    panel.cancel_button(job).click()
    assert shown == ['b.png']


def test_a_job_that_made_nothing_has_no_key(activity_with):
    panel, run = activity_with
    job = run(lambda job: 'only looked')
    assert not panel.cancel_button(job).isVisible() and made.files(job) == []
    assert all(action.text() != window_texts.JOB_SHOW_FILE for action in panel.menu_of(panel.items[job]).actions())


def test_a_file_that_is_gone_is_said_so(activity_with, monkeypatch):
    panel, run = activity_with
    said, opened = [], []
    monkeypatch.setattr(widgets, '_say_missing', lambda parent, path, folder: said.append(path.name))
    monkeypatch.setattr(widgets, '_file_manager', lambda path, select: opened.append(path))
    job = run(makes('a.mp4'))
    made.files(job)[0].rename(made.files(job)[0].with_name('elsewhere.mp4'))
    panel.cancel_button(job).click()
    assert said == ['a.mp4'] and not opened


def test_every_job_has_its_own_files_and_the_folder_has_one_guard(isolated_settings):
    guard = made.guard()
    assert isinstance(guard, safety.OutputGuard) and guard.__dict__ is safety.current_guard().__dict__
    jobs = [type('Job', (), {})() for _ in range(2)]

    def work(job, name):
        threading.current_thread().job = job
        makes(name, guard=guard)(job)
    threads = [threading.Thread(target=work, args=(job, f'{number}.mp4')) for number, job in enumerate(jobs)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert [[path.name for path in made.files(job)] for job in jobs] == [['0.mp4'], ['1.mp4']]
    makes('outside.mp4', guard=guard)(None)             # no job at work: nobody's
    assert sum(len(made.files(job)) for job in jobs) == 2


def test_a_new_name_takes_the_place_of_the_old_one_and_a_backup_is_nothing_made(isolated_settings):
    job = type('Job', (), {})()
    guard = made.guard()
    guard.job = job
    path, = makes('a.mp4', guard=guard)(job)
    renamed = guard.rename_own(path, 'b.mp4')
    assert made.files(job) == [renamed]
    with guard.workspace('test') as space:
        (space / 'copy').write_bytes(b'copy')
        guard.finalize(space / 'copy', guard.folder('Originals'), 'mine.mp4', kind=made.BACKUP)
    assert made.files(job) == [renamed]


def test_saving_over_the_original_shows_the_original(activity_with, tmp_path):
    panel, run = activity_with
    original = tmp_path / 'mine.mp4'
    original.write_bytes(b'old')

    def work(_job):
        guard = made.guard()
        stamp = guard.stamp_original(original)
        with guard.workspace('test') as space:
            (space / 'result').write_bytes(b'new')
            guard.replace_original(space / 'result', stamp, trash=lambda path: path.replace(tmp_path / 'in the trash'))
    job = run(work)
    assert original.read_bytes() == b'new' and [path.name for path in made.files(job)] == ['mine.mp4']
    assert panel.cancel_button(job).text() == window_texts.JOB_SHOW_FILE


def test_empty_lists_say_what_belongs_there(activity_with, qtbot):
    panel, run = activity_with
    words = [each for each in panel.findChildren(QLabel) if each.text() == window_texts.JOBS_EMPTY]
    assert len(words) == 1 and words[0].isVisible()
    run(lambda job: True)
    qtbot.waitUntil(lambda: not words[0].isVisible(), timeout=2000)
    log = activity.LogView()
    qtbot.addWidget(log)
    log.show()
    assert log.empty.isVisible() and log.empty.text() == window_texts.LOG_EMPTY
    log.append_line('something')
    assert not log.empty.isVisible()
