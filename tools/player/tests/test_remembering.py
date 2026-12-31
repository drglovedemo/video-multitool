"""Where films were left, the queue's changes taken back, and what is kept between two starts."""
import json
import time
from pathlib import Path

import pytest

from core import loudness
from core.widgets import shortcut_text
from tools.player import logic, places, session as session_module, texts

from .helpers import add, new_page, page, playing, ready, stay, videos  # noqa: F401
from .test_queue import letters, queue_of


@pytest.fixture
def short_films(monkeypatch):
    """Six seconds count as a long film."""
    monkeypatch.setattr(places, 'LONG', 5.0)
    monkeypatch.setattr(places, 'FROM', 1.0)


# ----- places -----

def test_only_long_films_in_the_middle_are_kept(tmp_path):
    kept = places.Places(tmp_path / 'player.json')
    for name, seconds, length, film in (('film', 1200, 5400, True), ('short', 100, 300, True), ('begun', 10, 5400, True),
                                        ('seen', 5300, 5400, True), ('song', 1200, 5400, False)):
        kept.keep(Path(name), seconds, length, film)
    assert [kept.of(Path(name)) for name in ('film', 'short', 'begun', 'seen', 'song')] == [1200, 0, 0, 0, 0]
    assert kept.last(Path('song')) == 1200 and kept.last(Path('film')) is None
    kept.save(wait=True)
    again = places.Places(tmp_path / 'player.json')
    assert again.of(Path('film')) == 1200 and again.last(Path('song')) == 1200
    again.forget(Path('film'))
    assert again.of(Path('film')) == 0


def test_no_more_than_so_many_films(tmp_path, monkeypatch):
    monkeypatch.setattr(places, 'MOST', 3)
    kept = places.Places(tmp_path / 'player.json')
    for number in range(5):
        kept.keep(Path(str(number)), 1200, 5400, True)
    assert [bool(kept.of(Path(str(number)))) for number in range(5)] == [False, False, True, True, True]


@pytest.mark.parametrize('text', ['', '{', '[]', '{"version": 1}', '{"version": 1, "last": [3, "x"], "films": {"a": "b"}}', 'null'])
def test_a_damaged_file_is_no_harm(tmp_path, text):
    (tmp_path / 'player.json').write_text(text)
    assert places.Places(tmp_path / 'player.json').of(Path('a')) == 0


def test_a_film_goes_on_where_it_was_left(page, qtbot, videos, short_films):            # noqa: F811
    add(page, qtbot, videos)
    session = page.session
    film, short = session.queue.entries[2], session.queue.entries[0]
    session.open(film)
    ready(page, qtbot)
    session.seek(3.0)
    session.open(short)
    ready(page, qtbot)
    assert session.position == 0 and page.from_start.isHidden()
    session.open(film)
    ready(page, qtbot)
    assert session.position == pytest.approx(3.0, abs=0.1) and not page.from_start.isHidden()
    page.from_start.click()
    assert session.position == 0 and page.from_start.isHidden()


def test_a_film_seen_to_its_end_starts_again(page, qtbot, videos, short_films):            # noqa: F811
    add(page, qtbot, videos[2:])
    page.session.seek(4.0)
    page.session._keep_place()
    assert page.session._places.of(page.session.current.path) == pytest.approx(4.0, abs=0.1)
    page.session.seek(5.5)
    page.session.toggle()
    qtbot.waitUntil(lambda: page.player.position > 5.8 and not page.player.playing, timeout=10000)
    assert page.session._places.of(page.session.current.path) == 0


def test_after_a_power_cut_the_place_is_there(new_page, qtbot, videos, monkeypatch):            # noqa: F811
    """Nothing is closed: only what was written while it played is there."""
    monkeypatch.setattr(session_module, '_PLACE_EVERY', 300)
    first = new_page()
    add(first, qtbot, videos[2:])
    first.session.save()                                    # the queue as the settings have it, at 0
    first.session.toggle()
    playing(first, qtbot, beyond=2.0)
    file = first.session._places.path
    qtbot.waitUntil(lambda: json.loads(file.read_text('utf-8'))['last'][1] > 1.0, timeout=5000)
    first.session._closed = True                            # as if the power went: it writes nothing more
    again = new_page()
    ready(again, qtbot)
    assert again.session.position > 1.0


# ----- the queue taken back -----

def test_clearing_is_taken_back(page, qtbot, videos):            # noqa: F811
    said = []
    page.ctx.bus.message.connect(said.append)
    add(page, qtbot, videos)
    page.session.open(page.session.queue.entries[2])
    ready(page, qtbot)
    page.session.seek(3.0)
    page.session.clear()
    assert page.stack.currentIndex() == 0 and not page.bring_back.isHidden() and shortcut_text('Ctrl+Z') in said[-1]
    page.bring_back.click()
    ready(page, qtbot)
    session = page.session
    assert [entry.name for entry in session.queue.entries] == ['a.mp4', 'b.mp4', 'c.mp4']
    assert session.current.name == 'c.mp4' and session.position == pytest.approx(3.0, abs=0.1) and not page.player.playing
    session.undo(1)
    assert len(session.queue) == 0
    qtbot.keyClick(page, 'z', session_control())
    assert len(session.queue) == 3


def session_control():
    from PySide6.QtCore import Qt
    return Qt.KeyboardModifier.ControlModifier


