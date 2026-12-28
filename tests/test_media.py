"""core.media: what a file holds, as a player shows it."""
import shutil
from fractions import Fraction
from types import SimpleNamespace

import pytest

from conftest import ffmpeg, make_clip
from core import hidden, media
from core.errors import MediaError

X264 = ('-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p')


def pattern(*filters, seconds=1, size='160x90', fps=25):
    chain = ','.join([f'testsrc2=s={size}:r={fps}:d={seconds}', *filters])
    return '-f', 'lavfi', '-i', chain


def test_an_ordinary_clip(sources):
    clip = media.read(sources / 'clip.mp4')
    assert clip.current() and clip.seconds == pytest.approx(2, abs=0.05) and clip.size == clip.path.stat().st_size
    video, sound = clip.video, clip.sound
    assert (video.codec, video.width, video.height, video.rotation, video.square) == ('h264', 160, 90, 0, True)
    assert (video.fps, video.variable, video.bits, video.hdr, video.interlaced, video.upright) == (10, False, 8, '', False, False)
    assert (sound.codec, sound.channels, sound.rate) == ('aac', 1, 48000)


def test_a_phone_clip_is_upright_and_wide_pixels_count(tmp_path):
    flat = make_clip(tmp_path / 'flat.mp4', seconds=1)
    ffmpeg('-display_rotation', -90, '-i', flat, '-c', 'copy', tmp_path / 'phone.mp4')       # as a phone held upright
    phone = media.read(tmp_path / 'phone.mp4').video
    assert (phone.width, phone.height, phone.coded_width, phone.rotation, phone.upright) == (90, 160, 160, 90, True)
    ffmpeg('-i', flat, '-c', 'copy', '-aspect', '4:1', tmp_path / 'wide.mp4')
    wide = media.read(tmp_path / 'wide.mp4').video
    assert (wide.width, wide.height, wide.square) == (360, 90, False)


def test_hdr_ten_bit_and_interlaced(tmp_path):
    ffmpeg(*pattern('format=yuv420p10le', 'setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc'),
           '-c:v', 'libx265', '-preset', 'ultrafast', '-x265-params', 'log-level=error', tmp_path / 'hlg.mp4')
    hdr = media.read(tmp_path / 'hlg.mp4').video
    assert (hdr.hdr, hdr.bits, hdr.codec) == ('hlg', 10, 'hevc')
    ffmpeg(*pattern('interlace', fps=50, size='160x96'), *X264, '-flags', '+ildct+ilme', tmp_path / 'tv.mkv')
    old = media.read(tmp_path / 'tv.mkv').video
    assert old.interlaced and not old.variable and old.fps == 25


def test_a_varying_frame_rate_is_noticed(tmp_path):
    ffmpeg(*pattern("select='if(lt(t,1),1,not(mod(n,3)))'", seconds=2, fps=30), '-fps_mode', 'vfr', *X264, tmp_path / 'vfr.mp4')
    video = media.read(tmp_path / 'vfr.mp4').video
    assert video.variable and 15 < video.fps < 25
    ffmpeg(*pattern(fps='30000/1001', seconds=2), *X264, tmp_path / 'ntsc.mkv')
    steady = media.read(tmp_path / 'ntsc.mkv').video
    assert not steady.variable and steady.fps == Fraction(30000, 1001)


def test_a_file_that_does_not_state_its_length_is_measured(tmp_path):
    clip = make_clip(tmp_path / 'clip.webm', seconds=2)
    live = tmp_path / 'live.webm'                   # as a browser records: written without knowing the end
    with open(live, 'wb') as out:
        hidden.run([shutil.which('ffmpeg'), '-v', 'error', '-nostdin', '-i', clip, '-c', 'copy', '-live', '1', '-f', 'webm', '-'],
                   stdout=out, check=True)
    assert 'duration' not in media.probe(live)['format']
    assert media.read(live).seconds == pytest.approx(2, abs=0.05)
    ffmpeg(*pattern(seconds=2), '-c:v', 'mpeg2video', tmp_path / 'raw.m2v')
    assert media.read(tmp_path / 'raw.m2v').seconds == pytest.approx(2, abs=0.1)


