"""How much work a queue of 2,000 files makes, counted and not timed: a computer that is busy changes nothing about it."""
from collections import Counter

import pytest

from tools.player import listhead, logic, rows
from tools.player.loader import Loader

from .helpers import new_page, page  # noqa: F401

pytestmark = pytest.mark.gui
MANY = 2000


@pytest.fixture
def counted(monkeypatch):
    """How often what grows with the queue was done."""
    done = Counter()

    def count(owner, name):
        real = getattr(owner, name)

        def counting(*args, **named):
            done[name] += 1
            return real(*args, **named)
        monkeypatch.setattr(owner, name, counting)
    count(logic.Queue, 'times')
    count(logic.Queue, 'saved')
    count(rows.Entries, 'fresh')
    count(rows.Row, 'paint')
    monkeypatch.setattr(Loader, 'look_at', lambda _self, _entry: done.update(('look_at',)))
    monkeypatch.setattr(Loader, 'open', lambda _self, _entry: None)
    monkeypatch.setattr(Loader, 'measure', lambda _self, entries: done.update(measured=len(entries)))
    return done


@pytest.fixture
def long_queue(counted, new_page, tmp_path):            # noqa: F811
    page = new_page()                   # noqa: F811
    page.session.queue.add([tmp_path / f'{number:04d}.mp4' for number in range(MANY)])
    page.session._new_queue()
    page.session.open(page.session.queue.entries[0])
    page.queue.list.grab()
    counted.clear()
    return page


def test_playing_goes_through_the_queue_never(long_queue, counted, qtbot):
    """What happens thirty times a second."""
    for _ in range(300):
        long_queue.session.moved.emit(1.0)
    assert counted['times'] == counted['fresh'] == counted['saved'] == 0


def test_volume_and_sliders_do_not_go_through_it_either(long_queue, counted):
    for percent in range(50):
        long_queue.session.set_volume(percent)
        long_queue.session.set_equalizer(True, [percent / 10] * 10)
    long_queue.session.save(wait=True)
    counted.clear()
    long_queue.session.set_volume(77)
    long_queue.session.save(wait=True)
    assert counted['times'] == counted['fresh'] == counted['saved'] == 0        # the list is written only when it changed


def test_one_change_is_one_walk(long_queue, counted):
    session = long_queue.session
    session.remove(session.queue.entries[5:6])
    assert counted['fresh'] == 1 and counted['times'] <= 3
    counted.clear()
    session.open(session.queue.entries[700])
    assert counted['fresh'] == 0 and counted['times'] <= 2


def test_two_thousand_lengths_are_told_together(long_queue, counted, qtbot):
    session = long_queue.session
    for entry in session.queue.entries:
        entry.seconds = 60.0
        session._times = None
        session.entry_changed.emit(entry)
    assert counted['times'] == 0                                # not once for each
    qtbot.waitUntil(lambda: '33 h' in long_queue.queue.times.text(), timeout=20 * listhead.SOON)
    assert counted['times'] == 1


def test_only_rows_in_sight_are_painted_and_read(long_queue, counted):
    listed = long_queue.queue.list
    listed.grab()
    in_sight = 3 * (listed.viewport().height() // listed.high + 2)      # (the hidden platform paints them once more)
    assert 0 < counted['paint'] <= in_sight and counted['look_at'] <= in_sight
    long_queue.session.set_row_height(logic.COMPACT)
    counted.clear()
    listed.grab()
    assert counted['paint'] <= 3 * (listed.viewport().height() // listed.high + 2)


def test_lengths_are_asked_for_once(long_queue, counted, qtbot):
    session = long_queue.session
    session._measure()
    assert counted['measured'] == MANY
    for entry in session.queue.entries[:1500]:
        entry.asked = True
    counted.clear()
    session._measure()
    assert counted['measured'] == MANY - 1500


def test_a_search_walks_once_and_letters_are_prepared_once(long_queue, counted, monkeypatch):
    prepared = Counter()
    real = logic.folded
    monkeypatch.setattr(logic, 'folded', lambda text: prepared.update(('folded',)) or real(text))
    long_queue.find()
    counted.clear()
    for words in ('0', '00', '000', '0001'):
        long_queue.queue.find.setText(words)
    assert counted['fresh'] == 4 and len(long_queue.queue.list.entries.shown) == 1
    assert prepared['folded'] == MANY + 4 and long_queue.queue.found.text() == '1 of 2,000'


def test_a_changed_row_is_found_without_looking_for_it(long_queue):
    """2,000 lengths must not mean 2,000 walks through 2,000 rows."""
    entries = long_queue.queue.list.entries

    class Untouched(list):
        def __contains__(self, _what):
            raise AssertionError('walked')
        index = __iter__ = __contains__
    entries.shown = Untouched(entries.shown)
    last = max(entries.place, key=entries.place.get)
    long_queue.queue.list._entry_changed(last)
    assert entries.place[last] == MANY - 1
    entries.shown = [entries.shown[number] for number in range(MANY)]
