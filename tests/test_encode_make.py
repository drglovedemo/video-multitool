"""core.encode.make with real clips: what comes out is looked at, not only the command."""
import errno
import json
import os
import sys
import threading
import time
from dataclasses import replace

import pytest

from conftest import ffmpeg, make_clip, snapshot
from core import media, proc
from core.encode import CannotFit, Damaged, Settings, check, damage, engine, make, make_parts, plan, presets, run, texts, tracks
from core.encode.cut import cut_lossless
from core.encode.engine import GRAPHICS, Engine
from core.errors import Cancelled, ConversionError, FileProblem, MultitoolError, ProcessFailed
from tests.encode_help import first_loud, loud, pictures, raw, seconds_of, spoil

FAST = ('-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p')


def noisy(path, *, seconds=3, size='320x180', fps=30, extra=(), codec=FAST, sound=True):
    """A clip that needs many bits, unlike plain colours."""
    ffmpeg('-f', 'lavfi', '-i', f'testsrc2=s={size}:r={fps}:d={seconds},noise=alls=20:allf=t', *(
        ['-f', 'lavfi', '-i', f'sine=440:r=48000:d={seconds}', '-c:a', 'aac'] if sound else []), *codec, *extra, path)
    return path


def convert(path, settings, guard, **more):
    return make(media.read(path), settings, guard, 'Convert', 'made', **more)


def stream(path) -> dict:
    return media.probe(path)['streams'][0]


def left_behind(guard) -> list:
    return [path.name for path in guard.root.rglob('*') if path.is_file() or path.name.startswith('.')] if guard.root.exists() else []


def test_the_phone_preset_from_a_big_fast_upright_clip(tmp_path, guard):
    source = make_clip(tmp_path / 'My day.mov', seconds=2, size=(1200, 2000), fps=50)
    before = snapshot(tmp_path)
    progress, notices = [], []
    made = convert(source, presets.PHONE, guard, progress=lambda *step: progress.append(step), notice=notices.append)
    clip, facts = media.read(made.path), stream(made.path)
    assert made.path == guard.root / 'Convert' / 'made.mp4' and made.size == clip.size
    assert (clip.video.width, clip.video.height, clip.video.fps) == (1080, 1800, 25)
    assert (facts['profile'], facts['level'], facts['pix_fmt'], facts['color_range']) == ('High', 40, 'yuv420p', 'tv')
    assert facts['color_space'] == facts['color_transfer'] == facts['color_primaries'] == 'bt709'
    assert (clip.sound.codec, clip.sound.channels, clip.sound.rate) == ('aac', 2, 48000)
    assert seconds_of(made.path) == [0] * 25 + [1] * 25
    data = made.path.read_bytes()
    assert data.index(b'moov') < data.index(b'mdat')            # starts playing before all of it has arrived
    assert [step[0] for step in progress] == sorted(step[0] for step in progress) and progress[-1] == (100, 0)
    assert made.notes == tuple(notices) == ()
    assert {name: value for name, value in snapshot(tmp_path).items() if name in before} == before       # the source is untouched


def test_the_tv_preset_keeps_sixty_pictures(tmp_path, guard):
    source = tmp_path / 'game.mkv'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=2560x1440:r=60:d=0.5', '-f', 'lavfi', '-i', 'anoisesrc=d=0.5:r=44100', '-map', 0, '-map', 1,
           '-map', 1, '-ac', 6, '-c:a', 'ac3', *FAST, source)
    made = convert(source, presets.TV, guard)
    clip, facts = media.read(made.path), stream(made.path)
    assert (clip.video.width, clip.video.height, clip.video.fps, clip.video.bits) == (1920, 1080, 60, 8)
    assert facts['profile'] == 'High' and facts['level'] <= 42 and facts['pix_fmt'] == 'yuv420p'
    assert [(track.codec, track.channels, track.rate) for track in clip.audio] == [('aac', 2, 48000)]
    assert made.notes == (texts.SOUND_TRACKS_LEFT.format(count=1),)


@pytest.mark.parametrize('settings', [Settings(codec='hevc'), Settings(format='mkv', codec='av1'),
                                      Settings(format='webm', codec='vp9'), Settings(format='mov')],
                         ids=lambda settings: f'{settings.format}-{settings.codec}')
