"""What is decided for which clips, without a program."""
from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import pytest

from core.media import AudioTrack, Clip, SubtitleTrack, VideoTrack
from tools.join import plan, texts


def look(width=1920, height=1080, fps=30, seconds=10.0, sound=True, pictures=('same',), clean=True, subtitles=(), **video):
    track = VideoTrack(0, 'h264', width, height, width, height, fps=Fraction(fps), seconds=seconds, pixels='yuv420p', **video)
    audio = (AudioTrack(1, 'aac', 2, 48000, seconds=seconds),) if sound else ()
    clip = Clip(Path('a.mp4'), 1000, seconds, 'mov,mp4', track, audio, subtitles, info={'streams': [{'index': 0}]})
    return plan.Look(clip, pictures, tuple((one.codec, one.rate) for one in audio), clean)


@pytest.mark.parametrize('size, shape, wanted', (
    ((1280, 720), (1920, 1080), (1920, 1080)), ((720, 1280), (1920, 1080), (608, 1080)), ((640, 480), (1920, 1080), (1440, 1080)),
    ((3840, 2160), (1080, 1920), (1080, 608)), ((1920, 1088), (1920, 1080), (1920, 1080)), ((853, 480), (1280, 720), (1280, 720))))
def test_a_picture_fits_the_shape_and_keeps_its_own(size, shape, wanted):
    assert plan.fit(size, shape) == wanted


def test_the_size_is_the_biggest_of_the_way_most_of_the_time_is_turned():
    wide, wider, tall = look(1280, 720).clip, look(1920, 1080).clip, look(2160, 3840, seconds=15.0).clip
    assert plan.usual_size([wide, wider, tall]) == (1920, 1080)
    assert plan.usual_size([wide, tall]) == (2160, 3840)
    assert plan.sizes([wide, tall, wider, wide]) == [(2160, 3840), (1920, 1080), (1280, 720)]


@pytest.mark.parametrize('rates, wanted', (((24, 30), 30), ((25, 120), 60), ((30, 59), 60), ((Fraction(30000, 1001),) * 2, Fraction(30000, 1001)),
                                           ((15, 10), 15)))
def test_the_frame_rate_is_the_highest_up_to_60(rates, wanted):
    assert plan.decide([look(fps=rate, pictures=(number,)) for number, rate in enumerate(rates)]).shape.fps == wanted


def test_matching_clips_are_copied():
    decision = plan.decide([look(), look(seconds=3.0)])
    assert (decision.how, decision.why, decision.changes) == (plan.COPY, texts.COPIED, ('', ''))


def test_only_the_sound_is_made_anew_when_only_it_differs():
    decision = plan.decide([look(), look(sound=False)])
    assert decision.how == plan.SOUND and decision.changes == ('', texts.SILENT)


@pytest.mark.parametrize('other, why', (
    (look(1280, 720, pictures=('b',)), texts.WHY_SIZE), (look(hdr='pq', pictures=('b',)), texts.WHY_COLOURS),
    (look(fps=25), texts.WHY_RATE), (look(rotation=180, pictures=('b',)), texts.WHY_TURNED), (look(pictures=('b',)), texts.WHY_STORED),
    (look(clean=False), texts.WHY_STORED)))
def test_what_does_not_match_is_converted_and_says_why(other, why):
    decision = plan.decide([look(), other])
    assert decision.how == plan.CONVERT and decision.why == texts.CONVERTED.format(why=why)


def test_a_chosen_size_and_a_failed_copy_convert():
    looks = [look(), look()]
    assert plan.decide(looks, (1280, 720)).why == texts.CONVERTED.format(why=texts.WHY_CHOSEN)
    assert plan.decide(looks, may_copy=False).why == texts.CONVERTED.format(why=texts.WHY_NOT_COPIED)


def test_every_change_to_a_clip_is_said():
    decision = plan.decide([look(), look(720, 1280, fps=25, hdr='hlg', sound=False, pictures=('b',))])
    assert decision.changes == ('', ', '.join((texts.REDUCED, texts.BLACK_SIDES, texts.NEW_RATE.format(before='25', after='30'),
                                               texts.NORMAL_COLOURS, texts.SILENT)))


