"""Music under the video's own sound: how loud each of the two is, repeating, the end, and nothing over the top."""
from __future__ import annotations

import pytest

from conftest import ffmpeg
from core import media
from tools.adjust import logic, save

from . import helpers
from .helpers import loudness, samples, streams, tone, tone_level

OWN, SONG = 440, 1000           # Hz: far enough apart to be told from each other


def under(own: float, song: float) -> float:
    """dB the song is under the own sound."""
    import math
    return 20 * math.log10(song / own)


@pytest.fixture
def clip(tmp_path):
    return helpers.numbered(tmp_path / 'clip.mp4', seconds=8, sound=tone(8, pitch=OWN, level=0.2))


def song(path, seconds=3.0, level=0.8, pitch=SONG):
    ffmpeg('-f', 'lavfi', '-i', tone(seconds, pitch=pitch, level=level), path)
    return path


def with_music(clip, path, guard, name='result', **more):
    return save.save(clip, logic.Choices(sound='music', new_sound=path, **more), guard, name)


@pytest.mark.parametrize('level', [0.05, 0.8])
def test_a_song_starts_well_under_the_own_sound_however_loud_it_was_made(tmp_path, clip, guard, level):
    result = with_music(clip, song(tmp_path / 'song.wav', level=level), guard)
    own, music = (tone_level(result.path, pitch, 0.5, 4.5) for pitch in (OWN, SONG))
    assert own == pytest.approx(0.2, rel=0.05)                      # the own sound is as loud as before
    assert under(own, music) == pytest.approx(-12, abs=1.5)
    assert media.stream_hashes(result.path)[0] == media.stream_hashes(clip.path)[0]     # the picture is copied
    assert result.seconds == pytest.approx(8, abs=0.1) and len(streams(result.path, 'audio')) == 1


def test_the_slider_goes_from_hardly_heard_to_louder_than_the_own_sound(tmp_path, clip, guard):
    path = song(tmp_path / 'song.wav')
    found = []
    for place in (0, 25, 100):
        result = with_music(clip, path, guard, f'at{place}', music=place)
        found.append(under(tone_level(result.path, OWN, 0.5, 4.5), tone_level(result.path, SONG, 0.5, 4.5)))
    assert found == pytest.approx([-30, -21, 6], abs=1.5)


def test_the_song_repeats_and_fades_out_with_the_video(tmp_path, clip, guard):
    result = with_music(clip, song(tmp_path / 'song.wav', seconds=1.5), guard)
    steps = [tone_level(result.path, SONG, at, at + 0.4) for at in (0.2, 1.8, 3.4, 5.2, 7.5)]
    assert steps[0] > 0.02 and steps[1:3] == pytest.approx([steps[0]] * 2, rel=0.15)        # the second and third time as well
    assert steps[4] < steps[3] * 0.4                                # fading at the end
    assert tone_level(result.path, OWN, 7.5, 7.9) == pytest.approx(0.2, rel=0.08)           # but not the own sound


def test_two_loud_sounds_together_stay_below_the_top(tmp_path, guard):
    loud = helpers.numbered(tmp_path / 'loud.mp4', seconds=6, sound=tone(6, pitch=OWN, level=0.85))
    result = with_music(loud, song(tmp_path / 'song.wav', level=0.9), guard, music=100)
    sound = samples(result.path)
    assert max(abs(value) for value in sound[800:]) < 32000 and loudness(sound) > 0.3


@pytest.mark.parametrize('own', [None, 'anullsrc=r=48000:d=6'])
def test_a_video_with_nothing_to_hear_gets_the_song_at_the_usual_loudness(tmp_path, guard, own):
    silent = helpers.numbered(tmp_path / 'silent.mp4', seconds=6, sound=own)
    path = song(tmp_path / 'song.wav', level=0.1)
    result = with_music(silent, path, guard)
    heard = save.listen(result_clip := media.read(result.path), result_clip).own
    assert heard == pytest.approx(logic.LOUDNESS, abs=2.5)          # its end fades, so a little less
    top = with_music(silent, path, guard, 'top', music=100)
    assert max(abs(value) for value in samples(top.path)[800:]) < 32000


def test_both_sound_tracks_get_it_and_keep_their_language(tmp_path, guard):
    helpers.numbered(tmp_path / 'plain.mp4', seconds=4)
    ffmpeg('-i', tmp_path / 'plain.mp4', '-f', 'lavfi', '-i', tone(4, pitch=OWN, level=0.2), '-f', 'lavfi', '-i', tone(4, pitch=700, level=0.2),
           '-map', '0', '-map', '1', '-map', '2', '-c:v', 'copy', '-c:a', 'aac', '-metadata:s:a:0', 'language=eng', '-metadata:s:a:1',
           'language=spa', '-disposition:a:0', '0', '-disposition:a:1', 'default', tmp_path / 'two.mp4')
    result = with_music(media.read(tmp_path / 'two.mp4'), song(tmp_path / 'song.wav'), guard)
    tracks = streams(result.path, 'audio')
    assert [(one['tags']['language'], one['disposition']['default']) for one in tracks] == [('eng', 0), ('spa', 1)]
    for track, pitch in enumerate((OWN, 700)):
        assert tone_level(result.path, pitch, 0.5, 2.5, track) == pytest.approx(0.2, rel=0.1)
        assert tone_level(result.path, SONG, 0.5, 2.5, track) > 0.02


def test_surround_sound_stays_surround(tmp_path, guard):
    helpers.numbered(tmp_path / 'plain.mkv', seconds=4)
    ffmpeg('-i', tmp_path / 'plain.mkv', '-f', 'lavfi', '-i', 'sine=440:d=4,aformat=channel_layouts=5.1', '-c:v', 'copy', '-c:a', 'ac3',
           tmp_path / 'film.mkv')
    result = with_music(media.read(tmp_path / 'film.mkv'), song(tmp_path / 'song.wav'), guard)
    assert streams(result.path, 'audio')[0]['channels'] == 6


def test_a_faster_video_with_a_song_at_its_own_speed(tmp_path, clip, guard):
    path = tmp_path / 'with a cover.mp3'
    ffmpeg('-f', 'lavfi', '-i', tone(3, pitch=SONG), '-f', 'lavfi', '-i', 'color=red:s=100x100:d=0.04', '-map', '0', '-map', '1', '-c:v', 'mjpeg',
           '-disposition:v', 'attached_pic', path)
    result = with_music(clip, path, guard, speed=2.0)
    assert result.seconds == pytest.approx(4, abs=0.1)
    assert tone_level(result.path, SONG, 0.5, 2.5) > 0.02 and tone_level(result.path, OWN, 0.5, 2.5) > 0.12


def test_webm_with_music(sources, tmp_path, guard):
    result = with_music(media.read(sources / 'clip.webm'), song(tmp_path / 'song.wav'), guard)
    assert streams(result.path, 'audio')[0]['codec_name'] == 'opus'


def test_the_fade_that_is_heard_is_the_one_that_is_saved():
    assert [logic.faded(at, 20) for at in (0, 17, 18.5, 20, 25)] == [1, 1, 0.5, 0, 0]
    assert logic.fade_seconds(4) == 1 and logic.faded(0, 0) == 0
