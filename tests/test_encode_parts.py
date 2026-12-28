"""core.encode.make_parts: several parts of a video as one. What comes out is looked at and listened to."""
from fractions import Fraction

import pytest

from conftest import SECOND_COLOURS, ffmpeg, make_clip, snapshot
from core import media
from core.encode import CannotFit, Damaged, Settings, make_parts, texts
from core.errors import Cancelled, ConversionError
from tests.encode_help import loud, pictures, seconds_of

HIGH = Settings(quality='high', sound_kbps=256)


def join(path, parts, guard, settings=HIGH, **more):
    return make_parts(media.read(path), parts, settings, guard, 'Trimmed', 'made', **more)


def beeping(path, *, seconds=8, fps=25, codec=('-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p'), sound=('-c:a', 'aac'), extra=()):
    """One plain colour per second; a tone is heard in every second one (1, 3, 5, 7)."""
    inputs = [part for second in range(seconds) for part in
              ('-f', 'lavfi', '-i', f'color=c={SECOND_COLOURS[second]}:s=160x90:r={fps}:d=1')]
    ffmpeg(*inputs, '-f', 'lavfi', '-i', f"sine=500:r=48000:d={seconds},volume='mod(floor(t),2)':eval=frame", '-filter_complex',
           ''.join(f'[{second}:v]' for second in range(seconds)) + f'concat=n={seconds}:v=1[v]', '-map', '[v]', '-map', f'{seconds}:a', *codec, *sound,
           '-g', 50, *extra, path)
    return path


def heard_with_its_pictures(path, fps) -> float:
    """How far (s) the tone's beginnings and ends are from where the pictures say, at worst. A new part of the same kind begins none."""
    seen, sounds = [second % 2 == 1 for second in seconds_of(path)], loud(path)
    worst = 0.0
    for number in range(1, len(seen)):
        if seen[number] != seen[number - 1]:
            at = round(number / float(fps) * 100)
            near = [abs(place - at) for place in range(max(1, at - 30), min(len(sounds), at + 30))
                    if sounds[place] == seen[number] and sounds[place - 1] != seen[number]]
            worst = max(worst, min(near, default=99) / 100)
    return worst


def test_the_parts_come_one_after_the_other_to_the_picture(tmp_path, guard):
    source = make_clip(tmp_path / 'My day.mp4', seconds=6)
    before, progress = snapshot(tmp_path), []
    made = join(source, [(0.5, 1.5), (3.0, 4.2), (5.0, 6.0)], guard, progress=lambda *step: progress.append(step))
    clip = media.read(made.path)
    assert made.path == guard.root / 'Trimmed' / 'made.mp4'
    assert seconds_of(made.path) == [0] * 5 + [1] * 5 + [3] * 10 + [4] * 2 + [5] * 10
    assert clip.seconds == pytest.approx(3.2, abs=0.05) and clip.sound.seconds == pytest.approx(3.2, abs=0.05)
    assert made.notes == ()
    assert [step[0] for step in progress] == sorted(step[0] for step in progress) and progress[-1] == (100, 0)
    assert {name: value for name, value in snapshot(tmp_path).items() if name in before} == before
    assert not [path for path in guard.root.rglob('*') if 'piece' in path.name or path.suffix in ('.pcm', '.txt')]


@pytest.mark.parametrize('fps', [25, '30000/1001', 24])
def test_picture_and_sound_stay_together_over_many_parts(tmp_path, guard, fps):
    source = beeping(tmp_path / 'a.mp4', fps=fps)
    parts = [(at + 0.13, at + 0.13 + 0.571) for at in (0, 0.7, 1.4, 2.1, 2.8, 3.5, 4.2, 4.9, 5.6, 6.3, 7.0)]
    made = join(source, parts, guard)
    clip = media.read(made.path)
    assert heard_with_its_pictures(made.path, Fraction(fps)) <= 0.03
    assert abs(clip.video.seconds - clip.sound.seconds) < 0.03
    assert clip.video.fps == Fraction(fps)


def test_a_recording_that_does_not_begin_at_zero(tmp_path, guard):
    source = beeping(tmp_path / 'tv.ts', extra=('-output_ts_offset', 700))
    made = join(source, [(0.5, 2.5), (4.5, 7.5)], guard)
    assert seconds_of(made.path) == [0] * 13 + [1] * 25 + [2] * 12 + [4] * 13 + [5] * 25 + [6] * 25 + [7] * 12 \
        or len(seconds_of(made.path)) == 125
    assert heard_with_its_pictures(made.path, 25) <= 0.05


