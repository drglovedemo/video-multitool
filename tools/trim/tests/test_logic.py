from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import make_clip
from core import encode, media
from core.errors import Cancelled, ConversionError
from tools.trim import logic


def parts(*places, length=100.0):
    made = logic.Parts(length)
    made.all = [logic.Part(*place) for place in places]
    return made


def places(marked):
    return [(part.start, part.end) for part in marked]


def test_a_part_goes_from_the_mark_to_the_end_until_its_end_is_marked():
    marked = parts()
    assert marked.start_here(20) == 0 and places(marked) == [(20, 100)]
    assert marked.end_here(30) == 0 and places(marked) == [(20, 30)]


def test_end_first_starts_at_the_beginning():
    marked = parts()
    marked.end_here(12)
    assert places(marked) == [(0, 12)]


def test_a_second_part_stops_at_the_next_one():
    marked = parts((50, 60))
    marked.start_here(20)
    assert places(marked) == [(20, 50), (50, 60)]


def test_start_inside_a_part_moves_its_start_and_end_after_one_makes_it_longer():
    marked = parts((10, 30), (50, 60))
    marked.start_here(20)
    marked.end_here(40)
    assert places(marked) == [(20, 40), (50, 60)]


def test_parts_never_overlap_and_never_vanish():
    marked = parts((10, 30), (50, 60))
    assert marked.move(0, end=55) and places(marked)[0] == (10, 50)
    assert not marked.move(1, start=59.95)
    assert places(marked) == [(10, 50), (50, 60)]
    assert marked.start_here(100) is None and len(marked) == 2
    assert marked.move(1, end=900) and places(marked)[1] == (50, 100)


def test_the_marks_before_and_after():
    marked = parts((10, 30), (50, 60))
    assert (marked.mark_before(30), marked.mark_after(30)) == (10, 50)
    assert (marked.mark_before(5), marked.mark_after(70)) == (0, 100)


@pytest.mark.parametrize('length, width, step', [(130, 1240, 10), (4, 1240, 1), (7200, 1240, 600), (90000, 900, 7200)])
def test_the_ruler_has_round_steps_with_room_for_their_words(length, width, step):
    found = logic.ticks(length, width)
    assert found[1] - found[0] == step and found[-1] <= length
    assert step == logic.STEPS[-1] or step / length * width >= 72


def clip(name='a.mov', codec='h264', fps=25, variable=False, start=0.0):
    track = SimpleNamespace(index=0, codec=codec, fps=fps, variable=variable, start=start)
    rates = dict(avg_frame_rate=f'{fps}/1', r_frame_rate=f'{fps}/1')
    return SimpleNamespace(path=Path(name), seconds=100.0, video=track, info=dict(streams=[dict(index=0, **rates)]))


def test_a_lossless_cut_starts_at_the_point_before_the_mark():
    part = logic.Part(7.0, 20.0)
    assert logic.real_start(clip(), part, [0.0, 4.0, 8.0]) == 4.0
    assert logic.real_start(clip(), part, []) is None and logic.real_start(clip(), part, None) is None
    assert logic.real_start(clip(), logic.Part(1.0, 2.0), [5.0]) is None


def test_marks_are_whole_frames():
    assert logic.nearest_frame(clip(fps=25), 1.05) == pytest.approx(1.04)
    assert logic.nearest_frame(clip(fps=25), 1.04) == pytest.approx(1.04)
    assert logic.nearest_frame(clip(variable=True), 1.05) == 1.05
    assert logic.nearest_frame(clip(start=0.03), 1.05) == pytest.approx(1.03)            # counted from the first picture
    assert logic.nearest_frame(clip(start=0.03), 0.0) == pytest.approx(0.03)


def test_exact_cuts_keep_the_kind_of_file():
    assert logic.exact_settings(clip('a.mov')).format == 'mov'
    assert logic.exact_settings(clip('a.mkv', 'hevc')).codec == 'hevc'
    assert (logic.exact_settings(clip('a.webm', 'vp9')).format, logic.exact_settings(clip('a.webm', 'vp9')).codec) == ('mp4', 'h264')


def test_names():
    assert logic.names(clip('Beach day.mov'), 1) == ['Beach day, part']
    assert logic.names(clip('Beach day.mov'), 2) == ['Beach day, part 1', 'Beach day, part 2']


class Job:
    def __init__(self):
        self.token = SimpleNamespace(check=lambda: None)
        self.log = print
        self.said = []

    def report(self, percent=None, message=None):
        self.said.append((percent, message))


