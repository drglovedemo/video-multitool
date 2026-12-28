"""What a crash left undone: written down while Convert works, offered at the next start, never started by itself."""
import errno
import threading

import pytest
from conftest import make_clip

from core import running, settings, unfinished
from tools.convert import leftover, logic, rows, texts
from tools.convert.ui import ConvertPage

PATHS = ['/films/a.mp4', '/films/Day 1/b.mp4', '/films/c.mp4']


@pytest.fixture(autouse=True)
def folder_of_notes(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, 'config_path', lambda: tmp_path / 'config' / 'settings.json')
    yield tmp_path / 'config' / unfinished.FOLDER
    unfinished._at_work.clear()
    running.stop()


def crash():
    """What a new start of the app finds: nothing of the old one runs any more."""
    unfinished._at_work.clear()


def noted(**choice):
    notes = leftover.Notes({**logic.DEFAULTS, **choice})
    for key, path in enumerate(PATHS):
        notes.put(key, path, ('films', 'Day 1') if key == 1 else ())
    notes.write()
    return notes


# ---------- the notes ----------

def test_the_rest_comes_back_with_its_choices_and_folders():
    notes = noted(preset='custom', quality='same', format='mkv', folders=True)
    notes.done(0)
    crash()
    before = leftover.found()
    assert before.files == PATHS[1:] and before.total == 3 and before.folders == {PATHS[1]: ('films', 'Day 1')}
    assert (before.choice['quality'], before.choice['format'], before.choice['folders']) == ('same', 'mkv', True)
    before.forget()
    assert leftover.found() is None


def test_what_joins_and_what_is_taken_off_is_written_too(folder_of_notes):
    notes = noted()
    notes.done(0)
    notes.put(7, '/films/late.mp4')
    notes.drop(2)
    notes.write()
    assert len(list(folder_of_notes.iterdir())) == 1        # in place of the first one
    crash()
    before = leftover.found()
    assert before.files == [PATHS[1], '/films/late.mp4'] and before.total == 3


def test_nothing_is_left_after_the_end(folder_of_notes):
    notes = noted()
    notes.end()
    notes.write()                       # the timer came a moment too late
    notes.done(1)
    crash()
    assert leftover.found() is None and not list(folder_of_notes.iterdir())


def test_what_ends_while_it_is_being_written_is_crossed_off(monkeypatch):
    notes = noted()
    began = unfinished.begin

    def slow(*args):
        work = began(*args)
        notes.done(1)
        return work
    monkeypatch.setattr(unfinished, 'begin', slow)
    notes.write()
    crash()
    assert leftover.found().files == [PATHS[0], PATHS[2]]


def test_a_full_drive_keeps_what_was_written_before(monkeypatch):
    def full(_handle):
        raise OSError(errno.ENOSPC, 'No space left on device')
    notes = noted()
    with monkeypatch.context() as patch:
        patch.setattr(unfinished.os, 'fsync', full)
        notes.put(9, 'C:/late.mp4')
        notes.write()
    notes.done(1)
    crash()
    assert leftover.found().files == [PATHS[0], PATHS[2]]


def test_the_end_while_it_is_being_written(monkeypatch):
    notes, ending = noted(), []
    began = unfinished.begin

    def slow(*args):
        ending.append(threading.Thread(target=notes.end))
        ending[0].start()
        return began(*args)
    monkeypatch.setattr(unfinished, 'begin', slow)
    notes.write()
    ending[0].join(5)
    crash()
    assert leftover.found() is None


@pytest.mark.parametrize('choices', [{}, {'choice': 5, 'folders': [], 'total': 'x'},
                                     {'choice': {'preset': 'hologram', 'megabytes': []}, 'folders': {PATHS[0]: [1]}, 'total': True}])
def test_notes_of_another_version(choices):
    unfinished.begin('convert', PATHS, choices)
    crash()
    before = leftover.found()
    assert before.files == PATHS and before.total == 3 and before.folders == {} and before.choice == logic.DEFAULTS


# ---------- the page ----------

@pytest.fixture
def make_page(qtbot, ctx):
    made = []

    def new():
        page = ConvertPage(ctx)
        qtbot.addWidget(page)
        page.resize(960, 600)
        page.show()
        made.append(page)
        return page
    yield new
    for page in made:
        page.shutdown()


@pytest.fixture
def videos(tmp_path):
    where = tmp_path / 'videos'
    where.mkdir()
    return [make_clip(where / f'{name}.mp4', seconds=1) for name in ('one', 'two', 'three')]


