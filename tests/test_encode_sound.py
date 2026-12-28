"""Only the sound of a video, as MP3 or M4A."""
import json
from dataclasses import replace

import pytest

from conftest import ffmpeg, make_clip
from core import media
from core.encode import Damaged, SoundOnly, make_sound, sound_only, texts
from core.errors import ConversionError
from tests.encode_help import first_loud, spoil
from tests.test_encode_make import left_behind, noisy


def save(path, kind, guard, **more):
    return make_sound(media.read(path), SoundOnly(kind, **more), guard, 'Convert', 'made')


@pytest.mark.parametrize('kind, codec', [('mp3', 'mp3'), ('m4a', 'aac')])
def test_the_sound_becomes_a_file_of_its_own(kind, codec, tmp_path, guard):
    source = noisy(tmp_path / 'clip.mp4', extra=('-metadata', 'title=A name', '-metadata', 'location=+10.0000-020.0000/'))
    made = save(source, kind, guard)
    clip = media.read(made.path)
    assert made.path.name == f'made.{kind}' and clip.video is None and [track.codec for track in clip.audio] == [codec]
    assert clip.seconds == pytest.approx(3, abs=0.1) and clip.tags['title'] == 'A name' and '+10.0000' not in json.dumps(clip.info)
    assert texts.PLACE_LEFT in made.notes and (texts.SOUND_COPIED in made.notes) == (kind == 'm4a')
    if kind == 'm4a':               # AAC already: copied, not made anew
        assert media.stream_hashes(made.path)[0] == media.stream_hashes(source)[1]


def test_surround_sound_becomes_stereo_and_other_tracks_are_named(tmp_path, guard):
    source = tmp_path / 'film.mkv'
    ffmpeg('-i', make_clip(tmp_path / 'clip.mp4', seconds=2), '-map', '0:v', '-map', '0:a', '-map', '0:a', '-c:v', 'copy', '-c:a', 'ac3', '-ac', 6, source)
    for kind in ('mp3', 'm4a'):
        made = save(source, kind, guard)
        assert media.read(made.path).audio[0].channels == 2 and texts.SOUND_TRACKS_LEFT.format(count=1) in made.notes


@pytest.mark.parametrize('codec, kind', [('pcm_s16le', 'mp3'), ('pcm_s16le', 'm4a')])
def test_sound_that_begins_late_keeps_its_place(codec, kind, tmp_path, guard):
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=10:d=3', '-itsoffset', 1, '-f', 'lavfi', '-i', 'sine=440:r=44100:d=2', '-map', 0, '-map', 1,
           '-c:v', 'libx264', '-c:a', codec, tmp_path / 'late.mkv')
    made = save(tmp_path / 'late.mkv', kind, guard)
    assert made.seconds == pytest.approx(3, abs=0.1) and first_loud(made.path) == pytest.approx(1, abs=0.06)
    assert media.read(made.path).audio[0].rate == 44100


def test_a_video_without_sound_is_refused_before_the_work(tmp_path, guard):
    silent = media.read(make_clip(tmp_path / 'silent.mp4', sound=False))
    with pytest.raises(ConversionError, match='no sound'):
        sound_only.plan(silent, SoundOnly())
    with pytest.raises(ConversionError, match='no sound'):
        make_sound(silent, SoundOnly(), guard, 'Convert', 'made')
    assert not left_behind(guard)


def test_a_part_and_a_file_that_is_cut_off(tmp_path, guard):
    whole = noisy(tmp_path / 'whole.mp4', seconds=4, extra=['-movflags', '+faststart'])
    assert save(whole, 'mp3', guard, end=2.0).seconds == pytest.approx(2, abs=0.1)
    assert save(whole, 'm4a', guard, end=2.0).seconds == pytest.approx(2, abs=0.1)
    broken = tmp_path / 'broken.mp4'
    broken.write_bytes(whole.read_bytes()[:int(whole.stat().st_size * 0.6)])
    for kind in ('mp3', 'm4a'):
        with pytest.raises(Damaged) as stop:
            save(broken, kind, guard)
        assert stop.value.at == pytest.approx(2.4, abs=0.5)


def test_the_check_finds_what_is_wrong(tmp_path):
    clip = media.read(noisy(tmp_path / 'clip.mp4'))
    settings = SoundOnly('m4a')
    wanted = sound_only.plan(clip, settings)

    def look(path, **changes):
        return sound_only._check(path, clip, settings, replace(wanted, **changes), None, None, None)[0]
    good = tmp_path / 'good.m4a'
    ffmpeg('-i', clip.path, '-map', '0:a', '-c', 'copy', good)
    assert look(good).seconds == pytest.approx(3, abs=0.1)
    with pytest.raises(ConversionError, match='longer'):
        look(good, seconds=2.0)
    with pytest.raises(Damaged):
        look(good, seconds=5.0)
    with pytest.raises(ConversionError, match='sound file'):
        look(clip.path)                     # a picture in it
    junk = tmp_path / 'junk.m4a'
    junk.write_bytes(b'nothing' * 100)
    with pytest.raises(ConversionError, match='sound file'):
        look(junk)


def test_the_expected_size_is_about_right(tmp_path, guard):
    source = noisy(tmp_path / 'clip.mp4', seconds=6, size='160x90')
    for kind in FORMATS:
        clip = media.read(source)
        expected = sound_only.plan(clip, SoundOnly(kind)).bytes
        assert save(source, kind, guard).size == pytest.approx(expected, rel=0.15)


FORMATS = tuple(sound_only.FORMATS)


def test_sound_that_is_over_before_the_picture_is_not_damage(tmp_path, guard):
    """These files do not say how long their sound is, only how long the whole is."""
    source = tmp_path / 'short.flv'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=10:d=6', '-f', 'lavfi', '-i', 'sine=d=3', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', source)
    assert media.read(source).audio[0].seconds is None
    for kind in ('mp3', 'm4a'):
        assert save(source, kind, guard).seconds == pytest.approx(3, abs=0.15)
    cut = tmp_path / 'cut.flv'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=10:d=12', '-f', 'lavfi', '-i', 'sine=d=12', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', cut)
    cut.write_bytes(cut.read_bytes()[:cut.stat().st_size // 2])
    with pytest.raises(Damaged):
        save(cut, 'mp3', guard)


@pytest.mark.parametrize('kind', ['mp3', 'm4a'])
def test_one_bad_piece_of_sound_stops_neither(kind, tmp_path, guard):
    source = spoil(noisy(tmp_path / 'clip.mp4', seconds=8), 'a', 4, 4.03)
    clip = media.read(source)
    made = make_sound(clip, SoundOnly(kind), guard, 'Convert', 'made')
    assert made.seconds == pytest.approx(8, abs=0.1)
    assert made.notes[0] == texts.SMALL_DAMAGE_AT.format(time='0:04')


@pytest.mark.parametrize('kind', ['mp3', 'm4a'])
def test_what_is_before_the_damage_can_be_saved(kind, tmp_path, guard):
    source = spoil(noisy(tmp_path / 'clip.mp4', seconds=8), 'a', 4, 6)
    with pytest.raises(Damaged) as stopped:
        save(source, 'mp3', guard)
    assert 3.5 < stopped.value.at < 4.2
    assert save(source, kind, guard, end=4.0).seconds == pytest.approx(4, abs=0.1)
    with pytest.raises(ConversionError):
        save(source, kind, guard, end=5.0)
