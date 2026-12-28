"""core.encode.plan and the arithmetic under it: no program is started here."""
import string
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import pytest

from core import language
from core.encode import CannotFit, Settings, fit, limits, picture, plan, presets, texts, tracks
from core.errors import ConversionError, FileProblem, MultitoolError
from core.media import AudioTrack, Clip, SubtitleTrack, VideoTrack


class FakeEngine:
    """An ffmpeg that has everything, and maybe a graphics card."""
    filters = {'zscale'}

    def __init__(self, card=None):
        self.card = card

    def graphics(self, codec):
        return f'{codec}_{self.card}' if self.card else None

    def deep(self, codec):
        return True


def clip(width=1920, height=1080, fps=30, seconds=60.0, size=400_000_000, audio=1, codec='h264', colours=(), subtitles=(), **video):
    track = VideoTrack(0, codec, width, height, video.pop('coded_width', width), height, fps=Fraction(fps), seconds=seconds,
                       pixels=video.pop('pixels', 'yuv420p'), **video)
    sounds = tuple(AudioTrack(number + 1, 'aac', 2, 48000, default=number == 0, seconds=seconds) for number in range(audio))
    info = {'streams': [{'index': 0, 'codec_type': 'video', **dict(colours)}], 'format': {}}
    return Clip(Path('/clips/a.mp4'), size, seconds, 'mov,mp4,m4a,3gp,3g2,mj2', track, sounds, subtitles, info=info)


def words(made) -> str:
    return ' '.join(str(arg) for run in made.runs for arg in run.args)


@pytest.mark.parametrize('size, box, wanted', [
    ((3840, 2160), (1920, 1080), (1920, 1080)), ((1080, 1920), (1920, 1080), (1080, 1920)),
    ((2160, 3840), (1920, 1080), (1080, 1920)), ((1440, 1440), (1920, 1080), (1080, 1080)),
    ((641, 479), (1920, 1080), (640, 478)), ((320, 180), (1920, 1080), (320, 180)), ((4096, 1716), (1920, 1080), (1920, 804)),
    ((641, 479), None, (640, 478))])
def test_the_picture_fits_the_box_whichever_way_it_is_turned(size, box, wanted):
    assert picture.fitted(size, box) == wanted


@pytest.mark.parametrize('fps, most, wanted', [(60, 30, 30), (50, 30, 25), (Fraction(60000, 1001), 30, Fraction(30000, 1001)),
                                               (120, 30, 30), (90, 30, 30), (75, 30, 25), (30, 30, 30), (24, 30, 24), (240, 60, 60)])
def test_extra_pictures_are_left_out_evenly(fps, most, wanted):
    assert picture.limited_rate(Fraction(fps), most) == wanted


@pytest.mark.parametrize('average, wanted', [('29.8', 30), ('12.5', 30), ('41', 60), ('58.9', 60), ('24.2', 24), ('238', 238)])
def test_a_varying_rate_becomes_the_one_that_was_meant(average, wanted):
    track = VideoTrack(0, 'h264', 10, 10, 10, 10, fps=Fraction(average), variable=True)
    assert abs(picture.steady_rate(track) - wanted) < 0.1


def test_the_presets():
    phone = plan(clip(3840, 2160, 60, audio=2), presets.PHONE, FakeEngine())
    assert (phone.size, phone.fps, phone.sounds) == ((1920, 1080), 30, 1)
    for part in ('-crf 21', '-level:v 4.0', '-profile:v high', '-maxrate 10000k', '-bufsize 20000k', '-b:a:0 160k', '-ac:a:0 2',
                 '-ar:a:0 48000', 'format=yuv420p', '+faststart'):
        assert part in words(phone), part
    tv = plan(clip(3840, 2160, 60, audio=2), presets.TV, FakeEngine())
    assert (tv.size, tv.fps, tv.sounds, tv.encoder) == ((1920, 1080), 60, 1, 'libx264')
    assert '-crf 18' in words(tv) and '-b:a:0 192k' in words(tv) and '-ac:a:0 2' in words(tv) and '10000k' not in words(tv)
    assert presets.smaller().fit_bytes == 100_000_000 and presets.discord().fit_bytes == 19_000_000


def test_limits_stay_below_what_the_service_says():
    assert limits.LOOKED_UP and {name: limit.target for name, limit in limits.DISCORD.items()} == {
        'free': 19_000_000, 'basic': 48_000_000, 'nitro': 950_000_000, 'boosted_50': 48_000_000, 'boosted_100': 95_000_000}
    assert all(limit.target < limit.megabytes * limits.MB for limit in limits.DISCORD.values())