def test_every_format_keeps_picture_and_sound_together(settings, tmp_path, guard):
    source = tmp_path / 'clip.mkv'                  # sound only during the second second
    make_clip(tmp_path / 'silent.mkv', seconds=3, sound=False)
    ffmpeg('-i', tmp_path / 'silent.mkv', '-f', 'lavfi', '-i', "aevalsrc='if(between(t,1,2),sin(2*PI*440*t)/2,0)':d=3:s=48000", '-c:v',
           'copy', '-c:a', 'flac', source)
    made = convert(source, settings, guard)
    clip = media.read(made.path)
    assert clip.video.codec == settings.codec and clip.sound.codec == ('opus' if settings.format == 'webm' else 'aac')
    assert seconds_of(made.path) == [0] * 10 + [1] * 10 + [2] * 10
    assert first_loud(made.path) - clip.video.start == pytest.approx(1, abs=0.03)
    if settings.codec == 'hevc':
        assert stream(made.path)['codec_tag_string'] == 'hvc1'


@pytest.mark.parametrize('settings', [Settings(), Settings(codec='hevc'), Settings(format='webm', codec='vp9'),
                                      Settings(format='mkv', codec='av1')], ids=lambda settings: settings.codec)
def test_fitting_under_a_size(settings, tmp_path, guard):
    source, limit = noisy(tmp_path / 'clip.mp4', seconds=2, size='256x144'), 60_000
    assert source.stat().st_size > 5 * limit
    progress = []
    made = convert(source, replace(settings, fit_bytes=limit, sound_kbps=64), guard, progress=lambda *step: progress.append(step[0]))
    assert limit * 0.5 < made.size == made.path.stat().st_size <= limit
    assert media.read(made.path).seconds == pytest.approx(2, abs=0.1) and progress == sorted(progress)


def test_a_first_try_that_is_too_big_is_made_again(tmp_path, guard, monkeypatch):
    source, limit = noisy(tmp_path / 'clip.mp4', seconds=2, sound=False), 60_000
    monkeypatch.setattr('core.encode.fit._SAFETY', 1.5)             # aims far too high
    progress = []
    made = convert(source, presets.smaller(limit / 1e6), guard, progress=lambda *step: progress.append(step[0]))
    assert made.size <= limit and progress == sorted(progress)
    monkeypatch.setattr('core.encode.fit.corrected', lambda kbps, *_: kbps)
    with pytest.raises(ConversionError, match='more than'):         # and if that fails too, nothing is published
        convert(source, presets.smaller(limit / 1e6), guard)
    assert [path.name for path in (guard.root / 'Convert').iterdir()] == ['made.mp4']


def test_what_already_fits_is_copied_and_what_cannot_fit_is_refused(tmp_path, guard):
    source = noisy(tmp_path / 'clip.mov')
    made = convert(source, presets.discord(), guard)
    assert made.notes == (texts.ALREADY_FITS.format(limit='19 MB'),) and made.path.suffix == '.mp4'
    assert media.stream_hashes(made.path) == media.stream_hashes(source)
    with pytest.raises(CannotFit) as stop:
        convert(source, presets.smaller(0.015), guard)
    assert 15_000 < stop.value.smallest < source.stat().st_size and isinstance(stop.value, MultitoolError)


def test_an_exact_cut_begins_and_ends_on_the_marked_pictures(tmp_path, guard):
    source = tmp_path / 'clip.mp4'                  # key frames only every 4 s; a beep from 2.5 to 3 s
    make_clip(tmp_path / 'silent.mp4', seconds=4, sound=False, key_every=4)
    ffmpeg('-i', tmp_path / 'silent.mp4', '-f', 'lavfi', '-i', "aevalsrc='if(between(t,2.5,3),sin(2*PI*440*t)/2,0)':d=4:s=48000", '-c:v',
           'copy', '-c:a', 'aac', source)
    for container in ('mp4', 'ts'):
        path = tmp_path / f'clip.{container}'
        if container == 'ts':
            ffmpeg('-i', source, '-c', 'copy', '-output_ts_offset', 50, path)
        clip = media.read(path)
        offset = clip.video.start
        made = make(clip, Settings(start=1.8 + offset, end=3.3 + offset), guard, 'Trim', 'part')
        assert seconds_of(made.path) == [1] * 2 + [2] * 10 + [3] * 3, container
        assert made.seconds == pytest.approx(1.5, abs=0.03) and not made.notes
        assert first_loud(made.path) == pytest.approx(0.7, abs=0.03), container
        assert loud(made.path).count(True) == pytest.approx(50, abs=5)