def left_by_a_crash(files, done=0, **choice):
    notes = leftover.Notes({**logic.DEFAULTS, **choice})
    for key, path in enumerate(files):
        notes.put(key, path, ('Trip',))
    notes.write()
    for key in range(done):
        notes.done(key)
    crash()


def all_read(page, qtbot):
    qtbot.waitUntil(lambda: page._reading == 0 and all(row.state != rows.READING for row in page.rows.values()), timeout=30000)


def test_without_a_crash_nothing_is_offered(make_page):
    assert not make_page().offer.isVisible()


def test_the_rest_is_put_back_and_does_not_start(make_page, qtbot, videos, ctx):
    left_by_a_crash(videos, done=1, preset='custom', quality='small', folders=True)
    page = make_page()
    assert page.offer.isVisible() and texts.LEFT_SOME.format(count=2, total=3) in [
        child.text() for child in page.offer.children() if hasattr(child, 'text')]
    page.put_back.click()
    all_read(page, qtbot)
    assert [row.path for row in page.rows.values()] == videos[1:] and all(row.state == rows.READY for row in page.rows.values())
    assert not page.working() and not page.offer.isVisible()
    assert page.command.choice['quality'] == 'small' and page.command.preset.value() == 'custom' and page.command.folders.isChecked()
    assert ctx.settings.get('convert')['quality'] == 'small'            # remembered like any other choice
    assert not make_page().offer.isVisible()        # asked once
    page.press()
    qtbot.waitUntil(lambda: page.job is not None and not page.working() and page.queue is None, timeout=60000)
    assert all((ctx.guard().folder('Converted', 'Trip') / path.name).is_file() for path in videos[1:])


def test_no_thanks_forgets_them(make_page, videos):
    left_by_a_crash(videos)
    page = make_page()
    page.forget.click()
    assert not page.offer.isVisible() and not page.rows and not make_page().offer.isVisible()


def test_files_that_are_gone_are_said(make_page, qtbot, videos, ctx):
    said = []
    ctx.bus.message.connect(said.append)
    left_by_a_crash(videos)
    videos[0].rename(videos[0].with_name('moved.mp4'))
    page = make_page()
    page.put_back.click()
    all_read(page, qtbot)
    qtbot.waitUntil(lambda: bool(said), timeout=5000)
    assert len(page.rows) == 2 and 'one.mp4' in said[0]


def test_what_is_at_work_is_written_down_and_taken_away_again(make_page, qtbot, videos, monkeypatch, folder_of_notes):
    """Also a video that joins later; one taken off is not offered."""
    page, go, started = make_page(), threading.Event(), threading.Event()
    make = logic.encode.make

    def slow(*args, **more):
        started.set()
        go.wait(20)
        return make(*args, **more)
    monkeypatch.setattr(logic.encode, 'make', slow)
    page.accept_files(videos[:2])
    all_read(page, qtbot)
    page.press()
    qtbot.waitUntil(started.is_set, timeout=10000)
    page.accept_files(videos[2:])
    all_read(page, qtbot)
    listed = list(page.rows.values())
    page.take_off(listed[2])
    qtbot.waitUntil(lambda: not page.note_timer.isActive() and page.notes._work is not None
                    and len(page.notes._rest) == 2 and page.notes._one_at_a_time.acquire(blocking=False), timeout=10000)
    page.notes._one_at_a_time.release()
    crash()
    before = leftover.found()
    assert before.files == [str(path) for path in videos[:2]] and before.total == 2
    go.set()
    qtbot.waitUntil(lambda: not page.working() and page.queue is None, timeout=60000)
    assert [row.state for row in page.rows.values()] == [rows.DONE] * 2 and not list(folder_of_notes.iterdir())


def test_closing_by_hand_while_it_waits_leaves_nothing(make_page, qtbot, videos, ctx, folder_of_notes):
    go = threading.Event()
    other = ctx.jobs.submit('Cut a film', 'Trim', lambda job: go.wait(20), heavy=True)
    page = make_page()
    page.accept_files(videos[:1])
    all_read(page, qtbot)
    page.press()
    qtbot.waitUntil(lambda: folder_of_notes.is_dir() and any(folder_of_notes.iterdir()), timeout=5000)
    page.job.cancel()
    page.shutdown()
    assert not list(folder_of_notes.iterdir())
    go.set()
    other.thread.join(5)