def test_every_change_is_one_step(page, qtbot, videos):            # noqa: F811
    add(page, qtbot, videos)
    session = page.session

    def names():
        return ''.join(entry.path.stem for entry in session.queue.entries)
    a, b, c = session.queue.entries
    session.toggle()
    playing(page, qtbot, 'a.mp4')
    session.move([c], 0)
    session.move([c], 0)                                    # nothing changed: no step
    session.play_next([c])
    session.remove([b])
    assert names() == 'ac'
    session.undo()
    assert names() == 'acb'
    session.undo()
    assert names() == 'cab'
    session.undo()
    assert names() == 'abc' and page.player.playing         # what plays goes on
    session.sort()
    assert not session.can_undo(1) or names() == 'abc'


def test_history_has_an_end():
    history = logic.History()
    for number in range(80):
        history.note(number)
    steps = 0
    while history.can(-1):
        assert history.go(-1, 'now') == 79 - steps
        steps += 1
    assert steps == logic.MOST_UNDONE


def test_sorting_counts_numbers_as_numbers():
    queue = logic.Queue()
    queue.add([Path(f'/v/{name}') for name in ('part 10.mp4', 'Part 2.mp4', 'part 1.mp4')])
    queue.sort()
    assert [entry.name for entry in queue.entries] == ['part 1.mp4', 'Part 2.mp4', 'part 10.mp4']


def test_a_very_long_queue_keeps_the_open_file():
    queue = logic.Queue()
    queue.add([Path(f'/v/{number}.mp4') for number in range(5000)])
    queue.choose(queue.entries[4990])
    saved = queue.saved()
    assert len(saved['queue']) == logic.MOST_REMEMBERED and saved['queue'][saved['current']][0].endswith('4990.mp4')
    assert len(queue_of('abc', 1).saved()['queue']) == 3 and letters(queue_of('ab')) == 'ab'


# ----- sound and speed -----

def test_every_step_of_the_volume_is_heard_alike():
    assert loudness.loudness(100) == 1 and loudness.loudness(0) == 0
    steps = [loudness.loudness(percent) for percent in range(0, 101, 5)]
    assert steps == sorted(steps) and loudness.loudness(50) == pytest.approx(0.15, abs=0.01)
    for before in range(0, 101, 10):                        # what was saved sounds the same (a step of the slider at most beside it)
        now = loudness.volume_from_before(before)
        assert min(abs(loudness.loudness(now + near) - before / 100) for near in (-1, 0, 1) if 0 <= now + near <= 100) < 0.06


def test_a_volume_from_before_is_taken_over_once(new_page, ctx):            # noqa: F811
    ctx.settings.update_section('player', volume=50)
    first = new_page().session
    volume = first.volume
    assert volume == loudness.volume_from_before(50) > 80
    first.save()
    assert new_page().session.volume == volume


def test_the_speed_is_kept_and_said(new_page, qtbot, videos):            # noqa: F811
    first = new_page()
    add(first, qtbot, videos[2:])
    first.session.set_speed(1.5)
    first.shutdown()
    said = []
    first.ctx.bus.message.connect(said.append)
    again = new_page()
    ready(again, qtbot)
    assert again.session.speed == 1.5 and again.speed.text() == '1.5×'
    assert said == [texts.SPEED_KEPT.format(speed='1.5×')]


# ----- own equalizer settings -----

def test_own_equalizer_settings_have_names(new_page, qtbot):            # noqa: F811
    first = new_page()
    panel = first.equalizer
    panel.bands[2].setValue(7)
    panel.ask_name()
    panel.name.setText('Kitchen')
    qtbot.keyClick(panel.name, '\r')
    assert panel.preset.text() == 'Kitchen' and panel.keep.isHidden()
    panel.session.set_equalizer(True, logic.PRESETS['bass'])
    assert panel.preset.text() == texts.PRESETS['bass']
    first.shutdown()
    again = new_page().equalizer
    next(action for action in again.preset.menu.actions() if action.text() == 'Kitchen').trigger()
    assert again.session.gains[2] == 7 and again.preset.text() == 'Kitchen'
    assert again.remove.isVisible()
    again.remove.trigger()
    assert again.session.own == {} and again.preset.text() == texts.PRESETS['own']


@pytest.mark.parametrize('saved', [None, 3, {'x': 'y'}, {'x': [1]}, {'x': [99] * 10}, {'': [0] * 10}, {'x': [True] * 10}])
def test_damaged_own_settings_are_left_out(saved):
    assert logic.own_presets(saved) == {}


def test_choosing_thousands_is_quick(page, tmp_path):            # noqa: F811
    entries, _ = page.session.queue.add([tmp_path / f'{number}.mp4' for number in range(5000)])
    page.session.look_at = lambda _entry: None
    page.session.queue_changed.emit()
    page.queue.list.choose(entries[2500:])
    begun = time.perf_counter()
    page.session.move(entries[2500:], 0)
    assert time.perf_counter() - begun < 3                  # it was 35 s
    assert len(page.queue.list.chosen()) == 2500 and page.queue.list.entries.shown[0] is entries[2500]


def test_own_settings_never_take_the_name_of_a_ready_made_one(page, qtbot):
    panel, said = page.equalizer, []
    page.ctx.bus.message.connect(said.append)
    page.session.set_equalizer(True, [7.0] * 10)
    panel.ask_name()
    panel.name.setText(' flat ')
    panel._keep()
    assert page.session.own == {} and said == [texts.PRESET_TAKEN.format(name='flat')]
    assert not panel.keep.isHidden() and panel.preset.text() == texts.PRESETS['own']        # it waits for another name
    panel.name.setText('Flatter')
    panel._keep()
    assert list(page.session.own) == ['Flatter'] and panel.keep.isHidden() and panel.preset.text() == 'Flatter'