def test_every_sound_track_and_its_language_is_kept_and_a_track_that_is_over_is_silent(tmp_path, guard):
    source = tmp_path / 'two.mkv'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=25:d=4', '-f', 'lavfi', '-i', 'sine=400:r=48000:d=4', '-f', 'lavfi', '-i',
           'sine=600:r=44100:d=1.5', '-map', 0, '-map', 1, '-map', 2, '-c:v', 'libx264', '-preset', 'ultrafast', '-c:a', 'aac', '-ac:a:0', 6,
           '-metadata:s:a:0', 'language=eng', '-metadata:s:a:1', 'language=spa', '-metadata', 'title=Us', source)
    made = join(source, [(0.0, 1.0), (2.0, 3.0)], guard, Settings(format='mkv', quality='high'))
    clip = media.read(made.path)
    assert [(track.channels, track.language) for track in clip.audio] == [(6, 'eng'), (1, 'spa')]
    assert clip.tags.get('title') == 'Us'
    second = loud(made.path, 1)
    assert all(second[5:95]) and not any(second[110:190])


def test_a_video_without_sound(tmp_path, guard):
    source = make_clip(tmp_path / 'a.mp4', seconds=3, sound=False)
    made = join(source, [(0, 1), (2, 3)], guard)
    assert seconds_of(made.path) == [0] * 10 + [2] * 10 and not media.read(made.path).audio


def test_hdr_stays_in_hevc_and_becomes_normal_in_h264(tmp_path, guard):
    source = tmp_path / 'hdr.mov'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25:d=3', '-vf', 'format=yuv420p10le', '-c:v', 'libx265', '-preset', 'ultrafast', '-x265-params',
           'log-level=error:colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc', '-tag:v', 'hvc1', '-color_primaries', 'bt2020',
           '-color_trc', 'arib-std-b67', '-colorspace', 'bt2020nc', source)
    kept = media.read(join(source, [(0, 1), (2, 3)], guard, Settings(format='mov', codec='hevc', quality='high')).path)
    assert (kept.video.codec, kept.video.hdr, kept.video.bits) == ('hevc', 'hlg', 10)
    normal = join(source, [(0, 1), (2, 3)], guard)
    assert media.read(normal.path).video.hdr == '' and texts.HDR_TO_NORMAL in normal.notes


@pytest.mark.parametrize('kind, varies', [('mkv', False), ('mp4', True)])
def test_a_picture_that_stands_still_for_long_lasts_until_the_parts_end(tmp_path, guard, kind, varies):
    source = tmp_path / f'screen.{kind}'            # a screen recording: a picture only when something moves
    ffmpeg('-f', 'lavfi', '-i', "testsrc2=s=160x90:r=25:d=10,select='lt(t,1)+between(t,7,7.02)+gt(t,9)'", '-f', 'lavfi', '-i', 'sine=400:d=10',
           '-fps_mode', 'vfr', '-c:v', 'libx264', '-preset', 'ultrafast', source)
    assert media.read(source).video.variable == varies          # (an MKV does not always say so)
    made = join(source, [(0.5, 4.0), (6.0, 8.0)], guard)
    clip = media.read(made.path)
    assert clip.video.seconds == pytest.approx(5.5, abs=0.05) and clip.sound.seconds == pytest.approx(5.5, abs=0.05)


def test_the_whole_fits_under_a_size(tmp_path, guard):
    source = tmp_path / 'noisy.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=30:d=8,noise=alls=20:allf=t', '-f', 'lavfi', '-i', 'sine=440:d=8', '-c:v', 'libx264', '-preset',
           'ultrafast', '-c:a', 'aac', source)
    limit = 700_000
    made = join(source, [(0, 2), (3, 4.5), (6, 8)], guard, Settings(fit_bytes=limit))
    assert made.size <= limit and made.size > limit * 0.6
    assert made.seconds == pytest.approx(5.5, abs=0.1)
    with pytest.raises(CannotFit) as error:
        join(source, [(0, 2), (3, 4.5)], guard, Settings(fit_bytes=20_000))
    assert error.value.smallest > 20_000


