"""What a copy of the app that crashed left behind goes at the next start; what a running one uses stays (core/running.py)."""
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from core import hidden, running, safety
from core.safety import OutputGuard

ROOT = Path(__file__).resolve().parents[1]
COPY = '''
import os, sys, time
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from core import running, safety
assert running.start(Path(sys.argv[2]))
guard = safety.OutputGuard(sys.argv[3])
with guard.workspace('Converted') as one, safety.local_workspace() as two:
    (one / 'half.mp4').write_bytes(b'x' * 1000)
    (two / 'half.wav').write_bytes(b'x')
    print(os.getpid(), one, two, sep='|', flush=True)
    time.sleep(60)
'''


@pytest.fixture
def copy(tmp_path):
    """Another copy of the app in the middle of its work: (what ends it at once, its two temporary folders)."""
    process = hidden.popen([sys.executable, '-c', COPY, str(ROOT), str(tmp_path / 'config'), str(tmp_path / 'out')],
                           stdout=subprocess.PIPE, text=True, encoding='utf-8')
    number, *folders = process.stdout.readline().strip().split('|')

    def crash():
        if process.poll() is None:
            try:                                # the copy itself: in a .venv on Windows ``process`` only started it
                os.kill(int(number), signal.SIGTERM if os.name == 'nt' else signal.SIGKILL)
            except OSError:
                process.kill()
            process.wait(10)
    yield crash, [Path(path) for path in folders]
    crash()
    process.stdout.close()


@pytest.fixture(autouse=True)
def not_noted():
    yield
    running.stop()


def test_what_a_dead_copy_left_goes_at_once_and_what_a_running_one_uses_stays(copy, tmp_path):
    crash, folders = copy
    config = tmp_path / 'config'
    assert running.start(config)
    assert safety.sweep_dead(config) == [] and all(folder.is_dir() for folder in folders)
    crash()
    assert OutputGuard(tmp_path / 'out').sweep_workspaces() == []           # by its age it would stay for a day
    assert sorted(safety.sweep_dead(config)) == sorted(folders)
    assert not any(folder.exists() for folder in folders) and (tmp_path / 'out' / 'Converted').is_dir()
    assert [path.stem for path in (config / running.FOLDER).glob('*.lock')] == [running.this()]


def test_only_the_apps_own_temporary_folders_are_deleted(tmp_path):
    """Whatever the list says: it could have been changed."""
    kept = [tmp_path / 'Holiday', tmp_path / '.videomultitool-mine', tmp_path / '.videomultitool-0123456789', tmp_path / 'x' / '..']
    target = tmp_path / 'target'
    for folder in (*kept[:3], target, tmp_path / 'x', gone := tmp_path / '.videomultitool-01234567'):
        folder.mkdir()
        (folder / 'film.mp4').write_bytes(b'x')
    link = tmp_path / '.videomultitool-89abcdef'
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError:                             # Windows allows it only to some accounts
        pass
    lists = tmp_path / running.FOLDER
    lists.mkdir()
    (lists / 'dead.lock').write_bytes(b'')
    (lists / 'dead.txt').write_bytes(b'\n'.join(os.fsencode(path) for path in (*kept, link, gone, 'relative', '')))
    assert safety.sweep_dead(tmp_path) == [gone]
    assert all((folder / 'film.mp4').is_file() for folder in (*kept[:3], target))
    assert not list(lists.iterdir())


def test_an_ordinary_end_leaves_no_note(tmp_path):
    assert running.start(tmp_path) and running.this()
    with OutputGuard(tmp_path / 'out').workspace('Converted'):
        assert list((tmp_path / running.FOLDER).glob('*.txt'))
    running.stop()
    assert running.this() is None and not list((tmp_path / running.FOLDER).iterdir())


def test_without_the_real_app_nothing_is_noted(tmp_path):
    with OutputGuard(tmp_path / 'out').workspace('Converted'):
        pass
    assert running.dead(tmp_path) == {} and not (tmp_path / running.FOLDER).exists()


def test_a_folder_that_cannot_hold_the_note_stops_nothing(tmp_path):
    (tmp_path / running.FOLDER).write_bytes(b'a file is in the way')
    assert running.start(tmp_path) is False
    with OutputGuard(tmp_path / 'out').workspace('Converted') as work:
        assert work.is_dir()


def test_what_a_copy_that_runs_uses_is_never_old(copy, tmp_path, monkeypatch):
    """A page that stays open for days keeps its folder, also when another copy starts and clears up."""
    crash, (_, used) = copy
    config, later = tmp_path / 'config', time.time() + 2 * safety.STALE_AFTER
    assert used in running.in_use(config)
    here = tmp_path / 'temp'                    # only a folder of the test is cleared up, never the computer's own
    here.mkdir()
    monkeypatch.setattr(tempfile, 'tempdir', str(here))
    kept, left = here / f'{safety.LOCAL_PREFIX}kept', here / f'{safety.LOCAL_PREFIX}left'
    for place in (kept, left):
        place.mkdir()
    with open(next((config / 'running').glob('*.txt')), 'ab') as names:         # as if that copy had made it there
        names.write(os.fsencode(kept) + b'\n')
    assert safety.sweep_local(now=later, spare=running.in_use(config)) == [left] and kept.exists()
    crash()
    assert running.in_use(config) == set()
    assert safety.sweep_local(now=later, spare=running.in_use(config)) == [kept]