def test_hdr_gets_normal_brightness_and_colours(tmp_path, guard):
    # White paper (203 nits), middle grey (26 nits) and BT.2020's red at 203 nits, as PQ stores them
    for name, colour in (('white', (594, 512, 512)), ('grey', (393, 512, 512))):
        y, u, v = colour
        ffmpeg('-f', 'lavfi', '-i', 'color=black:s=160x90:r=10:d=0.3', '-vf', f'format=yuv420p10le,geq=lum={y}:cb={u}:cr={v},setparams='
               'color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc:range=tv', '-c:v', 'libx265', '-preset', 'ultrafast',
               '-x265-params', 'log-level=error', '-tag:v', 'hvc1', tmp_path / f'{name}.mp4')
    levels = {}
    for name in ('white', 'grey'):
        made = convert(tmp_path / f'{name}.mp4', presets.PHONE, guard)
        assert made.notes == (texts.HDR_TO_NORMAL,)
        facts = stream(made.path)
        assert facts['color_space'] == facts['color_transfer'] == facts['color_primaries'] == 'bt709' and facts['pix_fmt'] == 'yuv420p'
        red, green, blue = pictures(made.path)[0]
        assert max(red, green, blue) - min(red, green, blue) <= 4       # grey stays grey
        levels[name] = green
    assert 200 <= levels['white'] <= 235 and 95 <= levels['grey'] <= 125
    kept = convert(tmp_path / 'white.mp4', Settings(codec='hevc'), guard)
    facts = stream(kept.path)
    assert (facts['color_transfer'], facts['pix_fmt']) == ('smpte2084', 'yuv420p10le') and not kept.notes


@pytest.mark.parametrize('matrix, size', [('bt709', '1280x720'), ('smpte170m', '640x480'), (None, '1280x720'), ('rgb', '640x480')])
def test_normal_colours_stay_what_they_were(matrix, size, tmp_path, guard):
    source, colour = tmp_path / 'clip.mkv', (200, 60, 30)
    if matrix == 'rgb':
        ffmpeg('-f', 'lavfi', '-i', f'color=0xC83C1E:s={size}:r=10:d=0.5,format=bgr0', '-c:v', 'ffv1', source)
    else:
        form = 'bt601' if matrix == 'smpte170m' else 'bt709'
        tags = f'colorspace={matrix}:color_primaries={matrix}:color_trc={matrix}' if matrix else \
            'colorspace=unknown:color_primaries=unknown:color_trc=unknown'
        ffmpeg('-f', 'lavfi', '-i', f'color=0xC83C1E:s={size}:r=10:d=0.5,format=rgb24', '-vf',
               f'scale=out_color_matrix={form}:out_range=pc,format=yuv420p,setparams={tags}:range=pc', '-c:v', 'libx264', source)
    made = convert(source, replace(presets.PHONE, box=(640, 480)), guard)
    facts = stream(made.path)
    wanted = {'rgb': 'bt709', None: 'bt709'}.get(matrix, matrix)
    assert (facts['color_space'], facts['color_range']) == (wanted, 'tv')
    shown = raw(made.path, '-frames:v', 1, '-vf', 'scale=1:1:in_color_matrix=' + ('bt601' if wanted == 'smpte170m' else 'bt709'),
                '-pix_fmt', 'rgb24', '-f', 'rawvideo')
    assert all(abs(a - b) <= 6 for a, b in zip(shown, colour)), tuple(shown)


def test_turned_wide_odd_and_interlaced_pictures(tmp_path, guard):
    flat = tmp_path / 'flat.mp4'                    # left half red, right half blue
    ffmpeg('-f', 'lavfi', '-i', 'color=red:s=160x120:r=10:d=0.5', '-f', 'lavfi', '-i', 'color=blue:s=160x120:r=10:d=0.5',
           '-filter_complex', 'hstack', *FAST, flat)
    ffmpeg('-display_rotation', -90, '-i', flat, '-c', 'copy', tmp_path / 'phone.mp4')
    made = convert(tmp_path / 'phone.mp4', presets.CUSTOM, guard)
    video = media.read(made.path).video
    assert (video.width, video.height, video.rotation) == (120, 320, 0)
    top = raw(made.path, '-frames:v', 1, '-vf', 'crop=iw:20:0:0,scale=1:1:flags=area', '-pix_fmt', 'rgb24', '-f', 'rawvideo')
    assert top[0] > 200 and top[2] < 60             # turned clockwise: the left side is on top

    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=720x576:r=50:d=1', '-vf', 'interlace,setsar=64/45', *FAST, '-flags', '+ildct+ilme',
           tmp_path / 'tv.mkv')
    made = convert(tmp_path / 'tv.mkv', presets.PHONE, guard)
    video = media.read(made.path).video
    assert (video.width, video.height, video.square, video.interlaced, video.fps) == (1024, 576, True, False, 25)

    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=161x91:r=10:d=0.5', '-c:v', 'ffv1', tmp_path / 'odd.mkv')
    video = media.read(convert(tmp_path / 'odd.mkv', presets.CUSTOM, guard).path).video
    assert (video.width, video.height) == (160, 90)


