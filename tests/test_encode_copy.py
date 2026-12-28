"""When a video stays as it is: the picture is copied, not made anew, and what the user is told about it."""
from dataclasses import replace
from importlib import import_module

import pytest

from conftest import ffmpeg, make_clip
from core import hidden, media, proc, words
from core.encode import Settings, engine, plan, presets, texts
from core.encode.settings import FORMATS
from core.errors import ConversionError
from tests.encode_help import seconds_of
from tests.test_encode_make import FAST, convert, left_behind, noisy
from tests.test_encode_plan import FakeEngine, clip

HEVC = ('-c:v', 'libx265', '-preset', 'ultrafast', '-x265-params', 'log-level=error', '-pix_fmt', 'yuv420p')


def picture_of(path) -> str:
    return media.stream_hashes(path)[0]


def playable(**changes):
    """A clip as phones film it, with what ffprobe says about its picture."""
    return clip(**{'size': 60_000_000, 'colours': dict(level=40, profile='High'), **changes})


# ----- "Smaller" -----

@pytest.mark.parametrize('form', [dict(codec='hevc'), dict(codec='hevc', pixels='yuv420p10le', bits=10, hdr='hlg'),
                                  dict(interlaced=True), dict(pixels='yuvj420p'), dict(width=1079, height=607)])
def test_smaller_leaves_a_video_that_fits_already(form):
    made = plan(clip(size=5_000_000, **form), presets.smaller(100), FakeEngine())
    assert not made.encoder and made.bytes == 5_000_000 and made.notes == (texts.ALREADY_FITS.format(limit='100 MB'),)


@pytest.mark.parametrize('form, asked', [(dict(codec='mpeg2video'), {}), (dict(codec='vp9'), {}), (dict(codec='hevc'), dict(stay='same')),
                                         (dict(codec='hevc'), dict(box=(1280, 720))), (dict(codec='hevc', fps=60), dict(fps=30)),
                                         (dict(codec='hevc', size=200_000_000), {}), (dict(pixels='yuv420p10le', bits=10), {}),
                                         (dict(pixels='yuv444p'), {}), (dict(pixels='yuv422p'), {})])
def test_smaller_makes_a_new_picture_only_where_it_must(form, asked):
    assert plan(clip(**{'size': 5_000_000, **form}), replace(presets.smaller(100), **asked), FakeEngine()).encoder


def test_smaller_makes_a_deep_h264_video_playable(tmp_path, guard):
    source = noisy(tmp_path / 'deep.mp4', codec=(*FAST[:-1], 'yuv420p10le'))
    assert media.read(source).video.bits == 10
    made = convert(source, presets.smaller(100), guard)
    assert media.read(made.path).video.pixels == 'yuv420p' and texts.FITS_ALREADY.format(limit='100 MB') in made.notes


def test_smaller_never_makes_a_h265_video_bigger(tmp_path, guard):
    source = noisy(tmp_path / 'phone.mp4', codec=(*HEVC, '-tag:v', 'hvc1'))
    made = convert(source, presets.smaller(100), guard)
    assert made.size <= source.stat().st_size * 1.02 and media.stream_hashes(made.path) == media.stream_hashes(source)


def test_an_older_codec_never_comes_out_bigger(tmp_path, guard):
    source = noisy(tmp_path / 'old.mkv', codec=('-c:v', 'mpeg2video', '-b:v', '600k'))
    made = convert(source, presets.smaller(100), guard)
    assert made.size <= source.stat().st_size and texts.CAME_OUT_BIGGER not in made.notes


@pytest.mark.parametrize('more, said', [(1.0001, False), (1.004, False), (1.02, True)])
def test_a_few_bytes_more_are_not_called_bigger(tmp_path, guard, monkeypatch, more, said):
    """The page says "same size" beside it."""
    source = noisy(tmp_path / 'phone.mp4')
    job = import_module('core.encode.make')._Job
    real = job.encode

    def padded(self, wanted):
        made, path = real(self, wanted)
        return replace(made, size=round(source.stat().st_size * more)), path
    monkeypatch.setattr(job, 'encode', padded)
    made = convert(source, presets.smaller(100), guard)
    assert (texts.CAME_OUT_BIGGER in made.notes) == said


