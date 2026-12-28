"""core.encode.cut: lossless cuts start visibly at a key frame, end at the mark and hold the source's own pictures."""
import pytest

from conftest import ffmpeg, make_clip
from core import encode, media, proc
from core.encode import Damaged, cut, texts
from core.errors import Cancelled, ConversionError
from tests.encode_help import first_loud, pictures, seconds_of

B_FRAMES = ('-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-bf', '3')
BEEP = "aevalsrc='if(between(t,2,2.5),sin(2*PI*440*t)/2,0)':d=4:s=48000"       # exactly when the third colour begins


def coloured(path, *video, sound=('-c:a', 'aac'), extra=()):
    """4 s, a new colour and a key frame every second, sound from 2.0 to 2.5 s."""
    flat = make_clip(path.with_name('flat.mkv'), seconds=4, fps=25, sound=False)
    ffmpeg('-i', flat, '-f', 'lavfi', '-i', BEEP, *(video or (*B_FRAMES, '-x264-params', 'keyint=25:min-keyint=25:scenecut=0')), *sound,
           *extra, path)
    return path


def lossless(path, start, end, guard, **more):
    return cut.cut_lossless(media.read(path), start, end, guard, 'Trim', 'part', **more)


def packet_hashes(path) -> list[str]:
    from tests.encode_help import raw
    lines = raw(path, '-map', '0:v:0', '-c', 'copy', '-f', 'framehash', '-hash', 'md5').decode().splitlines()
    return [line.split(',')[5].strip() for line in lines if line[0] != '#']


def test_the_plan_starts_at_the_key_frame_before_the_mark(tmp_path):
    clip = media.read(make_clip(tmp_path / 'clip.mp4', seconds=3))
    assert cut.cut_plan(clip, 1.7, 2.5, [0, 1, 2]) == (1, 2.5)
    assert cut.cut_plan(clip, 2, 99, [0, 1, 2]) == (2, clip.seconds)
    assert cut.cut_plan(clip, 1.9995, 2.5, [0, 1, 2]) == (2, 2.5)           # a rounded time still means that key frame
    assert cut.cut_plan(clip, 0, 2.5, [0.04, 1, 2]) == (0.04, 2.5)          # nothing before the first one
    for start, end, keys in ((1, 1, [0, 1]), (1.5, 0.5, [0, 1]), (0, 1, [])):
        with pytest.raises(ConversionError):
            cut.cut_plan(clip, start, end, keys)


OPEN = ('-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-x264-params',
        'open-gop=1:keyint=25:min-keyint=1:bframes=3:b-adapt=0:scenecut=0')
HEVC = ('-c:v', 'libx265', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-tag:v', 'hvc1', '-x265-params',
        'open-gop=1:keyint=25:min-keyint=25:bframes=3:scenecut=0:log-level=error')


@pytest.mark.parametrize('suffix, video, ending', [
    ('.mp4', (), '.mp4'), ('.mov', (), '.mov'), ('.mkv', (), '.mkv'), ('.ts', (), '.mp4'), ('.mkv', OPEN, '.mkv'), ('.mp4', OPEN, '.mp4'),
    ('.ts', OPEN, '.mp4'), ('.mp4', HEVC, '.mp4'), ('.ts', HEVC, '.mp4'),
    ('.mpg', ('-c:v', 'mpeg2video', '-bf', 2, '-g', 25, '-sc_threshold', 10 ** 9), '.mkv')],
    ids=['mp4', 'mov', 'mkv', 'ts', 'open-mkv', 'open-mp4', 'open-ts', 'hevc-mp4', 'hevc-ts', 'mpeg2'])
def test_the_cut_shows_what_was_promised(suffix, video, ending, tmp_path, guard):
    source = coloured(tmp_path / f'clip{suffix}', *video, sound=('-c:a', 'mp2') if suffix == '.mpg' else ('-c:a', 'aac'),
                      extra=('-output_ts_offset', 20) if suffix == '.ts' else ())
    clip = media.read(source)
    keys = media.keyframes(source, clip.video.index)
    start, end = cut.cut_plan(clip, 1.5, 2.8 + clip.video.start, keys)
    made = lossless(source, 1.5, 2.8 + clip.video.start, guard, keyframes=keys)
    result = media.read(made.path)
    assert made.path.suffix == ending and result.video.codec == clip.video.codec
    shown = seconds_of(made.path)
    assert shown == sorted(shown) and set(shown) == {1, 2}      # nothing of the second before
    assert shown.count(1) == pytest.approx((2 + clip.video.start - start) * 25, abs=1.1)
    assert result.video.start == pytest.approx(0, abs=0.03)
    assert end - start - 0.05 <= result.seconds <= end - start + 0.2
    beep = 2 + clip.video.start - start
    assert first_loud(made.path) - result.video.start == pytest.approx(beep, abs=0.04)
    if suffix in ('.mp4', '.mov', '.mkv'):          # the same kind of file: the stored bytes are the very same
        before, after = packet_hashes(source), packet_hashes(made.path)
        assert after[0] == before[25] and set(after) <= set(before) and len(after) >= 44


