"""What becomes of real clips: copied pictures are the originals', converted ones are right, and sound stays in step."""
from __future__ import annotations

import pytest

from conftest import ffmpeg, snapshot
from core import media, proc
from core.errors import Cancelled, ConversionError
from core.jobs import CancelToken
from tools.join import plan, texts, work

from .helpers import beeps, flashes, flashing, holes, joined, pictures

HEVC = ('-c:v', 'libx265', '-preset', 'ultrafast', '-x265-params', 'log-level=error', '-tag:v', 'hvc1')
KINDS = {'mp4': {}, 'mkv': {}, 'ts': {}, 'mov': {'heard': ('-c:a', 'pcm_s16le')}, 'hevc.mp4': {'picture': HEVC},
         'webm': {'picture': ('-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8'), 'heard': ('-c:a', 'libopus')}}


def hdr(transfer: str):
    return {'pixels': 'yuv420p10le', 'picture': HEVC,
            'colours': f',format=yuv420p10le,setparams=color_primaries=bt2020:color_trc={transfer}:colorspace=bt2020nc:range=tv'}


def in_step(path, lengths, tolerance=0.012, silent=()):
    """Every flash is where its clip puts it, and every beep is with its flash."""
    wanted, heard, begin = [], [], 0.0
    for number, length in enumerate(lengths):
        marks = [begin + second for second in range(int(length + 0.95))]
        wanted += marks
        heard += [] if number in silent else marks
        begin += length
    seen, sounds = flashes(path), beeps(path) if len(silent) < len(lengths) else []
    assert len(seen) == len(wanted) and len(sounds) == len(heard)
    first = media.read(path).video.start            # Matroska and WebM cannot store sound from before the start
    assert max(abs(a - b - first) for a, b in zip(seen[1:], wanted[1:])) < tolerance and seen[0] < tolerance
    assert max((abs(a - b - first) for a, b in zip(sounds, heard)), default=0) < 0.024 + tolerance


# ----- copied -----

@pytest.mark.parametrize('kind', KINDS)
def test_clips_that_match_are_copied_picture_for_picture(kind, tmp_path, guard):
    first = flashing(tmp_path / f"it's 1.{kind}", 1.5, **KINDS[kind])
    second = flashing(tmp_path / f'más 2.{kind}', 2.4, ground='navy', **KINDS[kind])
    before = snapshot(tmp_path)
    _, made = joined([first, second, first], guard, how=plan.COPY)
    assert pictures(made.path) == pictures(first) + pictures(second) + pictures(first)
    in_step(made.path, [1.5, 2.4, 1.5])
    assert {name: value for name, value in snapshot(tmp_path).items() if name in before} == before


def test_many_copied_clips_do_not_drift(tmp_path, guard):
    clips = [flashing(tmp_path / f'{name}.mp4', seconds) for name, seconds in (('a', 2.5), ('b', 1.4))]
    _, made = joined(clips * 20, guard, how=plan.COPY)
    in_step(made.path, [2.5, 1.4] * 20)


@pytest.mark.parametrize('kind, sound', (('mp4', 'aac'), ('mkv', 'aac'), ('ts', 'aac'), ('mts', 'ac3')))
def test_copied_sound_is_whole_and_in_step_for_every_player(kind, sound, tmp_path, guard):
    """By the stored times, and for a player that only plays piece after piece. At most one piece is missing where two clips meet."""
    clip = flashing(tmp_path / f'beeps.{kind}', 2, heard=('-c:a', sound))
    assert plan.look(clip).seconds == pytest.approx(2, abs=0.001)
    _, made = joined([clip] * 6, guard, how=plan.COPY)
    for by_time in (True, False):
        assert beeps(made.path, by_time=by_time) == pytest.approx(range(12), abs=0.045), by_time
    tone = flashing(tmp_path / f'tone.{kind}', 2, heard=('-c:a', sound), steady=True)
    _, made = joined([tone] * 6, guard, how=plan.COPY)
    assert max(holes(made.path), default=0) < 0.034                    # AC-3 stores 32 ms in a piece, AAC 21


