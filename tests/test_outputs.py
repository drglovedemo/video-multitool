"""The choice of a sound output: by name, away and back again, and never on the window's time. No output is ever opened."""
from __future__ import annotations

import threading
import time

import pytest

from core.playback import errands
from core.playback.outputs import Output, Outputs

DESK, HEAD = Output('d1', 'Desk speakers', 'desk'), Output('h1', 'Headphones', 'head')


@pytest.fixture
def outputs(qtbot):
    made = Outputs(read=lambda: made.now)
    made.now, made.told = [DESK, HEAD], []
    made.moved.connect(lambda: made.told.append(made.used.name if made.used else None))
    yield made
    errands.close()


def asked(outputs, qtbot):
    outputs.ask()
    qtbot.waitUntil(lambda: not outputs._errands.busy(), timeout=5000)


def test_without_a_choice_it_is_the_systems_own(outputs, qtbot):
    asked(outputs, qtbot)
    assert outputs.there == [DESK, HEAD] and outputs.used is None and not outputs.missing and outputs.told == []


def test_unplugged_the_systems_own_is_used_and_the_choice_comes_back(outputs, qtbot):
    outputs.choose('h1', 'Headphones')
    assert outputs.used is None and not outputs.missing             # nobody knows yet
    qtbot.waitUntil(lambda: outputs.used == HEAD, timeout=5000)
    outputs.now = [DESK]
    asked(outputs, qtbot)
    assert outputs.used is None and outputs.missing and outputs.key == 'h1'
    outputs.now = [HEAD, DESK]
    asked(outputs, qtbot)
    assert outputs.used == HEAD and not outputs.missing and outputs.told == ['Headphones', None, 'Headphones']
    outputs.choose('')
    assert outputs.used is None and outputs.told[-1] is None


def test_the_same_name_in_another_socket_is_the_same_choice(outputs, qtbot):
    outputs.choose('old', 'Headphones')
    asked(outputs, qtbot)
    assert outputs.used == HEAD
    outputs.now = [HEAD, Output('h2', 'Headphones', 'other')]
    asked(outputs, qtbot)
    assert outputs.used is None                                     # two of that name: neither is guessed


def test_news_in_a_row_are_asked_about_once(outputs, qtbot):
    count = []
    outputs.read = lambda: count.append(1) or [DESK]
    for _ in range(6):
        outputs.changed()
    qtbot.waitUntil(lambda: outputs.there == [DESK], timeout=5000)
    assert len(count) == 1


def test_a_slow_driver_never_holds_the_window(outputs, qtbot):
    threads = []

    def slow():
        threads.append(threading.current_thread())
        time.sleep(0.6)
        return [HEAD]
    outputs.read = slow
    outputs.key = 'h1'
    began = time.perf_counter()
    outputs.ask()
    assert outputs.used is None and time.perf_counter() - began < 0.2
    qtbot.waitUntil(lambda: outputs.used == HEAD, timeout=5000)
    assert threads[0] is not threading.main_thread()


def test_a_question_that_fails_changes_nothing(outputs, qtbot):
    asked(outputs, qtbot)

    def fails():
        raise OSError('the driver is gone')
    outputs.read = fails
    asked(outputs, qtbot)
    assert outputs.there == [DESK, HEAD]


def test_the_driver_is_asked_without_pythons_lock():
    """Qt's own library has the question (else the window would wait for a slow driver)."""
    from core.playback import outputs as module
    assert module._question() is not None