def test_subtitles_and_chapters_are_left_out_with_a_word(tmp_path, guard):
    words, marks = tmp_path / 'a.srt', tmp_path / 'chapters.txt'
    words.write_text('1\n00:00:00,500 --> 00:00:02,500\nHello\n', 'utf-8')
    marks.write_text(';FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=2000\ntitle=One\n', 'utf-8')
    plain = make_clip(tmp_path / 'plain.mp4', seconds=3)
    source = tmp_path / 'with.mkv'
    ffmpeg('-i', plain, '-i', words, '-i', marks, '-map', 0, '-map', 1, '-map_chapters', 2, '-c', 'copy', source)
    made = join(source, [(0, 1), (2, 3)], guard)
    clip = media.read(made.path)
    assert not clip.subtitles and not clip.chapters and made.notes == (texts.SUBTITLES_CHAPTERS_LEFT,)


def test_a_tail_of_sound_alone_and_a_part_of_nothing(tmp_path, guard):
    source = tmp_path / 'tail.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'color=red:s=160x90:r=25:d=2', '-f', 'lavfi', '-i', 'sine=400:d=2.4', '-c:v', 'libx264', '-c:a', 'aac', source)
    made = join(source, [(0, 1), (2.02, 2.4)], guard)
    assert len(pictures(made.path)) == 25
    made = join(source, [(0, 0.5), (1, 2.4)], guard)
    clip = media.read(made.path)
    assert clip.video.seconds == pytest.approx(1.5, abs=0.05) and clip.sound.seconds == pytest.approx(1.9, abs=0.05)
    with pytest.raises(ConversionError):
        join(source, [(2.02, 2.4)], guard)


@pytest.mark.parametrize('default', [0, 1])
def test_the_sound_track_that_plays_by_itself_stays_the_same_one(tmp_path, guard, default):
    source = tmp_path / 'two.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=25:d=2', '-f', 'lavfi', '-i', 'sine=400:d=2', '-f', 'lavfi', '-i', 'sine=600:d=2', '-map', 0,
           '-map', 1, '-map', 2, '-c:v', 'libx264', '-preset', 'ultrafast', '-c:a', 'aac', f'-disposition:a:{1 - default}', 0,
           f'-disposition:a:{default}', 'default', source)
    assert [track.default for track in media.read(source).audio] == [default == 0, default == 1]
    for kind in ('mp4', 'mkv'):
        made = join(source, [(0, 0.5), (1, 1.5)], guard, Settings(format=kind, quality='high'))
        assert [track.default for track in media.read(made.path).audio] == [default == 0, default == 1], kind


@pytest.mark.parametrize('kind', ['mp4', 'mkv'])
@pytest.mark.parametrize('limit', [None, 5_000_000])
def test_a_piece_too_short_for_a_picture_does_not_stop_the_others(tmp_path, guard, kind, limit):
    source = tmp_path / f'slow.{kind}'              # four pictures a second, and a little more sound: what is left after a cut can be a tenth of a second
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=4:d=4', '-f', 'lavfi', '-i', 'sine=400:d=4.1', '-c:v', 'libx264', '-preset', 'ultrafast',
           '-c:a', 'aac', source)
    whole = media.read(source).seconds
    made = join(source, [(0, 1), (2, 2.1), (3, 3.5), (4.0, whole)], guard, Settings(quality='high', fit_bytes=limit))
    assert media.read(made.path).video.seconds == pytest.approx(1.5, abs=0.05)
    with pytest.raises(ConversionError) as error:
        join(source, [(2, 2.1)], guard)
    assert str(error.value) == texts.NOTHING_BETWEEN


def test_a_file_that_was_cut_off_is_refused_and_nothing_is_left(tmp_path, guard):
    whole = tmp_path / 'whole.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25:d=60', '-c:v', 'libx264', '-preset', 'ultrafast', '-g', 25, '-movflags', '+faststart', whole)
    half = tmp_path / 'half.mp4'
    half.write_bytes(whole.read_bytes()[:whole.stat().st_size // 2])
    with pytest.raises(Damaged) as error:
        join(half, [(0, 2), (50, 55)], guard)
    assert 20 < error.value.at < 40
    assert join(half, [(0, 1), (3, 4)], guard).seconds == pytest.approx(2, abs=0.1)
    assert [path.name for path in (guard.root / 'Trimmed').iterdir() if not path.name.startswith('.')] == ['made.mp4']


def test_stop_leaves_nothing(tmp_path, guard):
    from core.proc import CancelToken
    source, token = make_clip(tmp_path / 'a.mp4', seconds=4), CancelToken()
    with pytest.raises(Cancelled):
        join(source, [(0, 1), (2, 3)], guard, cancel=token, progress=lambda percent, _left: percent > 5 and token.cancel())
    assert not [path for path in guard.root.rglob('*') if path.is_file() and path.suffix == '.mp4']
