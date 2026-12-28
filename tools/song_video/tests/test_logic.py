"""What a video is made of, without making one."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import media
from tools.song_video import logic, texts
from tools.song_video.logic import Look, Song, Source

A, B, C = (Source(Path(f'{name}.png')) for name in 'abc')


def song(seconds=100.0, **more):
    clip = media.Clip(Path('song.mp3'), 1, seconds, 'mp3', None, (media.AudioTrack(0, 'mp3', 2, 44100),))
    return Song(clip.path, clip, end=seconds, **more)


def test_the_pictures_share_the_part_evenly():
    one = song(pictures=[A, B, C], start=10)
    one.end = 40
    assert [one.picture_at(seconds) for seconds in (0, 10, 19.99, 20, 29.99, 30, 40, 100)] == [0, 0, 0, 1, 1, 2, 2, 2]


def test_own_pictures_come_before_the_cover():
    cover = Source(Path('song.mp3'), 1)
    assert song().used == [] and song(cover=cover).used == [cover] and song(cover=cover, pictures=[A]).used == [A]


def test_marking_a_part():
    one = song()
    assert one.whole
    one.mark(start=30)
    one.mark(end=50)
    assert (one.start, one.end, one.whole) == (30, 50, False)
    one.mark(start=60)                      # behind the end: the end gives way
    assert (one.start, one.end) == (60, 100)
    one.mark(end=20)
    assert (one.start, one.end) == (0, 20)
    one.mark(start=99.9)                    # never shorter than a second
    assert (one.start, one.end) == (99, 100)
    one.mark_whole()
    assert one.whole


def test_a_dragged_edge_stops_before_the_other():
    one = song(start=20)
    one.end = 40
    one.push('start', 70)
    assert (one.start, one.end) == (39, 40)
    one.push('end', 5)
    assert (one.start, one.end) == (39, 40)
    one.push('end', 500)
    assert one.end == 100


def test_a_song_shorter_than_a_second_can_still_be_whole():
    one = song(0.4)
    one.mark(start=0.2)
    assert (one.start, one.end) == (0, 0.4) and one.order(Look()).frames == 12


def test_fades_never_overlap():
    assert logic.fades(30, 2, 5) == (2, 5) and logic.fades(30, 0, 0) == (0, 0)
    begin, end = logic.fades(6, 10, 2)
    assert (begin, end) == (5, 1)


def test_the_loudness_heard_follows_the_fades():
    one = song(start=10, fade_in=2, fade_out=4)
    one.end = 30
    assert [round(one.loudness_at(seconds), 2) for seconds in (10, 11, 12, 20, 28, 30)] == [0, 0.5, 1, 1, 0.5, 0]
    assert one.loudness_at(5) == one.loudness_at(50) == 1          # outside the part it is heard as it is


@pytest.mark.parametrize('seconds, frames', [(1, 30), (3.02, 91), (3.0001, 90), (0.01, 1)])
def test_the_pictures_last_as_long_as_the_sound(seconds, frames):
    one = song(pictures=[A])
    one.end = seconds
    assert one.order(Look()).frames == frames


def test_more_pictures_than_moments():
    one = song(1.0, pictures=[Source(Path(f'{number}.png')) for number in range(40)])
    assert len(one.order(Look()).shown) == 30


def test_remembered_choices_are_checked():
    assert logic.usable({}) == logic.DEFAULTS
    assert logic.usable({'shape': '1:1', 'fit': 'plain', 'colour': '#abcdef', 'fade_in': 2, 'fade_out': 3}) == {
        'shape': '1:1', 'fit': 'plain', 'colour': '#abcdef', 'fade_in': 2, 'fade_out': 3}
    assert logic.usable({'shape': '3:2', 'fit': 7, 'colour': 'red', 'fade_in': 99, 'fade_out': None}) == logic.DEFAULTS
    assert logic.usable({'shape': ['1:1'], 'fit': {}, 'colour': [], 'fade_in': {'a': 1}, 'fade_out': [3]}) == logic.DEFAULTS


def test_the_name_says_the_shape():
    assert song().order(Look('9:16')).name == 'song 9x16'


@pytest.mark.parametrize('seconds, shape, said', [
    (60, '9:16', 'HINT_SHORT'), (61, '1:1', 'HINT_MIDDLE'), (180, '4:5', 'HINT_MIDDLE'), (180.5, '9:16', 'HINT_LONG'),
    (30, '16:9', 'HINT_SHORT_WIDE'), (100, '16:9', 'HINT_MIDDLE_WIDE'), (7200, '16:9', 'HINT_LONG_WIDE')])
def test_hints_by_length_and_shape(seconds, shape, said):
    assert logic.hint(seconds, shape) == getattr(texts, said)


def test_no_text_states_a_longest_reel():
    """Sources contradict each other on it (core/encode/limits.py)."""
    import re
    said = ' '.join(value for key, value in vars(texts).items() if key.startswith('HINT'))
    assert set(re.findall(r'(\d+) (?:minutes?|seconds?)', said)) == {'60', '3', '1'}


def test_ticks_have_room():
    for seconds in (0.5, 7, 95, 260, 3600, 10800):
        found = logic.ticks(seconds, 900)
        assert found[0] == 0 and found[-1] <= seconds and (len(found) == 1 or 900 * found[1] / seconds >= 90)


def test_the_sound_is_encoded_in_one_place():
    args = logic.command(song(pictures=[A]).order(Look()))
    assert args.count('-c:a') == 1 and args[args.index('-c:a') + 1] == 'aac' and args[args.index('-b:a') + 1] == '320k'


def test_rates_every_site_takes():
    assert [logic.sound_rate(rate) for rate in (8000, 44100, 48000, 96000)] == [48000, 44100, 48000, 48000]


def test_the_cover_for_the_front_is_chosen():
    from tools.song_video.sound import front_cover
    streams = [{'index': 1, 'tags': {'comment': 'Cover (back)'}}, {'index': 2, 'tags': {'comment': 'Cover (front)'}}]
    clip = SimpleNamespace(path=Path('song.mp3'), covers=(1, 2), info={'streams': streams})
    assert front_cover(clip).cover == 2
    clip.info = {'streams': [{'index': 1}, {'index': 2, 'tags': {}}]}
    assert front_cover(clip).cover == 1
