"""Every video file type the app takes opens and shows the right picture, and the awkward ones can be moved around in.

The clips and the checks are in ``video_types.py``, which also makes the whole table of types and actions."""
from __future__ import annotations

import re
import shutil
from fractions import Fraction

import pytest

from core import frames, media
from core.encode import damage
from core.safety import current_guard
from tests import video_types as types
from tests.pages import need

# One clip of each file type, the kind of content that type usually has.
ONE_OF_EACH = ('mp4', 'm4v', 'mov', 'mkv', 'webm vp9', 'avi', 'divx', 'wmv', 'asf', 'flv', 'f4v', '3gp', '3g2', 'ts', 'm2ts',
               'mts', 'mpg', 'mpeg', 'm2v', 'vob', 'ogv', 'mxf')


def test_there_is_a_clip_for_every_type_the_app_takes():
    assert {types.case(name).suffix for name in ONE_OF_EACH} == set(media.VIDEO)
    assert {one.suffix for one in types.CASES} == set(media.VIDEO)


@pytest.mark.parametrize('name', ONE_OF_EACH)
def test_the_type_opens_and_shows_the_picture_asked_for(tmp_path, name):
    one = types.case(name)
    path = types.make(one, tmp_path)
    truth, clip = types.Truth(path, one.rate), media.read(path)
    assert clip.video and bool(clip.audio) == bool(one.sound)
    assert Fraction(clip.video.width, clip.video.height) == pytest.approx(types._shape(one), abs=0.02)
    assert clip.seconds == pytest.approx(types.SECONDS, abs=0.25)
    for index in (7, 63, truth.last):
        drawn = frames.still(clip, truth.middle(index), max_width=320, max_height=320)
        assert types.number_of(drawn.rgb[1::3], drawn.width, drawn.height) == truth.numbers[index]


def test_a_bare_stream_is_read_from_its_start(qapp, tmp_path, isolated_settings):
    """A bare MPEG-2 stream (.m2v) keeps no times: a jump into it lands far from the wanted place."""
    trial = types.Trial(types.case('m2v'), tmp_path, current_guard())
    assert trial.run('open', trial.open) and not trial.clip.jumps, trial.results
    assert trial.clip.seconds == pytest.approx(types.SECONDS, abs=0.001)     # as many pictures as it holds
    for name, action in (('pictures', trial.pictures), ('exact', lambda: trial.trim('exact')),
                         ('lossless', lambda: trial.trim('lossless')), ('gif', trial.gif)):
        trial.run(name, action)
    trial.preview()
    assert all(result == types.OK for result in trial.results.values()), trial.results
    # Adjust draws its own picture of a moment.
    index = 63
    drawn = need('adjust.preview').frame(trial.clip, need('adjust.logic').Choices(), trial.truth.middle(index), max_width=320, max_height=320)
    assert types.number_of(drawn.rgb[1::3], drawn.width, drawn.height) == trial.truth.numbers[index]


def test_damage_late_in_a_bare_stream_is_placed(tmp_path):
    """A jump into a bare stream lands beside the place, so it is read from its start, and far enough to get there."""
    whole, broken = tmp_path / 'whole.m2v', tmp_path / 'broken.m2v'
    types._ffmpeg(['-f', 'lavfi', '-i', 'testsrc2=s=64x48:r=30:d=140', '-c:v', 'mpeg2video', '-q:v', '4', '-g', '15', whole])
    data = whole.read_bytes()
    spot = [found.start() for found in re.finditer(rb'\x00\x00\x01\x00', data)][130 * 30]     # where each picture begins
    broken.write_bytes(data[:spot + 20] + bytes(60) + data[spot + 80:])
    assert 128.5 < damage.first_damage(media.read(broken), 60.0) < 130.1


def test_a_lossless_cut_of_old_phones_h263(tmp_path, isolated_settings):
    """MP4 cannot hold H.263, so the cut of such a .3g2 goes into a MOV file."""
    trial = types.Trial(types.case('3g2'), tmp_path, current_guard())
    assert trial.run('open', trial.open) and trial.run('lossless', lambda: trial.trim('lossless')), trial.results


def test_joined_mpeg_clips_hold_no_still_picture_between_them(tmp_path, isolated_settings):
    """An MPEG stream's stated picture length is a guess that can be some pictures short."""
    trial = types.Trial(types.case('mpg'), tmp_path, current_guard())
    again = tmp_path / f'{trial.path.stem}_again.mpg'
    shutil.copyfile(trial.path, again)
    assert trial.run('open', trial.open) and trial.run('join', lambda: trial.join(again)), trial.results


def test_jumps_and_steps_in_a_browser_recording(qapp, tmp_path):
    """No length stated and an uneven rate: only the stored times say when a picture comes."""
    one = types.case('webm recording')
    path = types.make(one, tmp_path)
    result = types.preview(media.read(path), types.Truth(path, one.rate))
    assert result == {'jump': types.OK, 'step': types.OK, 'play': types.OK}
