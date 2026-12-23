"""Ordinary files with something odd: recordings whose tracks begin at different moments, subtitles over a cut, tracks no
result can hold, a small fault in a file that would be copied. Each was once refused or cut in the wrong place."""
import re
from dataclasses import replace

import pytest

from conftest import ffmpeg, make_clip
from core import encode, frames, media
from core.encode import cut, fit, texts, tracks
from core.errors import ConversionError
from tests.encode_help import first_loud, pictures, raw, seconds_of
from tools.trim import logic

LATE = 0.8


def recording(path, *, first='sound'):
    """4 s of colours as TV sends them. Sound that begins ``LATE`` s before the picture: the only one, or a second language."""
    flat = make_clip(path.with_name('flat.mp4'), seconds=4, fps=25)
    sounds = ('-map', '1:a') if first == 'sound' else ('-map', '0:a', '-map', '1:a')
    ffmpeg('-itsoffset', LATE, '-i', flat, '-i', flat, '-map', '0:v', *sounds, '-c', 'copy', '-output_ts_offset', 30, path)
    clip = media.read(path)
    assert clip.video.start == pytest.approx(LATE, abs=0.05)
    return clip


def exact(clip, start, end, guard, **more):
    return encode.make(clip, replace(logic.exact_settings(clip), start=start, end=end, **more), guard, 'Out', 'exact')


@pytest.mark.parametrize('suffix', ['.ts', '.mts', '.m2ts'])
def test_a_lossless_cut_from_the_very_beginning_of_a_recording(suffix, tmp_path, guard):
    source = tmp_path / f'clip{suffix}'
    ffmpeg('-i', make_clip(tmp_path / 'flat.mkv', seconds=4, fps=25), '-c:v', 'libx264', '-bf', 3, '-g', 25, '-pix_fmt', 'yuv420p', '-c:a',
           'aac', '-f', 'mpegts', source)
    clip = media.read(source)
    made = cut.cut_lossless(clip, 0.0, 2.0 + clip.video.start, guard, 'Out', 'part')
    assert set(seconds_of(made.path)) == {0, 1}


def test_a_recording_without_the_track_that_begins_first(tmp_path, guard):
    clip = recording(tmp_path / 'tv.ts')
    silent = encode.make(clip, encode.Settings(sound='none'), guard, 'Out', 'whole')
    assert [seconds_of(silent.path).count(second) for second in range(4)] == pytest.approx([25 + LATE * 25, 25, 25, 25], abs=2)
    for start in (0.32, 1.52):
        mark = clip.video.start + start
        shown = seconds_of(exact(clip, mark, mark + 1, guard, sound='none').path)
        assert shown.count(int(start)) == pytest.approx((1 - start % 1) * 25, abs=1.1) and len(shown) == 25
    other = recording(tmp_path / 'two.ts', first='language')
    phone = encode.make(other, encode.Settings(strict=True, sound_kbps=128) if other.sound is other.audio[0] else encode.Settings(),
                        guard, 'Out', 'phone')
    assert phone.seconds == pytest.approx(4 + LATE, abs=0.3)


def subtitled(path):
    words = path.with_name('words.srt')
    words.write_text('1\n00:00:00,500 --> 00:00:02,500\nup already\n\n2\n00:00:03,000 --> 00:00:09,000\nlonger\n', 'utf-8')
    ffmpeg('-i', make_clip(path.with_name('flat.mkv'), seconds=5, fps=25, sound=False), '-i', words, '-map', 0, '-map', 1, '-c', 'copy', '-c:s',
           'mov_text' if path.suffix == '.mp4' else 'subrip', path)
    return media.read(path)


@pytest.mark.parametrize('suffix', ['.mkv', '.mp4'])
def test_a_cut_through_the_subtitles(suffix, tmp_path, guard):
    clip = subtitled(tmp_path / f'clip{suffix}')

    def said(made):
        return re.findall(r'(\d\d:\d\d,\d)\d\d --> \d\d:(\d\d:\d\d,\d)\d\d\r?\n(\w+)', raw(made.path, '-map', '0:s', '-f', 'srt').decode())
    made = exact(clip, 2.0, 4.0, guard)
    assert said(made) == [('00:00,0', '00:00,5', 'up'), ('00:01,0', '00:07,0', 'longer')]
    result = media.read(made.path)
    assert result.video.start == pytest.approx(0, abs=0.03)         # (some ffmpeg versions begin MKV with the sound's run-up)
    assert seconds_of(made.path) == [2] * 25 + [3] * 25
    copied = cut.cut_lossless(clip, 2.0, 4.0, guard, 'Out', 'part')
    assert said(copied)[-1] == ('00:01,0', '00:07,0', 'longer') and seconds_of(copied.path) == [2] * 25 + [3] * 25