def test_a_varying_frame_rate_keeps_its_time(tmp_path, guard):
    source = tmp_path / 'screen.mp4'
    make_clip(tmp_path / 'even.mp4', seconds=4, fps=30)
    ffmpeg('-i', tmp_path / 'even.mp4', '-vf', "select='if(lt(t,2),1,not(mod(n,5)))'", '-fps_mode', 'vfr', *FAST, '-c:a', 'copy', source)
    assert media.read(source).video.variable
    made = convert(source, replace(presets.PHONE, stay=''), guard)
    video = media.read(made.path).video
    assert video.fps == 30 and not video.variable
    assert seconds_of(made.path)[::15] == [0, 0, 1, 1, 2, 2, 3, 3]


def test_titles_chapters_subtitles_and_places(tmp_path, guard):
    words, marks = tmp_path / 'words.srt', tmp_path / 'marks.txt'
    words.write_text('1\n00:00:00,500 --> 00:00:01,500\nHello\n', 'utf-8')
    marks.write_text(';FFMETADATA1\ntitle=A name\nlocation=+10.0000-020.0000/\n[CHAPTER]\nTIMEBASE=1/1\nSTART=0\nEND=1\ntitle=One\n'
                     '[CHAPTER]\nTIMEBASE=1/1\nSTART=1\nEND=2\ntitle=Two\n', 'utf-8')
    ffmpeg('-i', make_clip(tmp_path / 'clip.mkv'), '-i', words, '-i', marks, '-map', 0, '-map', 0, '-map', 1, '-map_metadata', 2, '-c', 'copy',
           '-metadata:s:a:0', 'language=spa', tmp_path / 'full.mkv')
    source = media.read(tmp_path / 'full.mkv')
    assert source.tags.get('LOCATION') or source.tags.get('location')
    for settings, codec, tracks in ((presets.CUSTOM, 'mov_text', 2), (Settings(format='mkv'), 'subrip', 2),
                                    (Settings(format='webm', codec='vp9'), 'webvtt', 2), (presets.PHONE, 'mov_text', 1)):
        made = convert(source.path, settings, guard)
        clip = media.read(made.path)
        assert {key.lower(): value for key, value in clip.tags.items()}['title'] == 'A name' and clip.chapters == 2
        assert [track.codec for track in clip.subtitles] == [codec] and len(clip.audio) == tracks
        assert clip.audio[0].language == 'spa' and '+10.0000' not in json.dumps(clip.info)
        assert 'Hello' in raw(made.path, '-map', '0:s:0', '-f', 'srt').decode()


@pytest.mark.parametrize('suffix, name, format_', [('.mp4', 'location', 'mkv'), ('.mkv', 'com.apple.quicktime.location.ISO6709', 'mp4')])
def test_no_new_file_says_where_the_video_was_taken(suffix, name, format_, tmp_path, guard):
    source = tmp_path / f'home{suffix}'
    ffmpeg('-i', make_clip(tmp_path / 'clip.mkv', seconds=2), '-c', 'copy', '-metadata', f'{name}=+10.0000-020.0000/', '-metadata', 'title=A name', source)
    clip = media.read(source)
    assert '+10.0000' in json.dumps(clip.info) and tracks.has_place(clip)
    made = [convert(source, Settings(format=format_), guard), convert(source, replace(presets.AS_IT_IS, format=format_), guard),
            convert(source, Settings(start=0.5, end=1.5), guard), cut_lossless(clip, 0.0, 1.0, guard, 'Trim', 'part')]
    for result in made:
        assert texts.PLACE_LEFT in result.notes and '+10.0000' not in json.dumps(media.read(result.path).info)
        assert b'+10.0000' not in result.path.read_bytes()
        assert {key.lower(): value for key, value in media.read(result.path).tags.items()}['title'] == 'A name'
    assert texts.PLACE_LEFT not in convert(tmp_path / 'clip.mkv', Settings(), guard).notes