@pytest.mark.parametrize('pictures', ['same', 'other'])
def test_the_place_is_left_out_and_it_says_so(pictures):
    there = look(pictures=(pictures,))
    there = replace(there, clip=replace(there.clip, tags={'location': '+19.4326-099.1332/'}))
    assert plan.decide([look(), there]).notes == (texts.PLACE_LEFT,) and plan.decide([look(), look()]).notes == ()


def test_subtitles_are_left_out_and_it_says_so():
    assert plan.decide([look(), look(subtitles=(SubtitleTrack(2, 'subrip', True),))]).notes == (texts.SUBTITLES_LEFT,)


def test_a_sound_that_goes_on_makes_the_clip_longer_and_one_that_is_only_stored_longer_does_not():
    one = look(seconds=10.0)

    def heard(seconds):
        return replace(one, clip=replace(one.clip, audio=(replace(one.clip.audio[0], seconds=seconds),))).seconds
    assert (heard(9.0), heard(10.03), heard(11.0)) == (10.0, 10.0, 11.0)


PIECE = 1024 / 48000


def stored(one, heard: float, piece: float = PIECE):
    """The look with sound stored in pieces from one piece before the start until about ``heard``."""
    count = round(heard / piece) + 1
    return replace(one, leads=(piece,), tails=(tuple(((n - 1) * piece, n * piece) for n in range(max(0, count - 47), count)),))


def played(clips) -> list[float]:
    """How far the sound of each clip begins from its time when only piece after piece is played."""
    found, at, begin = [], 0.0, 0.0
    ends, _ = plan.sound_ends(clips)
    for one, step, end in zip(clips, plan.steps(clips), ends):
        found.append(at - begin)
        at += max(stop for start, stop in one.tails[0] if end is None or start < end) + one.leads[0]
        begin += step
    return found


def test_copied_sound_stays_with_the_time_of_many_clips():
    """AAC comes in pieces of 21.3 ms: what each clip has too much or too little never adds up."""
    clips = [stored(look(seconds=2.51), 2.53)] * 300
    assert max(map(abs, played(clips))) < 0.012 and plan.sound_ends(clips)[1] < 0.012
    assert plan.decide(clips).how == plan.COPY


def test_sound_that_ends_too_early_is_not_copied():
    assert plan.decide([stored(look(seconds=2.0), 1.98)] * 50).how == plan.COPY       # what the next clip stores before its start fills it
    short = stored(look(seconds=2.0), 1.96)
    assert plan.decide([short] * 2).how == plan.COPY                    # 0.02 s: nobody hears that
    many = plan.decide([short] * 6)
    assert many.how == plan.SOUND and many.why == texts.SOUND_ANEW.format(why=texts.WHY_SHORT)
    assert plan.decide([stored(look(seconds=2.0), 2.02)] * 5 + [stored(look(seconds=2.0), 1.5)]).how == plan.COPY     # the last one may


def test_a_first_clip_whose_sound_starts_late_is_not_copied():
    one = stored(look(seconds=2.0), 2.02)
    late = replace(one, leads=(-0.475,))
    assert plan.sound_ends([late, one])[1] >= 0.475 and plan.decide([late, one, one]).how == plan.SOUND
    assert plan.decide([replace(one, leads=(-0.02,)), one, one]).how == plan.COPY        # nobody hears that


def test_a_second_sound_track_that_ends_early_counts_too():
    one = stored(look(seconds=2.0), 2.02)
    two = replace(one, leads=one.leads * 2, tails=(one.tails[0], stored(one, 1.7).tails[0]))
    assert plan.sound_ends([two] * 3)[1] > 0.5


def test_what_is_stored_counts_and_not_the_length_a_file_states():
    one = look(seconds=10.0)
    states_less = replace(one, clip=replace(one.clip, audio=(replace(one.clip.audio[0], seconds=9.8),)))
    assert stored(states_less, 11.0).seconds == pytest.approx(11.0, abs=0.02) and stored(states_less, 10.04).seconds == 10.0