@pytest.mark.parametrize('suffix', ['.mkv', '.webm'])
@pytest.mark.parametrize('late', ['picture', 'sound'])
def test_a_track_that_begins_late_is_not_damage(suffix, late, tmp_path, guard):
    flat = make_clip(tmp_path / f'flat{suffix}', seconds=3)
    source = tmp_path / f'late{suffix}'
    ffmpeg('-itsoffset', 1.5, '-i', flat, '-i', flat, '-map', '0:v' if late == 'picture' else '0:a', '-map',
           '1:a' if late == 'picture' else '1:v', '-c', 'copy', source)
    clip = media.read(source)
    assert clip.video.seconds == pytest.approx(3, abs=0.1) and clip.audio[0].seconds == pytest.approx(3, abs=0.1)
    assert encode.make(clip, encode.Settings(), guard, 'Out', 'whole').seconds == pytest.approx(4.5, abs=0.2)


def test_marks_are_the_frames_of_a_picture_that_begins_late(tmp_path, guard):
    source = tmp_path / 'late.mkv'
    flat = make_clip(tmp_path / 'flat.mkv', seconds=4, fps=25)
    ffmpeg('-itsoffset', 0.034, '-i', flat, '-i', flat, '-map', '0:v', '-map', '1:a', '-c', 'copy', source)
    clip = media.read(source)
    keys = media.keyframes(source, clip.video.index)
    assert frames.steady(clip) and clip.video.start == pytest.approx(0.034, abs=0.025)
    assert logic.nearest_frame(clip, keys[2] + 0.001) == pytest.approx(keys[2], abs=0.0015)
    part = logic.Part(logic.nearest_frame(clip, keys[2] + 0.01), logic.nearest_frame(clip, keys[3] + 0.01))
    assert logic.real_start(clip, part, keys) == keys[2]                        # not a whole second earlier
    assert seconds_of(exact(clip, part.start, part.end, guard).path) == [2] * 25


def with_unknown(clip, track, **changes):
    """The clip with one track of a kind that ffmpeg has no name for, or another name."""
    setattr_ = {'audio': clip.audio, 'subtitles': clip.subtitles}
    kind = 'audio' if any(track is one for one in clip.audio) else 'subtitles'
    return replace(clip, **{kind: tuple(replace(one, **changes) if one is track else one for one in setattr_[kind])})


def test_tracks_no_result_can_hold_are_left_out_with_a_word(tmp_path):
    words = tmp_path / 'words.srt'
    words.write_text('1\n00:00:00,100 --> 00:00:00,900\nHello\n', 'utf-8')
    source = tmp_path / 'clip.mkv'
    ffmpeg('-i', make_clip(tmp_path / 'flat.mkv', seconds=1), '-i', words, '-map', 0, '-map', '0:a', '-map', 1, '-c', 'copy', source)
    clip = media.read(source)
    for name in ('', 'apple_apac'):
        spatial = with_unknown(clip, clip.audio[1], codec=name)
        chosen = tracks.choose(spatial, 'mp4')
        assert [track.index for track in chosen.audio] == [clip.audio[0].index]
        assert chosen.notes == (texts.SOUND_UNREADABLE.format(count=1),)
    teletext = with_unknown(clip, clip.subtitles[0], codec='dvb_teletext', text=False)
    chosen = tracks.choose(teletext, 'mkv')
    assert not chosen.subtitles and chosen.notes == (texts.SUBTITLES_NOT_KEPT.format(count=1),)
    pictured = with_unknown(clip, clip.subtitles[0], codec='hdmv_pgs_subtitle', text=False)
    assert tracks.choose(pictured, 'mkv').subtitles and not tracks.choose(pictured, 'mkv', small=True).subtitles


def test_old_quicktime_sound_stays_in_its_own_kind_of_file(tmp_path, guard):
    source = tmp_path / 'old.mov'
    ffmpeg('-i', make_clip(tmp_path / 'flat.mov', seconds=2), '-c:v', 'copy', '-c:a', 'adpcm_ima_qt', source)
    made = cut.cut_lossless(media.read(source), 0.0, 1.0, guard, 'Out', 'part')
    assert made.path.suffix == '.mov' and media.read(made.path).audio[0].codec == 'adpcm_ima_qt'


