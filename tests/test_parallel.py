"""Working on several files at once: same results, order, errors and Cancel as one at a time."""
import json
import threading
import time

import pytest

from core import parallel
from core.errors import Cancelled, MultitoolError
from core.proc import CancelToken
from core.safety import MANIFEST, OutputGuard


def test_results_keep_order_and_errors_dont_stop_others():
    def fn(index, value):
        time.sleep(0.02 * (5 - index))      # later items finish first
        if value == 'bad':
            raise MultitoolError('bad file')
        return value.upper()

    outcomes = parallel.run_all(fn, ['a', 'b', 'bad', 'd', 'e'], workers=4)
    assert outcomes[:2] == ['A', 'B'] and outcomes[3:] == ['D', 'E']
    assert isinstance(outcomes[2], MultitoolError)


def test_runs_at_most_workers_at_once():
    lock, running, peak = threading.Lock(), [0], [0]

    def fn(index, value):
        with lock:
            running[0] += 1
            peak[0] = max(peak[0], running[0])
        time.sleep(0.03)
        with lock:
            running[0] -= 1
        return value

    assert parallel.run_all(fn, range(12), workers=3) == list(range(12))
    assert peak[0] == 3


def test_cancel_leaves_the_rest_unstarted():
    token = CancelToken()
    started = []

    def fn(index, value):
        started.append(index)
        if index == 1:
            token.cancel()
        time.sleep(0.02)
        token.check()
        return value

    outcomes = parallel.run_all(fn, range(10), workers=2, cancel=token)
    assert len(started) <= 3
    assert all(isinstance(o, Cancelled) or o is parallel.NOT_RUN or o == i for i, o in enumerate(outcomes))
    assert outcomes[-1] is parallel.NOT_RUN


def test_a_bug_is_raised_not_hidden():
    def fn(index, value):
        if index == 2:
            raise ZeroDivisionError('bug')
        return value

    with pytest.raises(ZeroDivisionError):
        parallel.run_all(fn, range(6), workers=3)
    with pytest.raises(ZeroDivisionError):
        parallel.run_all(fn, range(6), workers=1)


def test_one_worker_is_a_plain_loop():
    seen = []
    parallel.run_all(lambda i, v: seen.append(threading.current_thread()), range(3), workers=1)
    assert set(seen) == {threading.current_thread()}


def test_name_order_publishes_same_names_in_list_order():
    order = parallel.NameOrder(['a.mp4', 'b.mp4', 'a.mp4', 'a.mp4'])
    published = []

    def fn(index, value):
        try:
            time.sleep({0: 0.15, 1: 0.0, 2: 0.0, 3: 0.05}[index])
            with order.turn(index):
                published.append(index)
        finally:
            order.finish(index)

    parallel.run_all(fn, range(4), workers=4)
    # b.mp4 never waits; the a.mp4 items publish 0, then 2, then 3, although 0 finishes last.
    assert published.index(1) == 0
    assert [i for i in published if i != 1] == [0, 2, 3]


def test_workers_from_settings(isolated_settings):
    assert parallel.file_workers() == parallel.auto_files() == 1        # one video keeps the whole processor busy
    isolated_settings.set('parallel_files', 2)
    assert parallel.file_workers() == 2
    isolated_settings.set('parallel_files', 50)
    assert parallel.file_workers() == parallel.MOST_FILES == 2
    isolated_settings.set('parallel_files', 'nonsense')
    assert parallel.file_workers() == parallel.auto_files()


def test_progress_is_the_average_of_items():
    seen = []
    meter = parallel.Progress(4, seen.append)
    meter.set(0, 100)
    meter.set(1, 50)
    meter.set(2, None)
    assert seen == [25.0, 37.5]


# ---------- the manifest is cached, but never stale ----------

def test_manifest_cache_sees_outside_changes(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    with guard.workspace('Convert') as temp:
        (temp / 'a.txt').write_text('a')
        made = guard.finalize(temp / 'a.txt', guard.folder('Convert'), 'a.txt')
    assert guard.is_own(made)
    # Another copy of the app (or a person) rewrites the manifest: the change is seen at once.
    manifest = guard.root / MANIFEST
    manifest.write_text(json.dumps({}), 'utf-8')
    assert not guard.is_own(made)
    other = OutputGuard(tmp_path / 'Out')
    guard.record(made, kind='test')
    assert other.is_own(made) and guard.is_own(made)


def test_manifest_copies_are_independent(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    with guard.workspace('Convert') as temp:
        (temp / 'a.txt').write_text('a')
        guard.finalize(temp / 'a.txt', guard.folder('Convert'), 'a.txt')
    with guard._lock:
        guard._load().clear()
    assert len(guard.entries()) == 1


def test_records_from_many_threads_are_all_kept(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')

    def make(index, _):
        with guard.workspace('Convert') as temp:
            (temp / 'x.txt').write_text(str(index))
            return guard.finalize(temp / 'x.txt', guard.folder('Convert'), 'x.txt')

    paths = parallel.run_all(make, range(20), workers=8)
    assert len({p.name for p in paths}) == 20
    assert len(guard.entries()) == 20 and all(guard.is_own(p) for p in paths)