def test_tracks_covers_and_subtitles(tmp_path):
    words = tmp_path / 'words.srt'
    words.write_text('1\n00:00:00,100 --> 00:00:00,900\nHello\n', 'utf-8')
    ffmpeg(*pattern(), '-f', 'lavfi', '-i', 'sine=d=1', '-f', 'lavfi', '-i', 'sine=880:d=1', '-i', words, '-map', 0, '-map', 1, '-map', 2,
           '-map', 3, *X264, '-c:a', 'aac', '-c:s', 'copy', '-metadata:s:a:1', 'language=spa', '-metadata:s:a:1', 'title=Second',
           '-disposition:a:0', 0, '-disposition:a:1', 'default', '-metadata', 'title=A name', tmp_path / 'full.mkv')
    clip = media.read(tmp_path / 'full.mkv')
    assert [track.index for track in clip.audio] == [1, 2] and clip.sound.index == 2
    assert (clip.sound.language, clip.sound.title) == ('spa', 'Second')
    assert [(track.codec, track.text) for track in clip.subtitles] == [('subrip', True)] and clip.tags['title'] == 'A name'

    ffmpeg('-f', 'lavfi', '-i', 'color=red:s=64x64', '-frames:v', 1, tmp_path / 'cover.png')
    ffmpeg('-i', tmp_path / 'cover.png', '-f', 'lavfi', '-i', 'sine=d=1', '-map', 1, '-map', 0, '-c:v', 'copy', '-c:a', 'aac',
           '-disposition:v:0', 'attached_pic', tmp_path / 'song.m4a')
    song = media.read(tmp_path / 'song.m4a')
    assert song.video is None and song.covers == (1,) and song.audio


def test_key_frames_are_counted_from_the_clips_start(tmp_path):
    clip = make_clip(tmp_path / 'clip.mp4', seconds=3, sound=False)
    assert media.keyframes(clip, 0) == [0, 1, 2]
    late = tmp_path / 'late.ts'                     # recordings from TV do not start counting at 0
    ffmpeg('-i', clip, '-c', 'copy', '-output_ts_offset', 100, late)
    read = media.read(late)
    assert media.clip_zero(read.info) > 99 and read.video.start == 0 and read.seconds == pytest.approx(3, abs=0.05)
    assert media.keyframes(late, 0) == pytest.approx([0, 1, 2], abs=0.001)


def test_a_key_frame_the_file_hides_is_no_place_to_cut(tmp_path):
    ffmpeg('-ss', 0.5, '-i', make_clip(tmp_path / 'clip.mp4', seconds=3), '-c', 'copy', '-copypriorss', 1, tmp_path / 'hides.mp4')
    clip = media.read(tmp_path / 'hides.mp4')
    assert clip.seconds == pytest.approx(2.5, abs=0.05)
    assert media.keyframes(clip.path, clip.video.index) == pytest.approx([0.5, 1.5], abs=0.001)


@pytest.mark.parametrize('line', ['0,v,SHA256={picture}', '0,        7649, {picture}', '0,        7649, {picture}, S=1,       36, {turn}'])
def test_the_checksum_is_that_of_the_picture_and_not_of_its_turn(tmp_path, monkeypatch, line):
    """As ffmpeg 8, ffmpeg 9, and ffmpeg 9 with a video that was filmed upright say it."""
    said = f"#extradata 0,   46, {'c' * 64}\n{line.format(picture='a' * 64, turn='b' * 64)}\n1,       9000, {'d' * 64}\n"
    monkeypatch.setattr(media.proc, 'run', lambda *_, **__: SimpleNamespace(returncode=0, stdout=said))
    assert media.stream_hashes(tmp_path / 'clip.mp4') == {0: 'a' * 64, 1: 'd' * 64}


def test_stream_hashes_prove_a_copy(tmp_path, sources):
    copy = tmp_path / 'copy.mkv'
    ffmpeg('-i', sources / 'clip.mp4', '-c', 'copy', copy)
    before = media.stream_hashes(sources / 'clip.mp4')
    assert len(before) == 2 and all(len(value) == 64 for value in before.values())
    assert media.stream_hashes(copy) == before
    ffmpeg('-i', copy, *X264, '-crf', 40, '-c:a', 'copy', tmp_path / 'new.mkv')
    after = media.stream_hashes(tmp_path / 'new.mkv')
    assert after[1] == before[1] and after[0] != before[0]


def test_what_is_no_video_is_an_error_in_words(tmp_path):
    junk, empty = tmp_path / 'junk.mp4', tmp_path / 'empty.mp4'
    junk.write_bytes(b'not a video at all' * 100)
    empty.touch()
    for path in (junk, empty, tmp_path / 'gone.mp4'):
        with pytest.raises(MediaError):
            media.read(path)
