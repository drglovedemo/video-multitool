"""The choices, the part and the numbers, without any program."""
from fractions import Fraction
from types import SimpleNamespace

import pytest

from tools.gifs import logic


def clip(seconds=60.0, fps=30, width=1920, height=1080, picture_seconds=None):
    video = SimpleNamespace(width=width, height=height, fps=Fraction(fps), seconds=picture_seconds, start=0.0, variable=False)
    return SimpleNamespace(video=video, seconds=seconds, path='Holiday.mp4')


def test_what_is_remembered_is_checked():
    choice = logic.usable({'mode': 'nonsense', 'format': 'webp', 'size': 123, 'rate': 'fast', 'every': 0, 'across': 99,
                           'limit': 'as small as you can', 'picture': 'jpg', 'extra': 1})
    assert choice == {**logic.DEFAULTS, 'format': 'webp', 'every': 1, 'across': 8, 'picture': 'jpg'}
    assert logic.usable({}) == logic.DEFAULTS and logic.usable(None) == logic.DEFAULTS


@pytest.mark.parametrize('typed, size', [('', None), ('  ', None), ('8', 8_000_000), ('2,5 MB', 2_500_000), ('500 kb', 500_000),
                                         ('1 GB', 1_000_000_000), ('0', False), ('-3', False), ('5 KB', False),
                                         ('3 TB', False), ('small', False), ('nan', False), ('inf', False)])
def test_the_limit_as_typed(typed, size):
    assert logic.read_limit(typed) == size and type(logic.read_limit(typed)) is type(size)


def test_the_part_before_and_after_marking():
    long = clip(60)
    assert logic.part_for(long, logic.ANIMATION, None) == logic.Part(0, 5)
    assert logic.part_for(long, logic.STILLS, None) == logic.Part(0, 60)
    part = logic.mark_start(long, logic.ANIMATION, None, 20)
    assert part == logic.Part(20, 25)
    part = logic.mark_end(long, logic.ANIMATION, part, 32)
    assert part == logic.Part(20, 32)
    assert logic.mark_start(long, logic.ANIMATION, part, 40) == logic.Part(40, 45)
    assert logic.mark_end(long, logic.ANIMATION, part, 8) == logic.Part(3, 8)
    assert logic.mark_start(long, logic.SHEET, None, 59.999) is None
    assert logic.moved(long, part, 'start', 50) == logic.Part(32 - logic.SHORTEST_PART, 32)
    assert logic.moved(long, part, 'end', 99) == logic.Part(20, 60)


def test_the_sound_may_go_on_after_the_picture():
    assert logic.length(clip(60, picture_seconds=42.0)) == 42.0


def test_only_rates_that_play_as_made():
    """A GIF counts in hundredths of a second: every rate offered for it is a whole number of them."""
    for rate in logic.RATES[logic.GIF]:
        assert 100 / rate == int(100 / rate), rate
    assert logic.offered_rates(logic.GIF, clip(fps=15)) == (5.0, 10.0, 12.5)
    assert logic.rate_for(logic.GIF, 50, clip(fps=30)) == 25.0
    assert logic.rate_for(logic.GIF, 15, clip(fps=30)) == 12.5
    assert logic.offered_rates(logic.GIF, clip(fps=2)) == (5.0,)


def test_the_size_never_grows_and_is_even():
    assert logic.size_for(clip(), 480) == (480, 270)
    assert logic.size_for(clip(width=1080, height=1920), 480) == (270, 480)
    assert logic.size_for(clip(width=160, height=90), 480) == (160, 90)
    assert logic.size_for(clip(width=161, height=91), 0) == (160, 90)


def test_still_and_sheet_times():
    assert logic.still_times(logic.Part(10, 20), 5) == [10, 15]
    assert logic.still_times(logic.Part(10, 20.5), 5) == [10, 15, 20]
    assert logic.still_times(logic.Part(1, 1.2), 3600) == [1]
    times = logic.sheet_times(clip(), logic.Part(10, 22), 3, 2)
    assert times == [11, 13, 15, 17, 19, 21]
    assert len(logic.sheet_times(clip(fps=10), logic.Part(0, 0.5), 4, 5)) == 5        # no more than there are frames


def test_the_sheet_fits_its_frames():
    layout = logic.sheet_layout(clip(), 20, 4)
    assert (layout.across, layout.down, layout.cell) == (4, 5, (400, 225))
    assert layout.width == 2 * layout.margin + 4 * 400 + 3 * layout.gap
    narrow = logic.sheet_layout(clip(width=90, height=160), 2, 4)
    assert (narrow.across, narrow.down, narrow.cell, narrow.width) == (2, 1, (90, 160), 720)


def test_names_of_times():
    assert logic.time_name(0) == '0m00.00s'
    assert logic.time_name(64.496) == '1m04.50s'
    assert logic.time_name(3723) == '1h02m03.00s'
    assert logic.still_name(clip(), 4.5, 'png') == 'Holiday, 0m04.50s.png'