@pytest.mark.parametrize('kind, sound', (('webm', 'libopus'), ('mkv', 'aac'), ('mkv', 'libmp3lame')))
def test_times_in_whole_milliseconds_do_not_add_up(kind, sound, tmp_path, guard):
    """Matroska and WebM round every time, and Opus marks a part of its last piece as not to be played."""
    options = {**KINDS[kind], 'heard': ('-c:a', sound)}
    clip = flashing(tmp_path / f'a.{kind}', 1.4, heard_for=1.42, **options)
    _, made = joined([clip] * 40, guard, how=plan.COPY)
    seen = flashes(made.path)
    for by_time in (True, False):
        heard = beeps(made.path, by_time=by_time)
        assert len(heard) == len(seen) == 80 and max(abs(a - b) for a, b in zip(heard, seen)) < 0.04


def test_vorbis_sound_is_made_anew(tmp_path, guard):
    clip = flashing(tmp_path / 'a.mkv', 1.4, heard_for=1.42, heard=('-c:a', 'libvorbis'))
    decision, made = joined([clip] * 20, guard, how=plan.SOUND)
    assert texts.WHY_VORBIS in decision.why
    assert beeps(made.path, by_time=False) == pytest.approx(flashes(made.path), abs=0.04)


@pytest.mark.parametrize('kind', ('mp4', 'ts'))
@pytest.mark.parametrize('short', (0.04, 0.25))
def test_sound_that_ends_before_the_picture_does_not_drift(kind, short, tmp_path, guard):
    clip = flashing(tmp_path / f'short.{kind}', 2, heard_for=2 - short)
    decision, made = joined([clip] * 6, guard, how=plan.SOUND)
    assert decision.why == texts.SOUND_ANEW.format(why=texts.WHY_SHORT)
    assert pictures(made.path) == pictures(clip) * 6
    for by_time in (True, False):
        assert beeps(made.path, by_time=by_time) == pytest.approx(range(12), abs=0.045), by_time


def test_every_sound_track_is_copied(tmp_path, guard):
    clips = [flashing(tmp_path / f'{name}.mkv', 1.5, tracks=2, extra=('-metadata:s:a:1', 'language=spa')) for name in 'ab']
    _, made = joined(clips, guard, how=plan.COPY)
    assert [track.language for track in media.read(made.path).audio] == ['', 'spa']
    assert beeps(made.path, 1) == pytest.approx([0, 1, 1.5, 2.5], abs=0.05)


def test_phone_clips_turned_and_with_an_uneven_rate(tmp_path, guard):
    whole = flashing(tmp_path / 'whole.mp4', 2.4)
    clips = []
    for name in 'ab':
        ffmpeg('-display_rotation', '-90', '-i', whole, '-c', 'copy', '-bsf:v', 'setts=pts=PTS+mod(N\\,3)*30:dts=DTS', tmp_path / f'{name}.mp4')
        clips.append(tmp_path / f'{name}.mp4')
    assert media.read(clips[0]).video.rotation == 90
    _, made = joined(clips, guard, how=plan.COPY)
    video = media.read(made.path).video
    assert video.rotation == 90 and (video.width, video.height) == (180, 320)
    assert pictures(made.path) == pictures(clips[0]) * 2


def test_clips_without_sound(tmp_path, guard):
    clips = [flashing(tmp_path / f'{name}.mp4', 1.5, sound=False) for name in 'ab']
    _, made = joined(clips, guard, how=plan.COPY)
    assert not media.read(made.path).audio
    in_step(made.path, [1.5, 1.5], silent=(0, 1))


def test_only_the_sound_differs(tmp_path, guard):
    """The pictures stay the originals', the sound is made anew: other rates, one channel, none at all."""
    clips = [flashing(tmp_path / 'a.mp4', 1.5), flashing(tmp_path / 'b.mp4', 2.4, sound=False),
             flashing(tmp_path / 'c.mp4', 1.5, rate=44100, channels=1)]
    decision, made = joined(clips * 4, guard, how=plan.SOUND)
    assert decision.changes[:3] == ('', texts.SILENT, '')
    assert pictures(made.path) == [one for clip in clips * 4 for one in pictures(clip)]
    in_step(made.path, [1.5, 2.4, 1.5] * 4, silent=range(1, 12, 3))


