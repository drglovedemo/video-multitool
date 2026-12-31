"""The queue's rules and its memory. No window, no files opened."""
import json
from pathlib import Path

import pytest

from core.loudness import percent_of
from tools.player import logic, texts, texts_es_mx
from tools.player.logic import ALL, OFF, ONE, Queue


def queue_of(names: str, current: int | None = None) -> Queue:
    queue = Queue()
    queue.add([Path(f'/videos/{name}.mp4') for name in names])
    if current is not None:
        queue.choose(queue.entries[current])
    return queue


def letters(queue) -> str:
    return ''.join(entry.path.stem for entry in queue.entries)


def test_a_file_is_in_the_queue_once():
    queue = queue_of('ab')
    new, already = queue.add([Path('/videos/b.mp4'), Path('/videos/c.mp4'), Path('/videos/c.mp4')])
    assert [entry.path.stem for entry in new] == ['c'] and already == [queue.entries[1]]
    assert letters(queue) == 'abc'


def test_adding_after_a_file_puts_the_new_ones_there():
    queue = queue_of('abc')
    queue.add([Path('/videos/x.mp4'), Path('/videos/y.mp4')], after=queue.entries[0])
    assert letters(queue) == 'axybc'


@pytest.mark.parametrize('chosen, to, expected', [('a', 3, 'bcad'), ('d', 0, 'dabc'), ('ac', 4, 'bdac'), ('bc', 2, 'abcd'), ('b', 1, 'abcd')])
def test_files_are_moved_together_and_keep_their_order(chosen, to, expected):
    queue = queue_of('abcd')
    queue.move([entry for entry in queue.entries if entry.path.stem in chosen], to)
    assert letters(queue) == expected


def test_play_next_puts_files_after_the_current_one():
    queue = queue_of('abcd', 1)
    queue.play_next([queue.entries[3], queue.entries[1]])
    assert letters(queue) == 'abdc'


@pytest.mark.parametrize('repeat, expected, by_itself', [(OFF, None, None), (ALL, 'a', 'a'), (ONE, None, 'c')])
def test_after_the_last_file(repeat, expected, by_itself):
    queue = queue_of('abc', 2)
    queue.repeat = repeat
    stems = [entry and entry.path.stem for entry in (queue.following(), queue.following(by_itself=True))]
    assert stems == [expected, by_itself]


def test_files_that_cannot_be_played_are_passed_over():
    queue = queue_of('abcd', 0)
    queue.entries[1].problem, queue.entries[2].gone = 'broken', True
    assert queue.following().path.stem == 'd'
    queue.choose(queue.entries[3])
    assert queue.before().path.stem == 'a'


@pytest.mark.parametrize('removed, following', [('b', 'c'), ('bc', 'd'), ('ab', 'c'), ('bcd', None)])
def test_when_the_current_file_is_removed_it_goes_on_with_what_followed_it(removed, following):
    queue = queue_of('abcd', 1)
    assert queue.remove([entry for entry in queue.entries if entry.path.stem in removed])
    assert queue.current is None
    found = queue.following()
    assert (found and found.path.stem) == following


def test_removing_another_file_leaves_the_current_one():
    queue = queue_of('abc', 1)
    assert not queue.remove([queue.entries[0]])
    assert queue.current.path.stem == 'b' and queue.place == 0


@pytest.mark.parametrize('names, broken', [('a', ''), ('abc', 'bc')])
def test_shuffled_and_repeated_the_only_file_comes_again(names, broken):
    queue = queue_of(names, 0)
    queue.shuffle, queue.repeat = True, ALL
    for entry in queue.entries:
        entry.problem = 'broken' if entry.path.stem in broken else ''
    for _ in range(3):
        assert queue.following(by_itself=True) is queue.current
        queue.choose(queue.current)
    queue.repeat = OFF
    assert queue.following(by_itself=True) is None


def test_shuffled_every_file_comes_once_and_previous_goes_back_the_same_way():
    queue = queue_of('abcdef', 0)
    queue.shuffle = True
    order = [queue.current]
    while (entry := queue.following(by_itself=True)) is not None:
        queue.choose(entry)
        order.append(entry)
    assert sorted(entry.path.stem for entry in order) == list('abcdef')
    back = []
    while (entry := queue.before()) is not None:
        queue.choose(entry)
        back.append(entry)
    assert back == order[-2::-1]
    queue.repeat = ALL
    assert queue.following(by_itself=True) is not None


def test_the_queue_comes_back_as_it_was():
    queue = queue_of('abc', 1)
    queue.repeat, queue.shuffle, queue.entries[0].seconds = ALL, True, 12.5
    again = Queue()
    again.restore(json.loads(json.dumps(queue.saved())))
    assert letters(again) == 'abc' and again.current is again.entries[1] and again.entries[0].seconds == 12.5
    assert (again.repeat, again.shuffle) == (ALL, True)


@pytest.mark.parametrize('saved', [
    {}, {'queue': 'x', 'current': 'y'}, {'queue': [1, None, ['a'], [5, 5], ['', 1]], 'current': 0, 'repeat': 7, 'shuffle': 'yes'},
    {'queue': [['/a.mp4', 'long'], ['/b.mp4', float('nan')], ['/c.mp4', -3]], 'current': True, 'repeat': None}])
def test_settings_somebody_edited_do_no_harm(saved):
    queue = Queue()
    queue.restore(saved)
    assert queue.current is None and queue.repeat == OFF and not queue.shuffle
    assert all(entry.seconds is None for entry in queue.entries)


def test_presets_are_recognized_and_named_in_both_languages():
    for name, gains in logic.PRESETS.items():
        assert logic.preset_of(list(gains)) == name and len(gains) == 10
    assert logic.preset_of([1] * 10) == logic.OWN
    for words in (texts, texts_es_mx):
        assert set(words.PRESETS) == {*logic.PRESETS, logic.OWN}


def test_what_is_remembered_is_understood():
    assert [percent_of(value) for value in (55, 250, 'x', None, True, 12.4)] == [55, 100, 100, 100, 100, 12]
    assert [logic.speed_text(speed) for speed in (0.25, 1.0, 1.5)] == ['0.25×', '1×', '1.5×']