def test_a_result_that_did_get_bigger_says_so_first(tmp_path, guard):
    source = noisy(tmp_path / 'tight.webm', codec=('-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8', '-crf', '60', '-b:v', '0'),
                   sound=False)
    made = convert(source, presets.smaller(100), guard)
    assert (words.shorter(source.stat().st_size, made.size).endswith('bigger')) == (made.notes[0] == texts.CAME_OUT_BIGGER)


# ----- "Phone" and "TV" -----

def test_what_a_phone_or_tv_plays_already_is_copied():
    for preset in (presets.PHONE, presets.TV):
        made = plan(playable(), preset, FakeEngine())
        assert not made.encoder and made.notes == (texts.ALREADY_PLAYS,)
    assert not plan(playable(variable=True), presets.PHONE, FakeEngine()).encoder
    assert not plan(playable(fps=60, colours=dict(level=42, profile='High')), presets.TV, FakeEngine()).encoder


@pytest.mark.parametrize('form', [dict(codec='hevc'), dict(fps=60), dict(width=3840, height=2160), dict(pixels='yuv420p10le', bits=10),
                                  dict(pixels='yuv444p'), dict(interlaced=True), dict(square=False), dict(size=400_000_000),
                                  dict(colours=dict(level=51, profile='High')), dict(colours=dict(level=40, profile='High 4:4:4 Predictive')),
                                  dict(colours={})])
def test_what_some_phones_cannot_play_is_made_anew(form):
    assert plan(playable(**form), presets.PHONE, FakeEngine()).encoder


def test_a_phone_gets_a_copy_with_sound_it_can_play(tmp_path, guard):
    form = (*FAST, '-level', '4.0')
    good = noisy(tmp_path / 'good.mkv', codec=form)
    made = convert(good, presets.PHONE, guard)
    assert media.stream_hashes(made.path) == media.stream_hashes(good) and made.notes == (texts.ALREADY_PLAYS,)
    film = noisy(tmp_path / 'film.mkv', codec=(*form, '-c:a', 'ac3', '-ac', 6))
    made = convert(film, presets.PHONE, guard)
    sound, = media.read(made.path).audio
    assert (sound.codec, sound.channels) == ('aac', 2) and picture_of(made.path) == picture_of(film)
    assert made.notes == (texts.ONLY_THE_SOUND,)
    silent = convert(film, replace(presets.PHONE, sound='none'), guard)
    assert not media.read(silent.path).audio and picture_of(silent.path) == picture_of(film)


# ----- "As it is" -----

@pytest.mark.parametrize('codec, suffix, format_', [(FAST, '.mkv', 'mp4'), (HEVC, '.mkv', 'mov'), (FAST, '.mp4', 'mkv'),
                                                    (('-c:v', 'mpeg4', '-q:v', '5'), '.avi', 'mp4')])
def test_only_the_kind_of_file_changes(codec, suffix, format_, tmp_path, guard):
    source = noisy(tmp_path / f'clip{suffix}', codec=codec)
    made = convert(source, replace(presets.AS_IT_IS, format=format_), guard)
    assert made.path.suffix == f'.{format_}' and made.notes == (texts.ONLY_THE_KIND,)
    before, after = media.read(source), media.read(made.path)
    assert after.video.codec == before.video.codec and after.audio[0].codec == before.audio[0].codec
    assert after.seconds == pytest.approx(before.seconds, abs=0.1)


def played(path) -> str:
    """The pictures and the sound themselves, however they are stored."""
    return hidden.run([proc.exe('ffmpeg'), '-v', 'error', '-i', str(path), '-map', '0:v', '-map', '0:a', '-c:a', 'pcm_f64le', '-f', 'streamhash', '-'], capture_output=True,
                      check=True, text=True).stdout


@pytest.mark.parametrize('codec, suffix, stored', [('pcm_bluray', '.m2ts', 'pcm_s24le'), ('adpcm_ima_qt', '.mov', 'pcm_s16le'),
                                                   ('pcm_f32be', '.mov', 'pcm_f32le'), ('pcm_s8', '.mov', 'pcm_s16le'),
                                                   ('adpcm_ms', '.avi', 'adpcm_ms'), ('pcm_s16be', '.mov', 'pcm_s16be')])
def test_mkv_takes_raw_and_old_sound_with_nothing_lost(codec, suffix, stored, tmp_path, guard):
    source = noisy(tmp_path / f'film{suffix}', codec=(*FAST, '-c:a', codec, '-ac', '2'))
    made = convert(source, replace(presets.AS_IT_IS, format='mkv'), guard)
    assert media.read(made.path).audio[0].codec == stored and made.notes == (texts.ONLY_THE_KIND,)
    assert played(made.path) == played(source)


