"""What is saved: picture, length, sound and what else a file carries, read back with ffmpeg alone."""
from __future__ import annotations

import pytest

from conftest import ffmpeg
from core import media
from core.encode import texts as encode_texts
from core.errors import Cancelled, ConversionError, MultitoolError
from core.proc import CancelToken
from tools.adjust import logic, preview, save, texts

from . import helpers
from .helpers import corners, difference, facts, pictures, streams


def made(clip, choices, guard, name='result', **more):
    return save.save(clip, choices, guard, name, **more)


def size_of(path):
    video = media.read(path).video
    return video.width, video.height


def shown(path, at: int = 0):
    """(the picture, its size) of the result's frame ``at``."""
    return pictures(path)[at], size_of(path)


# ----- the picture -----

@pytest.mark.parametrize('turn, size, expected', [
    (90, (180, 320), ('blue', 'red', 'yellow', 'lime')),
    (180, (320, 180), ('yellow', 'blue', 'lime', 'red')),
    (270, (180, 320), ('lime', 'yellow', 'red', 'blue')),
])
def test_turning(tmp_path, guard, turn, size, expected):
    clip = helpers.quarters(tmp_path / 'clip.mp4')
    before = clip.path.read_bytes()
    result = made(clip, logic.Choices(turn=turn), guard)
    data, got = shown(result.path)
    assert got == size and corners(data, got) == expected
    assert len(streams(result.path, 'audio')) == 1 and streams(result.path, 'video')[0]['codec_name'] == 'h264'
    assert result.seconds == pytest.approx(2, abs=0.1)
    assert clip.path.read_bytes() == before


def test_a_crop_is_in_the_pixels_seen_after_turning(tmp_path, guard):
    clip = helpers.quarters(tmp_path / 'clip.mp4')
    turned = logic.turned_size(clip, 90)
    assert turned == (180, 320)
    crop = logic.Crop(0, 0, 90, 160)                    # the top left quarter of the turned picture: blue
    result = made(clip, logic.Choices(turn=90, crop=crop), guard)
    data, size = shown(result.path)
    assert size == (90, 160) and corners(data, size) == ('blue',) * 4


def test_crop_and_resize(tmp_path, guard):
    clip = helpers.quarters(tmp_path / 'clip.mp4', size=(1280, 960), seconds=1)
    crop = logic.Crop(320, 0, 640, 960)
    result = made(clip, logic.Choices(crop=crop, short_side=360), guard)
    data, size = shown(result.path)
    assert size == (360, 540) and corners(data, size) == ('red', 'lime', 'blue', 'yellow')


def test_a_resize_alone_never_makes_the_picture_bigger(tmp_path, guard):
    clip = helpers.quarters(tmp_path / 'clip.mp4', size=(640, 360), seconds=1)
    assert logic.result_size(clip, logic.Choices(short_side=720)) == (640, 360)
    assert not logic.picture_changed(clip, logic.Choices(short_side=720))
    result = made(helpers.quarters(tmp_path / 'big.mp4', size=(1280, 720), seconds=1), logic.Choices(short_side=360), guard)
    assert size_of(result.path) == (640, 360)


def test_an_odd_sized_video_stays_right(tmp_path, guard):
    clip = helpers.quarters(tmp_path / 'odd.mkv', size=(161, 91), extra=('-pix_fmt', 'yuv444p'))
    for name, choices, wanted in (('turned', logic.Choices(turn=90), (90, 160)), ('faster', logic.Choices(speed=2.0), (160, 90))):
        result = made(clip, choices, guard, name)
        assert size_of(result.path) == wanted
    data, size = shown(made(clip, logic.Choices(turn=180), guard, 'half').path)
    assert corners(data, size) == ('yellow', 'blue', 'lime', 'red')