def test_everything_the_file_can_hold_comes_along(tmp_path, guard):
    words, marks = tmp_path / 'words.srt', tmp_path / 'marks.txt'
    words.write_text('1\n00:00:01,500 --> 00:00:02,000\nHello\n', 'utf-8')
    marks.write_text(';FFMETADATA1\ntitle=A name\n[CHAPTER]\nTIMEBASE=1/1\nSTART=0\nEND=2\ntitle=One\n[CHAPTER]\nTIMEBASE=1/1\nSTART=2\nEND=4\n'
                     'title=Two\n', 'utf-8')
    clip = coloured(tmp_path / 'clip.mkv')
    for suffix, codec in (('.mkv', 'subrip'), ('.mp4', 'mov_text')):
        full = tmp_path / f'full{suffix}'
        ffmpeg('-display_rotation', -90, '-i', clip, '-i', words, '-i', marks, '-map', '0:v', '-map', '0:a', '-map', '0:a', '-map', 1,
               '-map_metadata', 2, '-c', 'copy', '-c:s', codec, '-metadata:s:a:1', 'language=spa', full)
        made = media.read(lossless(full, 1.1, 3, guard).path)
        assert len(made.audio) == 2 and made.audio[1].language == 'spa' and [track.codec for track in made.subtitles] == [codec]
        assert made.tags['title'] == 'A name' and made.chapters == 2 and made.video.rotation == 90
        assert float(made.info['chapters'][1]['start_time']) == pytest.approx(1, abs=0.12)


def test_sound_a_file_cannot_hold_changes_the_kind_of_file(tmp_path, guard):
    source = coloured(tmp_path / 'clip.mts', sound=('-c:a', 'mp2'), extra=('-f', 'mpegts'))
    made = lossless(source, 1.1, 2.5, guard)
    assert made.path.suffix == '.mkv' and media.read(made.path).sound.codec == 'mp2'


def test_a_varying_frame_rate_and_a_hidden_start(tmp_path, guard):
    source = tmp_path / 'vfr.mp4'
    ffmpeg('-i', coloured(tmp_path / 'clip.mkv'), '-vf', "select='if(lt(t,2),1,not(mod(n,5)))'", '-fps_mode', 'vfr', *B_FRAMES, '-force_key_frames',
           '0,1.01,2.01,3.01', '-c:a', 'copy', source)
    made = media.read(lossless(source, 1.2, 3.5, guard).path)
    assert made.video.seconds == pytest.approx(2.5, abs=0.25) and set(seconds_of(made.path)) == {1, 2, 3}
    hides = tmp_path / 'hides.mp4'                  # this file stores a second it says not to show
    ffmpeg('-ss', 0.5, '-i', coloured(tmp_path / 'more.mp4'), '-c', 'copy', '-copypriorss', 1, hides)
    assert set(seconds_of(lossless(hides, 0, 1.4, guard).path)) == {1}


def test_a_broken_source_and_a_cancel_leave_nothing(tmp_path, guard):
    whole = coloured(tmp_path / 'clip.mkv', extra=('-b:v', '2M', '-minrate', '2M', '-maxrate', '2M', '-bufsize', '1M', '-nal-hrd', 'cbr'))
    broken = tmp_path / 'broken.mkv'
    broken.write_bytes(whole.read_bytes()[:int(whole.stat().st_size * 0.6)])
    with pytest.raises(Damaged) as stop:
        lossless(broken, 1, 4, guard)
    assert 1.8 < stop.value.at < 3
    token = proc.CancelToken()
    with pytest.raises(Cancelled):
        lossless(whole, 1, 3, guard, progress=lambda *step: token.cancel(), cancel=token)
    assert not list(guard.root.rglob('*.mkv')) and not [path for path in guard.root.rglob('.*') if path.is_dir()]


def test_a_copy_that_differs_is_not_published(tmp_path, guard, monkeypatch):
    source = coloured(tmp_path / 'clip.mp4')
    real = cut._copy_args

    def one_picture_less(clip, begin, end, pieces, chosen, container, result):
        args = real(clip, begin, end, pieces, chosen, container, result)
        at = args.index('-bsf:v:0') + 1
        args[at] = args[at].replace(f'{pieces.stored})', f'{pieces.stored - 1})', 1)
        return args
    monkeypatch.setattr(cut, '_copy_args', one_picture_less)
    with pytest.raises(ConversionError, match=texts.CUT_DIFFERS[:30]):
        lossless(source, 1, 3, guard)
    assert not list(guard.root.rglob('*.mp4'))


def still_screen(path):
    """A recording of a screen that stands still: red for a second, green from 1.0 s to 5.0 s without any new picture, then blue."""
    ffmpeg('-f', 'lavfi', '-i', 'color=red:s=160x90:r=25:d=1', '-f', 'lavfi', '-i', 'color=lime:s=160x90:r=25:d=4', '-f', 'lavfi', '-i',
           'color=blue:s=160x90:r=25:d=1', '-f', 'lavfi', '-i', 'sine=400:d=6', '-filter_complex',
           "[0][1][2]concat=n=3:v=1,select='lt(n,26)+gte(n,125)'[v]", '-map', '[v]', '-map', '3:a', '-fps_mode', 'vfr', '-c:v', 'libx264',
           '-pix_fmt', 'yuv420p', path)
    return media.read(path)


@pytest.mark.parametrize('suffix', ['mp4', 'mkv'])
@pytest.mark.parametrize('start, end', [(2.0, 6.0), (2.0, 4.0), (4.5, 5.5)])
def test_a_cut_begins_with_the_picture_on_the_screen_even_when_it_came_up_long_before(suffix, start, end, tmp_path, guard):
    clip = still_screen(tmp_path / f'still.{suffix}')
    alone = encode.make(clip, encode.Settings(start=start, end=end), guard, 'Out', 'alone')
    parts = encode.make_parts(clip, [(0.2, 0.8), (start, end)], encode.Settings(), guard, 'Out', 'parts')
    for made, before in ((alone, 0.0), (parts, 0.6)):
        rate = float(media.read(made.path).video.fps)
        green = [colour[1] > 128 for colour in pictures(made.path)[round(before * rate):]]
        assert len(green) == pytest.approx((end - start) * rate, abs=1)
        assert green.count(True) == pytest.approx((min(end, 5.0) - start) * rate, abs=1.1)
        assert green == sorted(green, reverse=True)
