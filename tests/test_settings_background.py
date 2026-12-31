"""Settings are written in the background: the window never waits for the disk, and still nothing is lost, mixed up or half written."""
import json
import os
import random
import sys
import threading
import time
from pathlib import Path

import pytest

from core import hidden, settings
from core.settings import Settings
from tests.test_settings_busy import busy, saved, wait_until     # noqa: F401 (a fixture)

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def slow(monkeypatch):
    """A disk that takes its time, as one that has to wake up first."""
    class Slow:
        seconds, writes = 0.4, 0
    state, real = Slow(), os.fsync

    def fsync(handle):
        state.writes += 1
        time.sleep(state.seconds)
        real(handle)
    monkeypatch.setattr(settings.os, 'fsync', fsync)
    return state


@pytest.mark.alone
def test_the_window_does_not_wait_for_the_disk(tmp_path, slow):
    store, longest = Settings(tmp_path / 'settings.json'), 0
    for number in range(50):
        begun = time.perf_counter()
        store.set('parallel_files', number)
        store.update_section('player', volume=number)
        assert store.get('parallel_files') == number
        longest = max(longest, time.perf_counter() - begun)
        time.sleep(0.01)
    assert longest < 0.2
    assert store.flush() and saved(store.path)['parallel_files'] == 49 and saved(store.path)['player'] == {'volume': 49}
    assert slow.writes < 10                             # what is no longer the newest is not written


def test_closing_waits_for_a_disk_that_is_slower_than_its_patience(tmp_path, slow):
    store = Settings(tmp_path / 'settings.json')
    store.set('parallel_files', 1)
    wait_until(lambda: slow.writes == 1)                # it writes the first one now
    store.set('parallel_files', 2)
    assert store.flush(0) and saved(store.path)['parallel_files'] == 2


def test_a_disk_that_hangs_does_not_keep_the_app_for_ever(tmp_path, monkeypatch):
    held = threading.Event()
    monkeypatch.setattr(settings.os, 'fsync', lambda _handle: held.wait(20))
    monkeypatch.setattr(settings, 'WRITE_WAIT_S', 0.3)
    store = Settings(tmp_path / 'settings.json')
    store.set('parallel_files', 1)
    wait_until(lambda: store._file.locked())
    begun = time.monotonic()
    assert store.flush(0.1) is False and time.monotonic() - begun < 3
    held.set()
    assert store.flush(5) and saved(store.path)['parallel_files'] == 1


def test_the_file_only_goes_forward_and_is_always_whole(tmp_path, monkeypatch):
    """Many threads change settings while the disk is now quick, now slow, and refuses at times."""
    real, dice, seen = os.replace, random.Random(8), []

    def replace(source, target):
        time.sleep(dice.random() * 0.004)
        if dice.random() < 0.3:
            raise PermissionError(13, 'Access is denied', str(target))
        seen.append(json.loads(Path(source).read_bytes()))          # whole, or this fails
        real(source, target)
    monkeypatch.setattr(settings.os, 'replace', replace)
    monkeypatch.setattr(settings, 'SAVE_STEP_S', 0.001)
    monkeypatch.setattr(settings, 'RETRY_STEP_S', 0.002)
    store, wrong = Settings(tmp_path / 'settings.json'), []
    store.save_failed = wrong.append

    def change(name):
        try:
            for number in range(200):
                store.update_section(name, number=number)
                if number % 50 == 0:
                    assert store.flush(5)
        except Exception as error:
            wrong.append(error)
    threads = [threading.Thread(target=change, args=(f'page{one}',)) for one in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(60)
    assert store.flush(5) and not wrong
    for page in range(4):
        order = [one.get(f'page{page}', {}).get('number', -1) for one in seen]
        assert order == sorted(order) and order[-1] == 199
    assert saved(store.path) == seen[-1]
    wait_until(lambda: store._writer is None)


def test_a_failure_is_told_although_values_keep_changing(tmp_path, busy, monkeypatch):  # noqa: F811
    monkeypatch.setattr(settings, 'RETRY_S', 0.2)
    store, failures = Settings(tmp_path / 'settings.json'), []
    store.save_failed = failures.append
    end = time.monotonic() + 1
    while time.monotonic() < end:
        store.set('parallel_files', random.random())
        time.sleep(0.01)
    assert len(failures) == 1


def test_a_value_that_cannot_be_written_fails_where_it_is_set(tmp_path):
    with pytest.raises(TypeError):
        Settings(tmp_path / 'settings.json').set('player', {'no': object()})


PROGRAM = """
import os, sys, time
from core import hidden, settings
real = os.fsync
settings.os.fsync = lambda handle: (time.sleep(0.3), real(handle))
store = settings.current()
for number in range(20):
    store.set('parallel_files', number)
{end}
"""


@pytest.mark.parametrize('end, code', [('', 0), ('sys.exit(3)', 3), ('raise ValueError("a start that fails")', 1)])
def test_the_last_change_arrives_however_python_ends(tmp_path, end, code):
    path = tmp_path / 'settings.json'
    done = hidden.run([sys.executable, '-c', PROGRAM.format(end=end)], cwd=ROOT, env={**os.environ, 'VIDEO_MULTITOOL_CONFIG': str(path)},
                      capture_output=True, timeout=60)
    assert done.returncode == code and saved(path)['parallel_files'] == 19


def test_a_program_that_is_ended_by_force_leaves_a_whole_file(tmp_path):
    """Ended at any moment: the file has one of the values, the newest that had arrived, never half of one."""
    path, program = tmp_path / 'settings.json', PROGRAM.replace('0.3', '0.002').replace('range(20)', 'range(10**6)').replace('{end}', '')
    program = program.replace('    store.set(', '    time.sleep(0.001)\n    store.set(')
    for number in range(6):
        running = hidden.popen([sys.executable, '-c', program], cwd=ROOT, env={**os.environ, 'VIDEO_MULTITOOL_CONFIG': str(path)})
        before = path.stat().st_mtime_ns if path.exists() else 0
        wait_until(lambda: path.exists() and path.stat().st_mtime_ns != before, 20)
        time.sleep(0.05 + number * 0.013)
        running.kill()
        running.wait(10)
        assert Settings(path).problem is None


@pytest.mark.gui
def test_a_new_copy_reads_the_newest_values(qtbot, slow, monkeypatch):
    """Restarting: the new copy starts while this one still closes. Closing: another start may come as soon as no more files are taken."""
    from app import launch
    from app.window import MainWindow
    window, read = MainWindow(), []
    qtbot.addWidget(window)

    class Listener:
        def stop_listening(self):
            read.append(saved(window.settings.path)['appearance'])
    window.listener = Listener()
    monkeypatch.setattr(window, '_quit_application', lambda: None)
    monkeypatch.setattr(launch, 'start_new_copy', lambda *_: read.append(saved(window.settings.path)['appearance']))
    window.settings.set('appearance', 'dark')
    assert window.restart_app()
    assert len(read) >= 2 and set(read) == {'dark'}
