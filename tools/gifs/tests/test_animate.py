"""GIFs and animated WebPs from real little videos, read back with Qt's own reader."""
import pytest

from conftest import ffmpeg, make_clip, snapshot
from core import frames, media
from core.errors import Cancelled, ConversionError, MultitoolError, ProcessFailed
from tools.gifs import animate, logic, readback, texts

from .helpers import Job, busy, colour, files_in, number, numbered, pixel, played


@pytest.fixture
def videos(tmp_path):
    (tmp_path / 'videos').mkdir()
    return tmp_path / 'videos'


def make(clip, guard, start=None, end=None, *, kind=logic.GIF, box=0, rate=10.0, loop=logic.FOREVER, limit=None, job=None,
         progress=None):
    part = logic.part_for(clip, logic.ANIMATION, None) if start is None else logic.Part(start, end)
    spec = animate.Spec(kind, part, box, rate, loop, limit)
    return animate.make(job or Job(), clip, spec, guard, logic.stem(clip), progress=progress)


def shown(made):
    pictures, loops = played(made.path)
    return [picture for picture, _ in pictures], [delay for _, delay in pictures], loops


def test_a_gif_of_the_marked_part(videos, guard):
    source = make_clip(videos / 'beach.mp4', seconds=6)             # red, lime, blue, yellow, magenta, cyan
    before = snapshot(videos)
    percents = []
    made = make(media.read(source), guard, 2.0, 4.0, progress=lambda percent, left, number: percents.append(percent))
    pictures, delays, loops = shown(made)
    assert [colour(picture) for picture in pictures] == ['blue'] * 10 + ['yellow'] * 10
    assert delays == [100] * 20 and loops == -1
    assert (made.width, made.height, made.frames, made.seconds, made.notes) == (160, 90, 20, 2.0, ())
    assert made.size == made.path.stat().st_size and made.path == guard.root / animate.FOLDER / 'beach.gif'
    assert files_in(guard.root) == ['GIFs and frames/beach.gif'] and snapshot(videos) == before
    assert percents == sorted(percents) and percents[-1] <= 100


@pytest.mark.parametrize('kind, rate', [(logic.GIF, 10.0), (logic.GIF, 12.5), (logic.WEBP, 10.0), (logic.WEBP, 15.0)])
def test_size_rate_length_and_count(videos, guard, kind, rate):
    made = make(busy(videos / 'move.mp4'), guard, 0.4, 1.6, kind=kind, box=160, rate=rate)
    pictures, delays, _ = shown(made)
    assert (pictures[0].width(), pictures[0].height()) == (160, 90)
    assert len(pictures) == round(1.2 * rate)
    assert sum(delays) == pytest.approx(len(pictures) * 1000 / rate, abs=2)
    assert max(delays) - min(delays) <= 1


@pytest.mark.parametrize('rate', logic.RATES[logic.GIF])
def test_every_gif_rate_plays_at_its_speed(videos, guard, rate):
    made = make(busy(videos / 'fast.mp4', rate=50, size='64x36'), guard, 0.0, 2.0, rate=rate)
    _, delays, _ = shown(made)
    assert delays == [round(1000 / rate)] * round(2 * rate) and sum(delays) == 2000


@pytest.mark.parametrize('kind', [logic.GIF, logic.WEBP])
def test_played_once(videos, guard, kind):
    made = make(busy(videos / 'move.mp4'), guard, 0.0, 1.0, kind=kind, loop=logic.ONCE)
    assert shown(made)[2] == 0 and readback.read(made.path).loops != -1


@pytest.mark.parametrize('kind', [logic.GIF, logic.WEBP])
def test_fit_under_a_size(videos, guard, kind):
    clip = busy(videos / 'big.mp4', seconds=3, size='640x360', rate=30)
    free = make(clip, guard, 0.0, 3.0, kind=kind, box=480, rate=20.0)
    limit = free.size // 2
    made = make(clip, guard, 0.0, 3.0, kind=kind, box=480, rate=20.0, limit=limit)
    assert made.size <= limit and made.path.stat().st_size == made.size
    assert (made.width, made.rate) != (480, 20.0) or made.size < free.size
    assert max(made.width, made.height) >= animate.FLOOR_SIDE and made.rate >= animate.FLOOR_RATE
    pictures, delays, _ = shown(made)
    assert (pictures[0].width(), pictures[0].height()) == (made.width, made.height)
    assert sum(delays) == pytest.approx(3000, abs=1000 / made.rate + 11)
    assert made.notes and made.notes[0].startswith(texts.MADE_SMALLER[:8])
    assert files_in(guard.root) == ['GIFs and frames/big (1).' + kind, f'GIFs and frames/big.{kind}']