def test_a_rotated_phone_clip(tmp_path, guard):
    flat = helpers.quarters(tmp_path / 'flat.mp4')
    ffmpeg('-display_rotation', -90, '-i', flat.path, '-c', 'copy', tmp_path / 'phone.mp4')
    clip = media.read(tmp_path / 'phone.mp4')
    assert (clip.video.width, clip.video.height) == (180, 320)
    seen = shown(tmp_path / 'phone.mp4')
    for name, choices in (('turned', logic.Choices(turn=90)), ('cut', logic.Choices(crop=logic.Crop(0, 0, 90, 160)))):
        data, size = shown(made(clip, choices, guard, name).path)
        assert media.read(guard.folder('Adjusted') / f'{name}.mp4').video.rotation == (180 if name == 'turned' else 0)
        if name == 'turned':
            assert size == (320, 180) and corners(data, size) == ('yellow', 'blue', 'lime', 'red')
        else:
            assert size == (90, 160) and corners(data, size) == (corners(*seen)[0],) * 4
    quiet = made(clip, logic.Choices(sound='mute'), guard, 'quiet')     # copied: the turn stays with it
    assert size_of(quiet.path) == (180, 320) and corners(*shown(quiet.path)) == corners(*seen)
    assert not streams(quiet.path, 'audio')


def test_wide_pixels_are_cropped_as_they_look(tmp_path, guard):
    clip = helpers.quarters(tmp_path / 'wide.mp4', size=(160, 180), extra=('-vf', 'setsar=2'))
    assert (clip.video.width, clip.video.height) == (320, 180)
    result = made(clip, logic.Choices(crop=logic.Crop(160, 0, 160, 90)), guard)
    data, size = shown(result.path)
    assert size == (160, 90) and corners(data, size) == ('lime',) * 4
    assert streams(result.path, 'video')[0]['sample_aspect_ratio'] == '1:1'


def test_hdr_that_cannot_stay_becomes_normal_and_the_preview_shows_that(tmp_path, guard):
    ffmpeg('-f', 'lavfi', '-i', 'color=black:s=160x90:r=10:d=0.5', '-vf', 'format=yuv420p10le,geq=lum=594:cb=512:cr=512,'
           'setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc:range=tv', '-c:v', 'libx264',
           '-preset', 'ultrafast', tmp_path / 'white.mp4')
    clip = media.read(tmp_path / 'white.mp4')
    choices = logic.Choices(turn=90, anew=True)
    assert clip.video.hdr and clip.video.bits == 10 and not logic.keeps_hdr(clip, choices)
    result = made(clip, choices, guard)
    assert encode_texts.HDR_TO_NORMAL in result.notes
    fact = streams(result.path, 'video')[0]
    assert fact['color_space'] == fact['color_transfer'] == 'bt709' and fact['pix_fmt'] == 'yuv420p'
    data, size = shown(result.path)
    seen = preview.frame(clip, choices, 0.2, max_width=size[0], max_height=size[1])
    assert (seen.width, seen.height) == size and difference(seen.rgb, data) < 4
    assert 200 <= data[1] <= 240                        # white paper, not washed out or grey


@pytest.mark.parametrize('choices', [
    logic.Choices(turn=90, crop=logic.Crop(20, 40, 120, 200)),
    logic.Choices(turn=180, short_side=360),
    logic.Choices(crop=logic.Crop(100, 50, 640, 360), short_side=360),
])
def test_the_preview_is_what_gets_saved(tmp_path, guard, choices):
    clip = helpers.quarters(tmp_path / 'clip.mp4', size=(1280, 720), seconds=1)
    if choices.turn == 90:
        clip = helpers.quarters(tmp_path / 'small.mp4', size=(640, 360), seconds=1)
    result = made(clip, choices, guard)
    size = size_of(result.path)
    assert size == logic.result_size(clip, choices)
    seen = preview.frame(clip, choices, 0.4, max_width=size[0], max_height=size[1])
    assert (seen.width, seen.height) == size
    assert difference(seen.rgb, pictures(result.path)[10]) < 4
    smaller = preview.frame(clip, choices, 0.4, max_width=100, max_height=100)
    assert max(smaller.width, smaller.height) == 100
    whole = preview.frame(clip, choices, 0.4, max_width=4000, max_height=4000, crop=False)
    assert (whole.width, whole.height) == logic.turned_size(clip, choices.turn)