def test_all_the_sound_comes_along_and_only_what_cannot_stay_is_made_anew(tmp_path, guard):
    source = tmp_path / 'two.mkv'
    ffmpeg('-i', noisy(tmp_path / 'one.mp4'), '-map', '0:v', '-map', '0:a', '-map', '0:a', '-c:v', 'copy', '-c:a:0', 'copy', '-c:a:1', 'libvorbis',
           source)
    made = convert(source, presets.AS_IT_IS, guard)
    assert [track.codec for track in media.read(made.path).audio] == ['aac', 'aac']
    assert picture_of(made.path) == picture_of(source) and made.notes == (texts.ONLY_THE_SOUND,)


def test_a_picture_the_format_cannot_hold_is_refused_and_not_made_anew(tmp_path, guard):
    source = noisy(tmp_path / 'clip.mp4')
    with pytest.raises(ConversionError, match='WebM cannot hold'):
        convert(source, replace(presets.AS_IT_IS, format='webm', codec='vp9'), guard)
    assert not left_behind(guard)


def test_a_damaged_video_is_not_quietly_made_anew(tmp_path, guard):
    source = noisy(tmp_path / 'clip.mp4')
    data = bytearray(source.read_bytes())
    middle = len(data) // 2
    data[middle:middle + 300] = bytes(300)
    source.write_bytes(data)
    with pytest.raises(ConversionError, match='as it is'):
        convert(source, replace(presets.AS_IT_IS, format='mkv'), guard)
    assert not left_behind(guard)


def test_a_copy_can_end_earlier(tmp_path, guard):
    source = noisy(tmp_path / 'clip.mkv', seconds=4)
    made = convert(source, replace(presets.AS_IT_IS, end=2.0), guard)
    assert made.seconds == pytest.approx(2, abs=0.15) and media.read(made.path).video.codec == 'h264'
    assert plan(media.read(source), replace(presets.smaller(100), end=2.0), engine()).encoder == ''


def test_as_it_is_means_as_it_is():
    for change in (dict(fit_bytes=1), dict(box=(1280, 720)), dict(fps=30), dict(start=1.0), dict(filters=('hflip',)), dict(stay='maybe')):
        with pytest.raises(ValueError):
            replace(presets.AS_IT_IS, **change)
    assert set(FORMATS) == {'mp4', 'mov', 'mkv', 'webm'} and Settings().stay == ''        # a page that asks for nothing gets a new picture


# ----- what a copy must not bring back, and what it needs -----

def test_a_beginning_that_was_cut_off_does_not_come_back_in_another_kind_of_file(tmp_path, guard):
    """An MP4 can hold pictures it says not to show; an MKV cannot say so."""
    source = tmp_path / 'cut.mp4'
    ffmpeg('-ss', 1.4, '-i', make_clip(tmp_path / 'whole.mp4', seconds=4), '-c', 'copy', source)
    assert any(packet.hidden for packet in media.packets(source, 0)) and seconds_of(source)[0] == 1
    shown = seconds_of(source)
    with pytest.raises(ConversionError, match='as it is'):
        convert(source, replace(presets.AS_IT_IS, format='mkv'), guard)
    assert not left_behind(guard)
    made = convert(source, replace(presets.smaller(100), format='mkv'), guard)
    assert seconds_of(made.path) == pytest.approx(shown) and media.read(made.path).seconds == pytest.approx(media.read(source).seconds, abs=0.1)
    kept = convert(source, replace(presets.AS_IT_IS, format='mov'), guard)
    assert seconds_of(kept.path) == shown and picture_of(kept.path) == picture_of(source)


@pytest.mark.parametrize('format_', ['mkv', 'mp4'])
def test_a_file_that_does_not_say_when_each_picture_is_shown_can_be_copied(format_, tmp_path, guard):
    source = tmp_path / 'old.mpg'
    ffmpeg('-i', make_clip(tmp_path / 'clip.mp4', seconds=3), '-c:v', 'mpeg2video', '-bf', 2, '-c:a', 'mp2', source)
    made = convert(source, replace(presets.AS_IT_IS, format=format_), guard)
    assert media.read(made.path).video.codec == media.read(source).video.codec and seconds_of(made.path) == seconds_of(source)