def test_a_size_that_cannot_look_right_is_refused_in_plain_words(videos, guard):
    clip = busy(videos / 'grain.mp4', seconds=4, size='640x360', noise=80)
    before = snapshot(videos)
    with pytest.raises(animate.CannotLookRight) as refused:
        make(clip, guard, 0.0, 4.0, box=480, rate=20.0, limit=300_000)
    said = str(refused.value)
    assert '300 KB' in said and '240×' in said and refused.value.smallest > 300_000
    assert files_in(guard.root) == [] and snapshot(videos) == before
    if refused.value.seconds is not None:                   # what it says would work, does
        made = make(clip, guard, 0.0, refused.value.seconds, box=480, rate=20.0, limit=300_000)
        assert made.size <= 300_000


@pytest.mark.parametrize('kind', [logic.GIF, logic.WEBP])
def test_stopping_leaves_nothing(videos, guard, kind):
    clip = busy(videos / 'move.mp4', seconds=4, size='640x360')
    before, job = snapshot(videos), Job()
    with pytest.raises(Cancelled):
        make(clip, guard, 0.0, 4.0, kind=kind, rate=20.0, job=job, progress=lambda *_: job.token.cancel())
    assert files_in(guard.root) == [] and snapshot(videos) == before
    assert [path.name for path in (guard.root / animate.FOLDER).iterdir()] == []        # the workspace went too


def test_nothing_is_ever_replaced(videos, guard):
    clip = media.read(make_clip(videos / 'beach.mp4', seconds=3))
    first = make(clip, guard, 0.0, 1.0)
    kept = first.path.read_bytes()
    second = make(clip, guard, 1.0, 2.0)
    assert second.path.name == 'beach (1).gif' and first.path.read_bytes() == kept


def test_a_video_without_sound_and_a_very_short_one(videos, guard):
    silent = media.read(make_clip(videos / 'silent.mp4', seconds=2, sound=False))
    assert make(silent, guard).frames == 20
    short = media.read(make_clip(videos / 'blink.mp4', seconds=0.1, sound=False))
    made = make(short, guard)
    assert made.frames == 1 and [colour(picture) for picture in shown(made)[0]] == ['red']
    still = make(short, guard, kind=logic.WEBP)
    assert still.notes == (texts.NOTHING_MOVES,) and colour(shown(still)[0][0]) == 'red'


def test_a_webp_where_nothing_moves_says_so(videos, guard):
    made = make(media.read(make_clip(videos / 'wall.mp4', seconds=2)), guard, 0.0, 1.0, kind=logic.WEBP)
    assert made.notes == (texts.NOTHING_MOVES,) and colour(shown(made)[0][0]) == 'red'


def test_an_animation_has_a_longest_length(videos, guard):
    ffmpeg('-f', 'lavfi', '-i', 'color=red:s=64x36:r=1:d=200', '-c:v', 'libx264', '-preset', 'ultrafast', videos / 'long.mp4')
    clip = media.read(videos / 'long.mp4')
    with pytest.raises(ConversionError) as refused:
        make(clip, guard, 0.0, 180.0, rate=5.0)
    assert '2:00' in str(refused.value) and files_in(guard.root) == []
    assert make(clip, guard, 150.0, 154.0, rate=5.0).frames == 20          # far into a long one


def test_a_varying_frame_rate_keeps_its_times(videos, guard):
    """A screen recording: 30 pictures a second for two seconds, then one every half second."""
    clip = numbered(videos / 'screen.mp4', filters=r",select='lt(n\,60)+not(mod(n\,15))'", extra=('-fps_mode', 'vfr'))
    assert clip.video.variable
    pictures, delays, _ = shown(make(clip, guard, 1.5, 3.5))
    numbers = [number(picture) for picture in pictures]
    assert sum(delays) == 2000 and len(numbers) == 20 and numbers == sorted(numbers)
    assert numbers[:5] == [45, 48, 51, 54, 57]
    assert numbers[5:10] == [60] * 5 and numbers[10:15] == [75] * 5 and numbers[15:] == [90] * 5


def test_a_picture_that_began_long_before_the_part(videos, guard):
    """A screen that stands still: the frame at 2.0 s is on it until 4.0 s."""
    clip = numbered(videos / 'still.mp4', seconds=6, filters=r",select='lt(n\,30)+not(mod(n\,60))'", extra=('-fps_mode', 'vfr'))
    pictures, _, _ = shown(make(clip, guard, 3.5, 4.5))
    assert [number(picture) for picture in pictures] == [60] * 5 + [120] * 5