def test_few_bits_make_a_smaller_picture_and_then_no_picture():
    sizes = []
    for seconds in (20, 180, 900, 1300):
        made = plan(clip(fps=60, seconds=float(seconds), size=10 ** 10), presets.discord(), FakeEngine())
        assert made.bytes <= 19_000_000 and len(made.runs) == 2
        bits = (made.kbps + 32) * 125 * seconds
        assert bits < 19_000_000
        sizes.append((made.size[1], made.fps))
    assert sizes[0] == (1080, 60) and sizes == sorted(sizes, reverse=True) and sizes[-1][0] <= 360 and sizes[1][1] <= 30
    with pytest.raises(CannotFit) as stop:
        plan(clip(seconds=5 * 3600.0, size=10 ** 10), presets.discord(), FakeEngine())
    assert 19_000_000 < stop.value.smallest < 500_000_000 and '5:00:00' in str(stop.value)
    enough = replace(presets.discord(), fit_bytes=stop.value.smallest)
    assert plan(clip(seconds=5 * 3600.0, size=10 ** 10), enough, FakeEngine()).kbps


@pytest.mark.parametrize('seconds, codec, sounds', [(7000, 'h264', 1), (100_000, 'hevc', 1), (30_000, 'av1', 0), (300_000, 'vp9', 1)])
def test_the_smallest_size_named_does_work(seconds, codec, sounds):
    ask = dict(size=(1920, 1080), box=None, fps=Fraction(30), most_fps=None, codec=codec, sounds=sounds, sound_kbps=128)
    least = fit.fit(1000, seconds, **ask)
    assert isinstance(least, int) and isinstance(fit.fit(least, seconds, **ask), fit.Fit)


def test_never_more_bits_than_the_source_has():
    small = plan(clip(1280, 720, seconds=60.0, size=4_000_000), presets.smaller(100), FakeEngine())
    assert not small.encoder and texts.ALREADY_FITS.format(limit='100 MB') in small.notes      # copied
    other = plan(clip(1280, 720, seconds=60.0, size=4_000_000, codec='mpeg2video'), presets.smaller(100), FakeEngine())
    assert other.kbps < 600 and other.bytes < 10_000_000 and texts.FITS_ALREADY.format(limit='100 MB') in other.notes


@pytest.mark.parametrize('change', [dict(codec='hevc'), dict(pixels='yuv420p10le', bits=10), dict(fps=120), dict(interlaced=True),
                                    dict(width=3840, height=2160), dict(square=False)])
def test_a_clip_in_another_form_is_not_just_copied(change):
    assert plan(clip(**{'size': 5_000_000, **change}), presets.discord(), FakeEngine()).encoder


def test_a_wrong_result_is_corrected_downwards():
    first = plan(clip(size=10 ** 9), presets.discord(), FakeEngine())
    second = first.again(21_000_000, 19_000_000)
    assert len(second.runs) == 1 and '-pass 2' in words(second) and f'-b:v {second.kbps}k' in words(second)
    assert (first.kbps - second.kbps) * 125 * 60 > 2_000_000


HDR = {'color_transfer': 'arib-std-b67', 'color_space': 'bt2020nc', 'color_primaries': 'bt2020', 'color_range': 'tv'}


def test_hdr_becomes_normal_only_where_it_cannot_stay():
    phone = clip(codec='hevc', pixels='yuv420p10le', bits=10, hdr='hlg', dolby_vision=True, colours=HDR)
    normal = plan(phone, presets.PHONE, FakeEngine())
    assert 'tonemap' in words(normal) and 'color_trc=bt709' in words(normal) and texts.HDR_TO_NORMAL in normal.notes
    kept = plan(phone, Settings(codec='hevc'), FakeEngine())
    assert 'tonemap' not in words(kept) and 'color_trc=arib-std-b67' in words(kept) and 'yuv420p10le' in words(kept)
    assert '-dolbyvision 0' in words(kept) and kept.notes == (texts.DOLBY_VISION_LEFT,)
    bare = FakeEngine()
    bare.filters = set()
    with pytest.raises(ConversionError):
        plan(phone, presets.PHONE, bare)
    only = {**HDR, 'side_data_list': [{'side_data_type': 'DOVI configuration record', 'dv_profile': 5}]}
    with pytest.raises(ConversionError, match='Dolby Vision'):
        plan(clip(codec='hevc', bits=10, dolby_vision=True, colours=only), presets.PHONE, FakeEngine())