def test_the_preview_picks_the_frame_of_that_moment(tmp_path):
    clip = helpers.numbered(tmp_path / 'count.mp4')
    for at, wanted in ((0.0, 0), (1.0, 30), (1.02, 30), (1.99, 59), (3.99, 119)):
        seen = preview.frame(clip, logic.Choices(), at, max_width=160, max_height=90)
        assert helpers.number(seen.rgb, (160, 90)) == wanted, at


# ----- the speed -----

@pytest.mark.parametrize('speed', [0.25, 0.5, 1.5, 2.0, 4.0])
def test_speed_keeps_picture_and_sound_together_and_the_pitch(tmp_path, guard, speed):
    clip = helpers.numbered(tmp_path / 'clip.mp4', seconds=4, sound=helpers.tone(4, beep=(2.0, 2.5)))
    result = made(clip, logic.Choices(speed=speed), guard)
    assert result.seconds == pytest.approx(4 / speed, abs=0.15)
    frames = pictures(result.path)
    assert len(frames) == pytest.approx(120 / speed, abs=2)
    for place in (0.25, 0.5, 0.75):                     # which source frame is at this moment of the result
        at = int(len(frames) * place)
        assert helpers.number(frames[at], (160, 90)) == pytest.approx(at * speed, abs=max(2, speed + 1))
    sound = helpers.samples(result.path)
    begin, end = helpers.heard(sound)
    off = 0.03 + 0.04 / speed                           # stretching smears the edges of a sound a little
    assert begin == pytest.approx(2.0 / speed, abs=off) and end == pytest.approx(2.5 / speed, abs=off)
    assert helpers.pitch(sound, begin + 0.02, end - 0.02) == pytest.approx(440, abs=15)


def test_a_late_sound_stays_late_at_twice_the_speed(tmp_path, guard):
    helpers.numbered(tmp_path / 'clip.mp4', seconds=4)
    ffmpeg('-i', tmp_path / 'clip.mp4', '-itsoffset', '1.0', '-f', 'lavfi', '-i', helpers.tone(2), '-map', '0:v', '-map',
           '1:a', '-c:v', 'copy', '-c:a', 'aac', tmp_path / 'late.mp4')
    clip = media.read(tmp_path / 'late.mp4')
    result = made(clip, logic.Choices(speed=2.0), guard)
    begin, _ = helpers.heard(helpers.samples(result.path))
    assert begin == pytest.approx(0.5, abs=0.08)


def test_a_varying_frame_rate(tmp_path, guard):
    path = tmp_path / 'phone.mp4'
    helpers.numbered(path, seconds=4, filters=r",select='if(lt(n,60),1,not(mod(n,3)))'", sound=helpers.tone(4),
                     extra=('-fps_mode', 'vfr'))
    clip = media.read(path)
    assert clip.video.variable
    for name, choices, seconds in (('turned', logic.Choices(turn=180), 4), ('faster', logic.Choices(speed=2.0), 2)):
        result = made(clip, choices, guard, name)
        assert result.seconds == pytest.approx(seconds, abs=0.15)
        if not choices.turn:
            numbers = [helpers.number(frame, (160, 90)) for frame in pictures(result.path)]
            assert numbers == sorted(numbers) and numbers[-1] > 110       # the whole clip, in order
        assert len(streams(result.path, 'audio')) == 1
    late = preview.frame(clip, logic.Choices(), 3.0, max_width=160, max_height=90)
    assert helpers.number(late.rgb, (160, 90)) in (87, 90)