@pytest.mark.parametrize('name, rate', [('a.mp4', '30'), ('b.mkv', '30000/1001'), ('c.ts', '30')])
def test_each_picture_is_the_one_shown_at_that_moment(videos, guard, name, rate):
    clip = numbered(videos / name, rate=rate, seconds=4)
    fps = float(clip.video.fps)
    start = 45 / fps                                    # where frame 45 begins
    pictures, _, _ = shown(make(clip, guard, start, start + 1.0))
    assert [number(picture) for picture in pictures] == [int((start + place / 10) * fps + 0.03) for place in range(10)]


def test_hdr_gets_normal_colours(videos, guard):
    """White paper (203 nits) is a middle value in an HDR video: untreated it would look grey."""
    ffmpeg('-f', 'lavfi', '-i', 'color=black:s=160x90:r=10:d=1,format=yuv420p10le,geq=lum='
           "'if(lt(X,80),64+876*0.5807,64+876*0.3691)':cb=512:cr=512,"
           'setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc', '-c:v', 'ffv1', videos / 'hdr.mkv')
    clip = media.read(videos / 'hdr.mkv')
    assert clip.video.hdr
    for kind in (logic.GIF, logic.WEBP):
        picture = shown(make(clip, guard, 0.0, 1.0, kind=kind))[0][0]
        white, grey = pixel(picture, 40, 45), pixel(picture, 120, 45)
        assert 205 < white[1] < 240 and 55 < grey[1] < 105, (kind, white, grey)
        assert max(white) - min(white) <= 6 and max(grey) - min(grey) <= 6


def test_a_turned_video_is_turned(videos, guard):
    clip = numbered(videos / 'flat.mp4', seconds=1)
    ffmpeg('-display_rotation', '90', '-i', clip.path, '-c', 'copy', videos / 'turned.mp4')
    turned = media.read(videos / 'turned.mp4')
    made = make(turned, guard, 0.5, 1.0)
    picture = shown(made)[0][0]
    assert (made.width, made.height) == (90, 160)
    exact = frames.still(turned, 0.5, max_width=90, max_height=160)
    for x, y in ((45, 8), (45, 80), (45, 150)):
        start = (y * exact.width + x) * 3
        assert pixel(picture, x, y) == pytest.approx(tuple(exact.rgb[start:start + 3]), abs=24)


def test_a_damaged_video_gives_plain_words_and_no_file(videos, guard):
    whole = videos / 'whole.mp4'
    make_clip(whole, seconds=4, extra=('-movflags', '+faststart'))
    half = videos / 'half.mp4'
    data = whole.read_bytes()
    half.write_bytes(data[:len(data) * 2 // 5])
    clip = media.read(half)
    with pytest.raises(MultitoolError) as problem:
        make(clip, guard, 2.5, 3.5)
    assert 'Traceback' not in str(problem.value) and str(problem.value).strip().endswith('.')
    assert files_in(guard.root) == []


def test_reading_back_notices_a_cut_off_file(videos, guard):
    made = make(busy(videos / 'move.mp4'), guard, 0.0, 1.0)
    for kind, data in (('gif', made.path.read_bytes()), ('webp', make(busy(videos / 'move.mp4'), guard, 0.0, 1.0,
                                                                      kind=logic.WEBP).path.read_bytes())):
        cut = videos / f'cut.{kind}'
        cut.write_bytes(data[:len(data) // 2])
        with pytest.raises(ValueError):
            readback.read(cut)
    (videos / 'not.gif').write_bytes(b'hello there, this is no picture at all')
    with pytest.raises(ValueError):
        readback.read(videos / 'not.gif')


@pytest.fixture
def cut_off(tmp_path):
    """An uneven frame rate, and only the first part of the file: the rest of its pictures cannot be read."""
    whole, cut = tmp_path / 'whole.mp4', tmp_path / 'cut.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=30:d=10', '-vf', "select='not(mod(n\\,5)*mod(n\\,3))'", '-fps_mode',
           'vfr', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', whole)
    data = whole.read_bytes()
    cut.write_bytes(data[:int(len(data) * 0.45)])
    return media.read(cut)


@pytest.mark.parametrize('kind', [logic.GIF, logic.WEBP])
def test_past_the_damage_the_page_says_it_is_damaged(cut_off, guard, kind):
    with pytest.raises(MultitoolError) as failed:
        make(cut_off, guard, 6.0, 8.0, kind=kind)
    said = str(failed.value)
    assert said.startswith('Damaged at') and 'NAL' not in said
    assert not files_in(guard.root)


def test_ffmpegs_own_words_never_reach_the_page(videos, guard, monkeypatch):
    clip = media.read(make_clip(videos / 'a.mp4', seconds=3))
    def refused(*_args, **_more):
        raise ProcessFailed('Invalid NAL unit size (47 > 44).')
    monkeypatch.setattr(animate, 'run', refused)
    with pytest.raises(ConversionError) as failed:
        make(clip, guard, kind=logic.WEBP)
    assert str(failed.value) == texts.CANNOT_MAKE