@pytest.mark.parametrize('suffix', ['.mp4', '.mkv'])
def test_a_source_cut_off_halfway_is_refused_with_the_place(suffix, tmp_path, guard):
    whole = noisy(tmp_path / f'whole{suffix}', seconds=4, extra=['-movflags', '+faststart'] if suffix == '.mp4' else [])
    broken = tmp_path / f'broken{suffix}'
    broken.write_bytes(whole.read_bytes()[:int(whole.stat().st_size * 0.6)])
    with pytest.raises(Damaged) as stop:
        convert(broken, presets.CUSTOM, guard)
    assert stop.value.at == pytest.approx(2.4, abs=0.4) and str(stop.value) == 'Damaged at 0:02. Nothing was saved.'
    assert not left_behind(guard)
    made = convert(broken, Settings(start=0.5, end=1.5), guard)         # the part before it is fine
    assert made.seconds == pytest.approx(1, abs=0.1) and not made.notes


@pytest.mark.parametrize('suffix', ['.mp4', '.mkv'])
def test_a_download_that_stopped_is_recognised_before_the_work(suffix, tmp_path, guard, monkeypatch):
    whole = tmp_path / f'whole{suffix}'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=10:d=30', '-f', 'lavfi', '-i', 'sine=440:d=30', *FAST, '-c:a', 'aac', '-movflags', '+faststart', whole)
    broken = tmp_path / f'broken{suffix}'
    broken.write_bytes(whole.read_bytes()[:int(whole.stat().st_size * 0.6)])
    assert damage.stops_at(media.read(whole)) is None
    monkeypatch.setattr(type(guard), 'workspace', lambda *_a: pytest.fail('nothing is worth starting'))
    with pytest.raises(Damaged) as stop:
        convert(broken, presets.CUSTOM, guard)
    assert stop.value.at == pytest.approx(18, abs=1) and not left_behind(guard)
    monkeypatch.undo()
    for settings in (Settings(end=int(stop.value.at)), replace(presets.AS_IT_IS, end=int(stop.value.at))):
        assert convert(broken, settings, guard).seconds == pytest.approx(int(stop.value.at), abs=0.3)      # what is there can be saved