def test_one_part_that_fails_does_not_stop_the_others(monkeypatch):
    def make(_clip, settings, _guard, folder, name, *, progress, **_):
        if settings.start == 10:
            raise ConversionError('broken')
        progress(50)
        assert folder == 'Trimmed'
        return encode.Made(Path(name + '.mov'), 1, 1.0, ())
    monkeypatch.setattr(encode, 'make', make)
    job, moved = Job(), []
    outcome = logic.save(job, clip(), [logic.Part(0, 5), logic.Part(10, 20), logic.Part(30, 40)], logic.EXACT, None, None, 'Trimmed',
                         lambda *news: moved.append(news))
    assert [one.path.name for one in outcome.saved] == ['a, part 1.mov', 'a, part 3.mov']
    assert [(number, str(error)) for number, error in outcome.problems] == [(2, 'broken')]
    assert job.said[-1][1] == '2 saved, 1 failed.'
    assert [number for number, *_ in moved] == [0, 0, 1, 2, 2]


def test_stop_ends_all_of_it(monkeypatch):
    def cut(*_, **__):
        raise Cancelled()
    monkeypatch.setattr(logic.cut, 'cut_lossless', cut)
    with pytest.raises(Cancelled):
        logic.save(Job(), clip(), [logic.Part(0, 5)], logic.LOSSLESS, [0.0], None, 'Trimmed', lambda *_: None)


# ----- typed times, one video, pieces, a size -----

def marks(*places, length=100.0):
    parts = logic.Parts(length)
    parts.all = [logic.Part(*place) for place in places]
    return parts


def places(parts):
    return [(part.start, part.end) for part in parts]


@pytest.mark.parametrize(('number', 'side', 'seconds', 'wanted', 'now'), [
    (0, 'start', 5, [(5, 20), (50, 60)], 0),
    (0, 'end', 49, [(10, 49), (50, 60)], 0),
    (0, 'start', 25, [(25, 35), (50, 60)], 0),          # after its own end: it goes there with its length
    (0, 'start', 45, [(45, 50), (50, 60)], 0),          # as long as there is room
    (0, 'start', 70, [(50, 60), (70, 80)], 1),          # over another part: it is the second one now
    (1, 'end', 9, [(0, 9), (10, 20)], 0),
    (0, 'end', 5, [(0, 5), (50, 60)], 0),
])
def test_a_typed_time_moves_the_part(number, side, seconds, wanted, now):
    parts = marks((10, 20), (50, 60))
    assert parts.put(number, side, seconds) == now
    assert places(parts) == wanted


@pytest.mark.parametrize(('number', 'side', 'seconds'), [(0, 'start', 55), (0, 'end', 55), (1, 'start', 15), (0, 'start', 100), (0, 'end', 0)])
def test_a_typed_time_inside_another_part_changes_nothing(number, side, seconds):
    parts = marks((10, 20), (50, 60))
    assert parts.put(number, side, seconds) is None
    assert places(parts) == [(10, 20), (50, 60)]


def test_what_is_kept_when_the_marks_are_cut_out():
    parts = marks((0, 10), (20, 30), (30, 40), (99.95, 100))
    assert places(logic.wanted(parts, logic.CUT_OUT, 100.0)) == [(10, 20), (40, 99.95)]
    assert logic.wanted(marks((0, 100)), logic.CUT_OUT, 100.0) == []
    assert logic.wanted(parts, logic.TOGETHER, 100.0) == parts.all


def test_pieces_cover_the_whole_video(tmp_path):
    clip = media.read(make_clip(tmp_path / 'a.mp4', seconds=4))
    for ways, count in (({'every': 1.5}, 3), ({'into': 3}, 3), ({'every': 4}, 1), ({'every': 1.99}, 2)):
        found = logic.pieces(clip, 4.0, **ways)
        assert len(found) == count and found[0].start == 0 and found[-1].end == 4.0
        assert all(a.end == b.start for a, b in zip(found, found[1:])), ways


@pytest.mark.parametrize(('typed', 'size'), [('', None), ('  ', None), ('20', 20_000_000), ('1,5 GB', 1_500_000_000), ('500 kb', 500_000),
                                             ('14MB', 14_000_000), ('abc', False), ('0', False), ('-5', False), ('nan', False), ('1 KB', False)])
def test_a_size_somebody_types(typed, size):
    assert logic.read_limit(typed) is size or logic.read_limit(typed) == size