def test_a_copy_that_is_no_copy_is_not_saved(tmp_path, guard, monkeypatch):
    clips = [flashing(tmp_path / f'{name}.mp4', 1.5) for name in 'ab']
    monkeypatch.setattr(work._Job, '_list', lambda self, name, entries, real=work._Job._list: real(self, name, entries[:1]))
    with pytest.raises(work.NotTheSame):
        joined(clips, guard)
    assert not list(guard.root.rglob('*.mp4'))


# ----- converted -----

def test_everything_differs(tmp_path, guard):
    """Sizes, directions, frame rates, rates and channels of the sound, no sound, another kind of file: one long video in step."""
    clips = [flashing(tmp_path / 'a.mp4', 2.5), flashing(tmp_path / 'b.mov', 1.4, size='180x320', fps='25', rate=44100, channels=1),
             flashing(tmp_path / 'c.mkv', 2.5, size='640x360', fps='24000/1001'), flashing(tmp_path / 'd.mp4', 1.4, sound=False),
             flashing(tmp_path / 'e.webm', 1.4, fps='60', **KINDS['webm'])]
    before = snapshot(tmp_path)
    decision, made = joined(clips * 4, guard, how=plan.CONVERT)
    clip = media.read(made.path)
    assert (clip.video.width, clip.video.height, clip.video.fps, clip.video.codec) == (640, 360, 60, 'h264') and not clip.video.variable
    assert abs(clip.video.seconds - clip.audio[0].seconds) < 0.03
    lengths = [plan.look(path).seconds for path in clips] * 4
    in_step(made.path, lengths, 0.03, silent=range(3, 20, 5))
    assert decision.changes[1] == ', '.join((texts.ENLARGED, texts.BLACK_SIDES, texts.NEW_RATE.format(before='25', after='60')))
    assert {name: value for name, value in snapshot(tmp_path).items() if name in before} == before


def _colour(path, at: float, spot=(0.5, 0.5)):
    raw = proc.run([proc.exe('ffmpeg'), '-v', 'error', '-ss', at, '-i', path, '-frames:v', 1, '-vf', 'format=rgb24', '-f', 'rawvideo', '-'],
                   text=False).stdout
    video = media.read(path).video
    place = (int(spot[1] * video.height) * video.width + int(spot[0] * video.width)) * 3
    return tuple(raw[place:place + 3])