def test_chapters_and_subtitles_move_with_the_speed(tmp_path, guard):
    (tmp_path / 'subs.srt').write_text('1\n00:00:02,000 --> 00:00:03,000\nHello\n', encoding='utf-8')
    (tmp_path / 'chapters.txt').write_text(';FFMETADATA1\ntitle=Trip\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=2000\ntitle=One\n'
                                           '[CHAPTER]\nTIMEBASE=1/1000\nSTART=2000\nEND=4000\ntitle=Two = half\\; more\n',
                                           encoding='utf-8')
    helpers.numbered(tmp_path / 'plain.mp4', seconds=4, sound=helpers.tone(4))
    ffmpeg('-i', tmp_path / 'plain.mp4', '-i', tmp_path / 'subs.srt', '-f', 'ffmetadata', '-i', tmp_path / 'chapters.txt',
           '-map', '0', '-map', '1', '-map_chapters', '2', '-map_metadata', '2', '-c', 'copy', '-c:s', 'mov_text',
           tmp_path / 'clip.mp4')
    clip = media.read(tmp_path / 'clip.mp4')
    result = made(clip, logic.Choices(speed=2.0), guard)
    found = facts(result.path)
    assert [(float(c['start_time']), float(c['end_time']), c['tags']['title']) for c in found['chapters']] == [
        (0.0, 1.0, 'One'), (1.0, 2.0, 'Two = half; more')]
    assert found['format']['tags']['title'] == 'Trip'
    ffmpeg('-i', result.path, '-map', '0:s:0', tmp_path / 'out.srt')
    text = (tmp_path / 'out.srt').read_text(encoding='utf-8')
    assert '00:00:01,000 --> 00:00:01,500' in text and 'Hello' in text


def test_an_interlaced_video(tmp_path, guard):
    path = tmp_path / 'tape.mp4'
    helpers.numbered(path, seconds=2, filters=',pad=160:92', extra=('-flags', '+ildct+ilme', '-field_order', 'tt'))
    clip = media.read(path)
    assert clip.video.interlaced
    result = made(clip, logic.Choices(speed=2.0), guard)
    assert result.seconds == pytest.approx(1, abs=0.1)
    assert streams(result.path, 'video')[0].get('field_order', 'progressive') == 'progressive'


def test_a_tv_recording_keeps_picture_and_sound_together(tmp_path, guard):
    helpers.numbered(tmp_path / 'plain.mp4', seconds=4, sound=helpers.tone(4, beep=(2.0, 2.5)))
    ffmpeg('-i', tmp_path / 'plain.mp4', '-c', 'copy', '-output_ts_offset', 50, tmp_path / 'tv.ts')
    clip = media.read(tmp_path / 'tv.ts')
    result = made(clip, logic.Choices(speed=2.0), guard)
    assert result.path.suffix == '.mp4' and result.seconds == pytest.approx(2, abs=0.15)
    begin, _ = helpers.heard(helpers.samples(result.path))
    assert begin == pytest.approx(1.0, abs=0.08)
    frames = pictures(result.path)
    assert helpers.number(frames[30], (160, 90)) == pytest.approx(60, abs=3)


# ----- the sound -----

def two_tracks(tmp_path):
    helpers.numbered(tmp_path / 'plain.mp4', seconds=3)
    ffmpeg('-i', tmp_path / 'plain.mp4', '-f', 'lavfi', '-i', helpers.tone(3, pitch=440, level=0.02), '-f', 'lavfi', '-i',
           helpers.tone(3, pitch=880, level=0.3), '-map', '0', '-map', '1', '-map', '2', '-c:v', 'copy', '-c:a', 'aac',
           '-metadata:s:a:0', 'language=eng', '-metadata:s:a:1', 'language=spa', tmp_path / 'two.mp4')
    return media.read(tmp_path / 'two.mp4')