def test_a_copy_that_shows_a_fault_is_made_anew(tmp_path, guard):
    source = tmp_path / 'clip.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25:d=6', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-g', 25, source)
    data = bytearray(source.read_bytes())
    at = (data.index(b'mdat') + len(data)) // 2
    data[at:at + 60] = bytes(60)
    source.write_bytes(data)
    small = encode.Settings(fit_bytes=50_000_000)
    made = encode.make(media.read(source), small, guard, 'Out', 'small')
    assert made.seconds == pytest.approx(6, abs=0.2)
    assert any('damaged' in note for note in made.notes) and not any('copied' in note for note in made.notes)


def test_fonts_count_when_a_file_must_fit(tmp_path, guard):
    font = tmp_path / 'font.ttf'
    font.write_bytes(bytes(range(256)) * 2400)              # 614 KB
    source = tmp_path / 'clip.mkv'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25:d=6,noise=alls=40:allf=t', '-attach', font, '-metadata:s:t',
           'mimetype=application/x-truetype-font', '-c:v', 'libx264', '-qp', 18, '-pix_fmt', 'yuv420p', source)
    limit = 1_000_000
    made = encode.make(media.read(source), encode.Settings(format='mkv', fit_bytes=limit), guard, 'Out', 'small')
    assert 0.8 * limit < made.size <= limit
    with pytest.raises(encode.CannotFit) as refused:
        encode.make(media.read(source), encode.Settings(format='mkv', fit_bytes=620_000), guard, 'Out', 'small')
    assert refused.value.smallest > 614_400


def test_a_second_try_with_hardly_any_picture_is_not_made():
    assert fit.hopeless(5, (1280, 720), 30, 'h264') and not fit.hopeless(830, (1280, 720), 30, 'h264')


def test_an_exact_cut_just_before_a_key_frame_of_an_open_group(tmp_path, guard):
    source = tmp_path / 'open.mp4'
    ffmpeg('-f', 'lavfi', '-i', "color=black:s=64x64:r=24:d=4,geq=lum='16+2*N':cb=128:cr=128", '-c:v', 'libx265', '-x265-params',
           'keyint=24:min-keyint=24:scenecut=0:bframes=4:log-level=error', '-tag:v', 'hvc1', '-pix_fmt', 'yuv420p', source)
    clip = media.read(source)
    whole = [colour[0] for colour in pictures(source)]
    for number in range(44, 49):
        shown = [colour[0] for colour in pictures(exact(clip, number / 24, (number + 5) / 24, guard).path)]
        assert shown == pytest.approx(whole[number:number + 5], abs=1.6), number


def test_the_last_frame_is_found_without_keeping_all_of_them(tmp_path, monkeypatch):
    source = tmp_path / 'clip.mkv'
    ffmpeg('-i', make_clip(tmp_path / 'flat.mkv', seconds=3, fps=25), '-f', 'lavfi', '-i', 'sine=d=6', '-map', '0:v', '-map', '1:a', '-c:v',
           'copy', source)
    clip = media.read(source)
    monkeypatch.setattr(frames, '_run', lambda *a: b'')         # nothing at the moment itself: the last one before it
    last = frames._last_before(clip, 5.0, (160, 90), (), None)
    assert last is not None and last.rgb[:3] == raw(source, '-map', '0:v', '-ss', 2.9, '-frames:v', 1, '-f', 'rawvideo', '-pix_fmt', 'rgb24')[:3]


def test_a_result_that_is_really_too_long_is_still_refused(tmp_path):
    from core.encode.checks import check
    with pytest.raises(ConversionError):
        check(make_clip(tmp_path / 'clip.mkv', seconds=4), seconds=2.0)


def test_chapters_stay_in_place_in_an_exact_cut(tmp_path, guard):
    marks, source = tmp_path / 'marks.txt', tmp_path / 'clip.mkv'
    marks.write_text(';FFMETADATA1\n' + ''.join(f'[CHAPTER]\nTIMEBASE=1/1\nSTART={n}\nEND={n + 1}\ntitle={n}\n' for n in range(5)), 'utf-8')
    ffmpeg('-i', make_clip(tmp_path / 'flat.mkv', seconds=5), '-i', marks, '-map', 0, '-map_metadata', 1, '-c', 'copy', source)
    made = exact(media.read(source), 2.2, 3.8, guard)
    found = [(chapter['tags']['title'], float(chapter['start_time'])) for chapter in media.probe(made.path, chapters=True)['chapters']]
    assert found == [('2', pytest.approx(0, abs=0.03)), ('3', pytest.approx(0.8, abs=0.03))]