def test_the_graphics_card_only_makes_quality_based_videos():
    wanted = Settings(graphics_card=True)
    assert plan(clip(), wanted, FakeEngine('nvenc')).encoder == 'h264_nvenc'
    assert plan(clip(), replace(wanted, graphics_card=False), FakeEngine('nvenc')).encoder == 'libx264'
    assert plan(clip(), wanted, FakeEngine()).encoder == 'libx264'
    assert plan(clip(), replace(wanted, fit_bytes=19_000_000), FakeEngine('nvenc')).encoder == 'libx264'


def test_tracks_that_cannot_come_along_are_named():
    blu_ray = (SubtitleTrack(8, 'subrip', True), SubtitleTrack(9, 'hdmv_pgs_subtitle', False))
    mp4 = plan(clip(audio=3, subtitles=blu_ray), presets.PHONE, FakeEngine())
    assert set(mp4.notes) == {texts.SOUND_TRACKS_LEFT.format(count=2), texts.SUBTITLES_LEFT.format(count=1)}
    assert '0:8' in words(mp4) and '0:9' not in words(mp4) and 'mov_text' in words(mp4)
    mkv = plan(clip(audio=3, subtitles=blu_ray), Settings(format='mkv'), FakeEngine())
    assert not mkv.notes and mkv.sounds == 3 and '0:9' in words(mkv)


def test_what_is_missing_is_said_before_the_rest():
    film = clip(size=5_000_000, audio=2)
    lost, place = texts.SOUND_TRACKS_LEFT.format(count=1), texts.PLACE_LEFT
    copied = plan(replace(film, tags={'location': '+12.3-045.6/'}), presets.smaller(100), FakeEngine())
    assert copied.notes == (lost, texts.ALREADY_FITS.format(limit='100 MB'), place) and copied.lost == 1 and not copied.encoder
    made = plan(clip(3840, 2160, 60, audio=2), presets.smaller(30), FakeEngine())
    assert made.notes[0] == lost and len(made.notes) == 2 and made.lost == 1
    assert plan(clip(size=5_000_000), presets.smaller(100), FakeEngine()).lost == 0


def test_marks_are_moved_to_the_nearest_picture():
    made = plan(clip(fps=10), Settings(start=1.04, end=2.98), FakeEngine())
    assert (made.start, made.seconds) == (1.0, 2.0) and 'trim=end_frame=20' in words(made)
    for start, end in ((2.0, 2.0), (3.0, 1.0), (70.0, 80.0)):
        with pytest.raises(ConversionError):
            plan(clip(fps=10), Settings(start=start, end=end), FakeEngine())


def test_sound_without_a_picture_is_refused():
    with pytest.raises(ConversionError):
        plan(replace(clip(), video=None), presets.PHONE, FakeEngine())


def test_settings_that_cannot_be():
    for wrong in (dict(format='webm'), dict(format='mp4', codec='av1'), dict(quality='best'), dict(strict=True, codec='hevc')):
        with pytest.raises(ValueError):
            Settings(**wrong)


def test_every_text_has_a_spanish_one_with_the_same_fields():
    def forms(text):
        return text.forms() if isinstance(text, language.Plural) else text.values() if isinstance(text, dict) else (text,)

    def fields(text):
        return {name for _, name, _, _ in string.Formatter().parse(text) if name}
    spanish = language.translation('core.encode.texts')
    english = language.english('core.encode.texts')
    assert {key for key in vars(spanish) if language.is_text_name(key)} == set(english)
    for key, text in english.items():
        for one, other in zip(forms(text), forms(getattr(spanish, key)), strict=True):
            assert fields(one) == fields(other) and other, key


def test_a_full_drive_is_noticed_before_the_work(guard, monkeypatch):
    import shutil
    monkeypatch.setattr('core.safety.shutil.disk_usage', lambda place: shutil._ntuple_diskusage(10 ** 12, 10 ** 12, 5 * 10 ** 8))
    guard.check_room(4 * 10 ** 8)
    with pytest.raises(FileProblem, match='1.0 GB is needed and 0.5 GB is free') as stop:
        guard.check_room(10 ** 9)
    assert isinstance(stop.value, MultitoolError) and not guard.root.exists()


def test_no_page_can_keep_the_place():
    chosen = tracks.choose(clip(), 'mp4')
    assert {f'{name}=' for name in tracks.PLACES} <= set(tracks.other_args(chosen, 'mp4'))
    with pytest.raises(TypeError):          # nor ask for it
        tracks.other_args(chosen, 'mp4', places=True)