def test_damage_inside_a_source_is_found_and_judged(tmp_path, guard):
    whole = noisy(tmp_path / 'whole.mp4', seconds=4, sound=False)
    data, middle = whole.read_bytes(), whole.stat().st_size // 2
    hole, spot = tmp_path / 'hole.mp4', tmp_path / 'spot.mp4'
    hole.write_bytes(data[:middle] + bytes(len(data) // 4) + data[middle + len(data) // 4:])
    with pytest.raises(Damaged) as stop:
        convert(hole, presets.CUSTOM, guard)
    assert stop.value.at == pytest.approx(2, abs=0.4) and not left_behind(guard)
    spot.write_bytes(data[:middle] + bytes(200) + data[middle + 200:])
    made = convert(spot, presets.CUSTOM, guard)                         # one bad picture is worth a word, not a refusal
    assert len(made.notes) == 1 and '0:0' in made.notes[0]


def test_cancel_is_quick_and_leaves_nothing(tmp_path, guard):
    source = noisy(tmp_path / 'long.mp4', seconds=20, size='640x360', sound=False)
    token, began = proc.CancelToken(), []

    def on_progress(percent, left):
        if not began:
            began.append(time.monotonic())
            token.cancel()
    with pytest.raises(Cancelled):
        convert(source, replace(presets.CUSTOM, format='mkv', codec='av1'), guard, progress=on_progress, cancel=token)
    assert time.monotonic() - began[0] < 5 and not left_behind(guard)


class Card:
    """This computer's ffmpeg, told that it has a graphics-card encoder."""

    def __init__(self, monkeypatch, name):
        self.engine = engine()
        monkeypatch.setitem(self.engine._works, name, True)
        monkeypatch.setitem(self.engine._graphics, 'h264', name)


def test_the_processor_takes_over_when_the_graphics_card_fails(tmp_path, guard, monkeypatch):
    Card(monkeypatch, 'h264_missing')               # the encode fails right at its start
    monkeypatch.setattr('core.encode.codecs.graphics', lambda encoder, quality, strict: ['-c:v:0', encoder])
    made = convert(make_clip(tmp_path / 'clip.mp4'), replace(presets.PHONE, graphics_card=True, stay=''), guard)
    assert made.notes == (texts.GRAPHICS_FAILED,) and seconds_of(made.path) == [0] * 10 + [1] * 10


def test_a_graphics_card_is_tried_for_real_before_it_is_used(monkeypatch):
    found = Engine(proc.exe('ffmpeg'))
    assert found.has('libx264') and found.works('libx264') and not found.works('h264_missing') and 'zscale' in found.filters
    assert found.formats()['mp4'] == ('h264', 'hevc') and set(found.formats()) == {'mp4', 'mov', 'mkv', 'webm'}
    asked = []
    monkeypatch.setattr(found, 'works', lambda name: asked.append(name) or name == 'libx264')
    monkeypatch.setitem(GRAPHICS, 'h264', ('h264_first', 'libx264', 'h264_last'))
    assert found.graphics('h264') is None and found.find_graphics('h264') == 'libx264' == found.graphics('h264')
    assert asked == ['h264_first', 'libx264']
    assert engine() is engine()


def test_hdr_becomes_normal_where_the_encoder_has_too_few_bits(tmp_path, guard, monkeypatch):
    """The VP9 of some ffmpegs for the Mac makes 8 bits only."""
    ffmpeg('-f', 'lavfi', '-i', 'color=gray:s=320x180:r=10:d=0.5,format=yuv420p10le', '-vf', 'setparams=color_primaries=bt2020:'
           'color_trc=smpte2084:colorspace=bt2020nc:range=tv', '-c:v', 'libx265', '-preset', 'ultrafast', tmp_path / 'clip.mkv')
    monkeypatch.setitem(engine()._deep, 'vp9', False)
    made = convert(tmp_path / 'clip.mkv', Settings(format='webm', codec='vp9'), guard)
    fact = stream(made.path)
    assert (fact['pix_fmt'], fact['color_transfer']) == ('yuv420p', 'bt709') and texts.HDR_TO_NORMAL in made.notes


def test_no_file_name_in_the_log_and_no_picture_without_a_word(tmp_path, guard):
    source, lines = make_clip(tmp_path / 'Secret party.mp4'), []
    make(media.read(source), presets.CUSTOM, guard, 'Convert', 'Secret result', log=lines.append)
    broken = tmp_path / 'Secret broken.mp4'
    broken.write_bytes(source.read_bytes()[:3000])
    with pytest.raises(ProcessFailed) as stop:
        run(['-i', broken, tmp_path / 'Secret out.mkv'], log=lines.append)
    text = '\n'.join([*lines, str(stop.value)])
    assert len(lines) > 3 and 'Secret' not in text and str(tmp_path) not in text and tmp_path.name not in text


def test_a_source_that_vanished_is_a_file_problem(tmp_path, guard):
    clip = media.read(make_clip(tmp_path / 'clip.mp4'))
    clip.path.unlink()
    with pytest.raises(MultitoolError):
        make(clip, presets.CUSTOM, guard, 'Convert', 'made')
    assert not left_behind(guard)


def test_a_drive_that_fails_in_the_middle_is_a_file_problem(tmp_path, guard, monkeypatch):
    clip = media.read(make_clip(tmp_path / 'clip.mp4', seconds=1))

    def unplugged(*args, **options):
        raise OSError(errno.EIO, 'gone')
    monkeypatch.setattr(guard, 'finalize', unplugged)
    with pytest.raises(FileProblem):
        make(clip, presets.CUSTOM, guard, 'Convert', 'made')
    assert not left_behind(guard)


def test_no_room_no_start(tmp_path, guard, monkeypatch):
    clip = media.read(make_clip(tmp_path / 'clip.mp4'))

    def full(size):
        raise FileProblem('full')
    monkeypatch.setattr(guard, 'check_room', full)
    with pytest.raises(FileProblem):
        make(clip, presets.CUSTOM, guard, 'Convert', 'made')
    assert not left_behind(guard)


def test_the_checks_find_what_is_wrong(sources, tmp_path):
    good = sources / 'clip.mp4'
    assert check(good, seconds=2, size=(160, 90), sound=True, most_bytes=10 ** 6).video.codec == 'h264'
    for wrong in (dict(seconds=4), dict(seconds=1), dict(size=(90, 160)), dict(sound=False), dict(most_bytes=100), dict(picture_seconds=3),
                  dict(sound_seconds=3)):
        with pytest.raises(ConversionError):
            check(good, **wrong)
    data = bytearray(good.read_bytes())
    at = (data.index(b'mdat') + len(data)) // 2         # (the first piece can be x264's own words, which nobody misses)
    data[at:at + 400] = bytes(400)
    broken = tmp_path / 'broken.mp4'
    broken.write_bytes(data)
    with pytest.raises(ConversionError):
        check(broken)


def test_two_at_once_get_two_names(tmp_path, guard):
    clip, done = media.read(make_clip(tmp_path / 'clip.mp4')), []
    threads = [threading.Thread(target=lambda: done.append(make(clip, presets.PHONE, guard, 'Convert', 'same').path.name)) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(done) == ['same (1).mp4', 'same.mp4']


def test_more_filters_see_the_picture_as_it_is_shown(tmp_path, guard):
    source = tmp_path / 'phone.mp4'                 # stored lying down, shown upright: red on top, blue below
    ffmpeg('-f', 'lavfi', '-i', 'color=red:s=160x120:r=10:d=0.5', '-f', 'lavfi', '-i', 'color=blue:s=160x120:r=10:d=0.5',
           '-f', 'lavfi', '-i', 'sine=d=0.5', '-filter_complex', 'hstack', *FAST, '-c:a', 'aac', tmp_path / 'flat.mp4')
    ffmpeg('-display_rotation', -90, '-i', tmp_path / 'flat.mp4', '-c', 'copy', source)
    lower_half = Settings(filters=('crop=120:160:0:160',), filtered_size=(120, 160), sound='copy')
    made = convert(source, lower_half, guard)
    video = media.read(made.path).video
    assert (video.width, video.height) == (120, 160)
    red, green, blue = pictures(made.path)[0]
    assert blue > 200 and red < 60
    assert media.stream_hashes(made.path)[1] == media.stream_hashes(source)[1]          # the sound as it was
    quiet = media.read(convert(source, replace(lower_half, sound='none'), guard).path)
    assert not quiet.audio


def test_the_work_goes_behind_other_programs():
    ask = ('import ctypes; k = ctypes.windll.kernel32; k.GetCurrentProcess.restype = ctypes.c_void_p; '
           'print(k.GetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess())))') if os.name == 'nt' else \
        'import os, time; time.sleep(0.5); print(os.getpriority(os.PRIO_PROCESS, 0))'
    said = []
    proc.stream([sys.executable, '-c', ask], on_stdout=said.append, gentle=True)
    assert said == ['16384' if os.name == 'nt' else '10']


@pytest.mark.alone
@pytest.mark.parametrize('codec', ['h264', 'hevc'])
def test_a_real_graphics_card_makes_the_same_video(tmp_path, guard, codec):
    if engine().find_graphics(codec) is None:
        pytest.skip(f'no graphics card here that makes {codec}')
    settings = replace(presets.CUSTOM, format='mp4', codec=codec, graphics_card=True)
    source = make_clip(tmp_path / 'clip.mp4')
    assert plan(media.read(source), settings, engine()).encoder == engine().graphics(codec)
    made = convert(source, settings, guard)
    assert texts.GRAPHICS_FAILED not in made.notes and seconds_of(made.path) == [0] * 10 + [1] * 10


@pytest.mark.parametrize('kind', ['v', 'a'])
def test_damage_after_the_wanted_part_does_not_count(kind, tmp_path, guard):
    """What is read goes on a little after the part; "Save up to" the place of the damage would never work."""
    source = spoil(noisy(tmp_path / 'clip.mp4', seconds=8, extra=('-g', 30)), kind, 4, 6)
    with pytest.raises(Damaged) as stopped:
        convert(source, Settings(), guard)
    assert stopped.value.at == pytest.approx(4.0, abs=0.05)         # not where the sound was by then
    for part in (Settings(end=4.0), Settings(start=1.0, end=3.9)):
        made = convert(source, part, guard)
        assert made.seconds == pytest.approx(part.end - (part.start or 0), abs=0.1)
    assert make_parts(media.read(source), [(0, 1), (2, 3.8)], Settings(), guard, 'Convert', 'parts').seconds == pytest.approx(2.8, abs=0.1)
    with pytest.raises(Damaged):
        convert(source, Settings(end=5.0), guard)
