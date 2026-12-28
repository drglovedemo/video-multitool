"""What the joined video says about itself: the date of the first clip, a title, and a chapter for each clip."""
from __future__ import annotations

import pytest

from core import media
from tools.join import about, plan

from .helpers import flashing, joined

HEVC = ('-c:v', 'libx265', '-preset', 'ultrafast', '-x265-params', 'log-level=error', '-tag:v', 'hvc1')


def told(day, title=''):
    return ('-metadata', f'creation_time={day}T10:20:30Z', *(('-metadata', f'title={title}') if title else ()))


def chapters(path):
    found = media.probe(path, chapters=True)['chapters']
    return [(one['tags']['title'], round(float(one['start_time']), 1), round(float(one['end_time']), 1)) for one in found]


def tags(path):
    return {key.lower(): value for key, value in media.read(path).tags.items()}


@pytest.mark.parametrize('kind', ('mp4', 'mkv', 'mov'))
@pytest.mark.parametrize('how', (plan.COPY, plan.CONVERT))
def test_date_title_and_a_chapter_for_each_clip(kind, how, tmp_path, guard):
    first = flashing(tmp_path / f'Día 1 = #1; the beach.{kind}', 1.5, extra=told('2021-06-01', 'By the sea'))
    second = flashing(tmp_path / f'two.{kind}', 2.4, extra=told('2022-07-02'), **({'size': '640x360'} if how == plan.CONVERT else {}))
    _, made = joined([first, second, first], guard, how=how)
    assert chapters(made.path) == [('Día 1 = #1; the beach', 0.0, 1.5), ('two', 1.5, 3.9), ('Día 1 = #1; the beach', 3.9, 5.4)]
    said = tags(made.path)
    assert said['creation_time'].startswith('2021-06-01T10:20:30') and said['title'] == 'By the sea, joined'
    assert media.read(made.path).chapters == 3


def test_one_title_for_all_stays_as_it_is(tmp_path, guard):
    clips = [flashing(tmp_path / f'{name}.mp4', 1.2, extra=told('2021-06-01', 'The wedding')) for name in 'ab']
    _, made = joined(clips, guard)
    assert tags(made.path)['title'] == 'The wedding'


def test_the_place_and_the_names_stay_out_and_a_clip_that_says_nothing_adds_nothing(tmp_path, guard):
    first = flashing(tmp_path / 'a.mp4', 1.2, extra=('-metadata', 'location=+12.3456-045.6789/', '-metadata', 'artist=Persona Inventada'))
    _, made = joined([first, flashing(tmp_path / 'b.mp4', 1.2)], guard)
    data = made.path.read_bytes()
    assert b'12.3456' not in data and b'Persona' not in data
    assert not {'creation_time', 'title', 'artist', 'location'} & set(tags(made.path))


def test_a_camera_without_a_clock_gives_no_date(tmp_path):
    clip = media.read(flashing(tmp_path / 'a.mkv', 1.2, extra=told('1970-01-01')))
    assert about.date([clip]) == ''