def test_changing_only_the_sound_copies_the_picture(tmp_path, guard):
    clip = two_tracks(tmp_path)
    hashes = media.stream_hashes(clip.path)[0]
    for name, choices in (('mute', logic.Choices(sound='mute')), ('loud', logic.Choices(sound='volume', volume=200)),
                          ('even', logic.Choices(sound='level'))):
        result = made(clip, choices, guard, name)
        assert media.stream_hashes(result.path)[0] == hashes, name
    assert not streams(guard.folder('Adjusted') / 'mute.mp4', 'audio')
    loud = guard.folder('Adjusted') / 'loud.mp4'
    for track in (0, 1):
        assert helpers.loudness(helpers.samples(loud, track)) == pytest.approx(
            2 * helpers.loudness(helpers.samples(clip.path, track)), rel=0.1)
    assert [one['tags']['language'] for one in streams(loud, 'audio')] == ['eng', 'spa']


def test_even_out_brings_each_track_to_the_usual_loudness(tmp_path, guard):
    clip = two_tracks(tmp_path)
    result = made(clip, logic.Choices(sound='level'), guard)
    levels = [helpers.loudness(helpers.samples(result.path, track)) for track in (0, 1)]
    assert levels[0] == pytest.approx(levels[1], rel=0.15) and 0.1 < levels[0] < 0.3        # about -16 LUFS


def test_a_silent_track_is_left_alone(tmp_path, guard):
    helpers.numbered(tmp_path / 'clip.mp4', seconds=2, sound='anullsrc=r=48000:d=2')
    result = made(media.read(tmp_path / 'clip.mp4'), logic.Choices(sound='level'), guard)
    assert texts.TOO_QUIET in result.notes and helpers.loudness(helpers.samples(result.path)) < 0.001


def test_louder_does_not_clip(tmp_path, guard):
    helpers.numbered(tmp_path / 'clip.mp4', seconds=2, sound=helpers.tone(2, level=0.6))
    result = made(media.read(tmp_path / 'clip.mp4'), logic.Choices(sound='volume', volume=400), guard)
    sound = helpers.samples(result.path)
    # Four times 0.6 would be far over the top. The limiter holds it just below; only the packing overshoots at the very start.
    assert sum(abs(value) >= 32760 for value in sound) < len(sound) / 100 and 0.55 < helpers.loudness(sound) < 0.68


@pytest.mark.parametrize('seconds, note', [(6, 'NEW_SOUND_CUT'), (1, 'NEW_SOUND_SHORT')])
def test_another_sound(tmp_path, guard, seconds, note):
    clip = two_tracks(tmp_path)
    ffmpeg('-f', 'lavfi', '-i', helpers.tone(seconds, pitch=660), tmp_path / 'new.wav')
    result = made(clip, logic.Choices(sound='replace', new_sound=tmp_path / 'new.wav'), guard)
    assert getattr(texts, note) in result.notes and len(streams(result.path, 'audio')) == 1
    assert media.stream_hashes(result.path)[0] == media.stream_hashes(clip.path)[0]
    sound = helpers.samples(result.path)
    assert len(sound) / helpers.RATE == pytest.approx(3, abs=0.1)
    assert helpers.pitch(sound, 0.1, 0.9) == pytest.approx(660, abs=10)
    assert helpers.heard(sound)[1] == pytest.approx(min(seconds, 3), abs=0.1)


def test_another_sound_is_not_sped_up(tmp_path, guard):
    clip = helpers.numbered(tmp_path / 'clip.mp4', seconds=4)
    ffmpeg('-f', 'lavfi', '-i', helpers.tone(5, pitch=330), tmp_path / 'new.m4a')
    result = made(clip, logic.Choices(speed=2.0, sound='replace', new_sound=tmp_path / 'new.m4a'), guard)
    sound = helpers.samples(result.path)
    assert result.seconds == pytest.approx(2, abs=0.1) and helpers.pitch(sound, 0.2, 1.8) == pytest.approx(330, abs=8)


def test_a_sound_file_without_sound_is_refused(tmp_path, guard):
    clip = helpers.numbered(tmp_path / 'clip.mp4', seconds=1)
    helpers.numbered(tmp_path / 'mute.mp4', seconds=1)
    with pytest.raises(ConversionError, match='There is no sound in mute.mp4'):
        made(clip, logic.Choices(sound='replace', new_sound=tmp_path / 'mute.mp4'), guard)