def test_an_upright_clip_gets_black_sides_and_true_colours(tmp_path, guard):
    """A turned phone clip keeps its shape; small clips count their colours in another way (bt601) and keep them."""
    ffmpeg('-f', 'lavfi', '-i', 'color=red:s=320x180:r=30:d=1.5', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', tmp_path / 'lying.mp4')
    ffmpeg('-display_rotation', '-90', '-i', tmp_path / 'lying.mp4', '-c', 'copy', tmp_path / 'b.mp4')
    first = flashing(tmp_path / 'a.mp4', 2, size='1280x720')
    _, made = joined([first, tmp_path / 'b.mp4'], guard, how=plan.CONVERT)
    middle, side = _colour(made.path, 2.8), _colour(made.path, 2.8, (0.1, 0.5))
    assert middle[0] > 245 and max(middle[1:]) < 12 and max(side) < 4


def test_hdr_with_normal_becomes_normal(tmp_path, guard):
    clips = [flashing(tmp_path / 'a.mp4', 1.4, ground='gray', **hdr('smpte2084')), flashing(tmp_path / 'b.mp4', 1.4)]
    decision, made = joined(clips, guard, how=plan.CONVERT)
    video = media.read(made.path).video
    assert not video.hdr and video.codec == 'h264' and video.bits == 8
    assert texts.NORMAL_COLOURS in decision.changes[0] and texts.NORMAL_COLOURS not in decision.changes[1]
    in_step(made.path, [1.4, 1.4], 0.03)


@pytest.mark.parametrize('transfer, kind', (('smpte2084', 'pq'), ('arib-std-b67', 'hlg')))
def test_hdr_stays_when_all_clips_have_it(transfer, kind, tmp_path, guard):
    screen = ('-x265-params', 'log-level=error:master-display=G(13250,34500)B(7500,3000)R(34000,16000)WP(15635,16450)L(10000000,1)')
    clips = [flashing(tmp_path / 'a.mp4', 1.4, **hdr(transfer), extra=screen), flashing(tmp_path / 'b.mp4', 1.4, size='640x360', **hdr(transfer))]
    _, made = joined(clips, guard, how=plan.CONVERT)
    video = media.read(made.path).video
    assert (video.hdr, video.codec, video.bits) == (kind, 'hevc', 10)
    in_step(made.path, [1.4, 1.4], 0.03)


def test_several_sound_tracks(tmp_path, guard):
    two = [flashing(tmp_path / 'a.mkv', 1.4, tracks=2, extra=('-metadata:s:a:1', 'language=spa')),
           flashing(tmp_path / 'b.mkv', 1.4, tracks=2, size='640x360', extra=('-metadata:s:a:1', 'language=spa'))]
    decision, made = joined(two, guard, how=plan.CONVERT)
    assert [track.language for track in media.read(made.path).audio] == ['', 'spa'] and not decision.notes
    decision, made = joined([two[0], flashing(tmp_path / 'c.mp4', 1.4)], guard)
    assert len(media.read(made.path).audio) == 1 and decision.notes == (texts.ONE_SOUND,)


def test_surround_sound_stays_when_all_have_it(tmp_path, guard):
    clips = [flashing(tmp_path / f'{size}.mp4', 1.4, channels=6, size=size) for size in ('320x180', '640x360')]
    _, made = joined(clips, guard, how=plan.CONVERT)
    assert media.read(made.path).audio[0].channels == 6


def test_sound_that_goes_on_after_the_picture_is_heard(tmp_path, guard):
    longer = tmp_path / 'longer.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'color=gray:s=320x180:r=30:d=1', '-f', 'lavfi', '-i',
           "aevalsrc='0.5*sin(2*PI*1000*t)*gt(t,1.5)*lt(t,1.6)':s=48000:d=2", '-c:v', 'libx264', '-pix_fmt', 'yuv420p', longer)
    _, made = joined([longer, flashing(tmp_path / 'b.mp4', 1.4, size='640x360')], guard)
    assert beeps(made.path) == pytest.approx([1.5, 2, 3], abs=0.03) and flashes(made.path) == pytest.approx([2, 3], abs=0.05)


# ----- what goes wrong -----

def test_a_clip_that_breaks_off_is_named(tmp_path, guard):
    good, bad = flashing(tmp_path / 'good.mp4', 1.4, size='640x360'), flashing(tmp_path / 'bad.mkv', 8)
    looks = [plan.look(good), None]
    data = bytearray(bad.read_bytes())
    data[len(data) // 3:] = bytes(len(data) - len(data) // 3)
    bad.write_bytes(data)
    looks[1] = plan.look(bad)
    with pytest.raises((work.ClipProblem, Exception)) as problem:
        work.join(looks, plan.decide(looks), guard, 'Joined', 'All')
    assert isinstance(problem.value, plan.ClipProblem) and problem.value.number == 1
    assert not list(guard.root.rglob('*.mp4'))


def test_a_clip_that_is_gone_is_named(tmp_path, guard):
    clips = [flashing(tmp_path / f'{name}.mp4', 1.2) for name in 'ab']
    looks = [plan.look(path) for path in clips]
    clips[1].unlink()
    with pytest.raises(plan.ClipProblem, match='gone') as problem:
        work.join(looks, plan.decide(looks), guard, 'Joined', 'All')
    assert problem.value.number == 1


def test_stopping_leaves_nothing(tmp_path, guard):
    clips = [flashing(tmp_path / 'a.mp4', 1.4), flashing(tmp_path / 'b.mp4', 1.4, size='640x360')]
    token = CancelToken()
    with pytest.raises(Cancelled):
        joined(clips, guard, cancel=token, progress=lambda percent, left: percent > 20 and token.cancel())
    assert not [path for path in guard.root.rglob('*') if path.suffix in ('.mp4', '.pcm', '.txt')]


def test_one_clip_is_not_enough(tmp_path, guard):
    with pytest.raises(ConversionError, match='two'):
        joined([flashing(tmp_path / 'a.mp4', 1.2)], guard)