def test_a_video_without_sound(tmp_path, guard):
    clip = helpers.quarters(tmp_path / 'silent.mp4', sound=False)
    assert not logic.sound_changed(clip, logic.Choices(sound='level'))
    result = made(clip, logic.Choices(turn=90, speed=2.0, sound='level'), guard)
    assert not streams(result.path, 'audio') and result.seconds == pytest.approx(1, abs=0.1)


# ----- kinds of files -----

@pytest.mark.parametrize('suffix, kind', [('.mov', 'mov'), ('.mkv', 'matroska'), ('.webm', 'webm'), ('.avi', 'mp4')])
def test_the_kind_of_file_is_kept_where_it_can_be(sources, guard, suffix, kind):
    clip = media.read(sources / f'clip{suffix}')
    for name, choices in (('turned', logic.Choices(turn=90)), ('quiet', logic.Choices(sound='mute'))):
        result = made(clip, choices, guard, name)
        assert kind in facts(result.path)['format']['format_name']
        assert result.path.suffix == ('.mp4' if suffix == '.avi' else suffix)


# ----- problems -----

def test_nothing_is_left_after_a_stop(tmp_path, guard):
    clip = helpers.numbered(tmp_path / 'clip.mp4', seconds=8, sound=helpers.tone(8))
    for choices in (logic.Choices(turn=90, sound='level'), logic.Choices(sound='mute')):
        token = CancelToken()
        with pytest.raises(Cancelled):
            made(clip, choices, guard, progress=lambda *_: token.cancel(), cancel=token)
    assert helpers.files_in(guard.root) == []


def test_a_file_never_replaces_another(tmp_path, guard):
    clip = helpers.numbered(tmp_path / 'clip.mp4', seconds=1)
    first = made(clip, logic.Choices(turn=90), guard, 'same')
    second = made(clip, logic.Choices(turn=90), guard, 'same')
    assert first.path != second.path and first.path.exists() and second.path.exists()


def test_a_damaged_video_says_so(tmp_path, guard):
    helpers.numbered(tmp_path / 'clip.mkv', seconds=20, sound=helpers.tone(20), extra=('-crf', '10'))
    whole = (tmp_path / 'clip.mkv').read_bytes()
    (tmp_path / 'short.mkv').write_bytes(whole[:len(whole) // 2])
    clip = media.read(tmp_path / 'short.mkv')
    with pytest.raises(MultitoolError, match='Damaged at'):
        made(clip, logic.Choices(turn=180), guard)
    assert helpers.files_in(guard.root) == []


def test_progress_only_goes_forward(tmp_path, guard):
    clip = helpers.numbered(tmp_path / 'clip.mp4', seconds=4, sound=helpers.tone(4))
    seen = []
    made(clip, logic.Choices(speed=2.0, sound='level'), guard, progress=lambda percent, left: seen.append(percent))
    assert seen == sorted(seen) and seen[-1] == 100


@pytest.mark.parametrize('turn', [90, 180])
def test_the_turn_is_for_the_picture_that_is_played_not_for_the_first_one(turn, tmp_path, guard):
    plain = helpers.quarters(tmp_path / 'plain.mp4')
    two = tmp_path / 'two.mp4'
    ffmpeg('-i', plain.path, '-f', 'lavfi', '-i', 'color=gray:s=320x180:r=10:d=1', '-map', '1:v', '-map', '0:v', '-c:v', 'libx264', '-pix_fmt',
           'yuv420p', '-disposition:v:0', '0', '-disposition:v:1', 'default', two)
    clip = media.read(two)
    assert clip.video.index == 1
    result = made(clip, logic.Choices(turn=turn), guard, 'two')
    assert corners(*shown(result.path)) == corners(*shown(made(plain, logic.Choices(turn=turn), guard, 'one').path))
    assert media.read(result.path).video.rotation == turn           # marked, not made anew
