"""What stays as it was: a turn without a new picture, H.265 and HDR; and the mirror. Read back with ffmpeg and ffprobe alone."""
from __future__ import annotations

import sys

import pytest

from conftest import ffmpeg
from core import hidden, media, proc
from core.encode import texts as encode_texts
from core.encode.engine import engine
from core.errors import ConversionError
from tools.adjust import logic, preview, save

from . import helpers
from .helpers import corners, difference, pictures, streams

SEEN = {0: ('red', 'lime', 'blue', 'yellow'), 90: ('blue', 'red', 'yellow', 'lime'), 180: ('yellow', 'blue', 'lime', 'red'),
        270: ('lime', 'yellow', 'red', 'blue')}


def made(clip, choices, guard, name='result', **more):
    return save.save(clip, choices, guard, name, **more)


def seen(path) -> tuple[str, ...]:
    video = media.read(path).video
    return corners(pictures(path)[0], (video.width, video.height))


# ----- a turn is a mark -----

@pytest.mark.parametrize('suffix', ['.mp4', '.mov', '.m4v'])
@pytest.mark.parametrize('filmed, turn', [(0, 90), (0, 180), (0, 270), (90, 90), (90, 180), (90, 270), (270, 90)])
def test_a_turn_alone_copies_picture_and_sound(tmp_path, guard, suffix, filmed, turn):
    """``filmed``: how the phone was held; its file has a mark already."""
    flat = helpers.quarters(tmp_path / 'flat.mp4', seconds=1)
    ffmpeg('-display_rotation', -filmed, '-i', flat.path, '-c', 'copy', '-f', 'mov' if suffix == '.mov' else 'mp4', tmp_path / f'clip{suffix}')
    clip = media.read(tmp_path / f'clip{suffix}')
    choices = logic.Choices(turn=turn)
    assert clip.video.rotation == filmed and not logic.picture_changed(clip, choices) and logic.anything_to_do(clip, choices)
    result = made(clip, choices, guard)
    assert media.stream_hashes(result.path) == media.stream_hashes(clip.path)       # bit for bit
    assert media.read(result.path).video.rotation == (filmed + turn) % 360
    assert seen(result.path) == SEEN[(filmed + turn) % 360]


def test_the_picture_is_made_anew_when_that_is_wanted_or_more_is_changed(tmp_path, guard):
    clip = helpers.quarters(tmp_path / 'clip.mp4', seconds=1)
    for name, choices in (('anew', logic.Choices(turn=90, anew=True)), ('faster', logic.Choices(turn=90, speed=2.0)),
                          ('mirrored', logic.Choices(turn=90, mirror=True))):
        assert logic.picture_changed(clip, choices)
        result = made(clip, choices, guard, name)
        assert media.read(result.path).video.rotation == 0 and media.stream_hashes(result.path)[0] != media.stream_hashes(clip.path)[0]
    assert seen(guard.folder('Adjusted') / 'anew.mp4') == SEEN[90]


def test_a_turn_with_another_sound_still_copies_the_picture(tmp_path, guard):
    clip = helpers.quarters(tmp_path / 'clip.mp4', seconds=1)
    result = made(clip, logic.Choices(turn=270, sound='mute'), guard)
    assert media.stream_hashes(result.path)[0] == media.stream_hashes(clip.path)[0] and not streams(result.path, 'audio')
    assert seen(result.path) == SEEN[270]


def test_a_file_that_mirrors_already_is_made_anew(tmp_path, guard):
    flat = helpers.quarters(tmp_path / 'flat.mp4', seconds=1)
    ffmpeg('-display_hflip', '-i', flat.path, '-c', 'copy', tmp_path / 'selfie.mp4')
    clip = media.read(tmp_path / 'selfie.mp4')
    before = seen(clip.path)
    assert before == ('lime', 'red', 'yellow', 'blue')
    choices = logic.Choices(turn=180)
    assert not logic.can_be_marked(clip, choices)
    assert seen(made(clip, choices, guard).path) == before[::-1]


@pytest.mark.parametrize('suffix', ['.mkv', '.webm', '.avi'])
def test_other_kinds_of_files_get_a_turned_picture(sources, guard, suffix):
    clip = media.read(sources / f'clip{suffix}')
    assert not logic.can_be_marked(clip, logic.Choices(turn=90))
    video = media.read(made(clip, logic.Choices(turn=90), guard).path).video
    assert video.rotation == 0 and (video.width, video.height) == (clip.video.height, clip.video.width)


def test_a_copy_that_does_not_go_well_is_made_anew(tmp_path, guard, monkeypatch):
    clip = helpers.quarters(tmp_path / 'clip.mp4', seconds=1)
    real = save.check

    def picky(path, **wanted):
        if media.read(path).video.rotation:
            raise ConversionError(encode_texts.CHECK_SHAPE)
        return real(path, **wanted)
    monkeypatch.setattr(save, 'check', picky)
    result = made(clip, logic.Choices(turn=90), guard)
    assert media.read(result.path).video.rotation == 0 and seen(result.path) == SEEN[90]


# ----- H.265 and HDR -----

def wide(path, transfer='arib-std-b67', codec=('-c:v', 'libx265', '-preset', 'ultrafast', '-x265-params', 'log-level=error')):
    """An HDR clip as phones film it: 10 bits, a bright half and a dark half."""
    ffmpeg('-f', 'lavfi', '-i', 'color=black:s=320x180:r=10:d=1', '-f', 'lavfi', '-i', helpers.tone(1), '-vf',
           "format=yuv420p10le,geq=lum='if(lt(X,160),594,200)':cb=512:cr=512,"
           f'setparams=color_primaries=bt2020:color_trc={transfer}:colorspace=bt2020nc:range=tv', *codec, '-c:a', 'aac', path)
    return media.read(path)


def brightness(path, x: float) -> int:
    """The stored brightness (10 bits) of the first picture at this share of its width."""
    done = hidden.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-i', str(path), '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt',
                       'yuv420p10le', '-'], capture_output=True).stdout
    video = media.read(path).video
    spot = (video.height // 2 * video.width + int(video.width * x)) * 2
    return int.from_bytes(done[spot:spot + 2], 'little')


@pytest.mark.parametrize('suffix, transfer', [('.mov', 'arib-std-b67'), ('.mp4', 'smpte2084'), ('.mkv', 'smpte2084')])
@pytest.mark.parametrize('choices', [logic.Choices(crop=logic.Crop(80, 0, 160, 180)), logic.Choices(speed=2.0), logic.Choices(turn=180, anew=True)])
def test_hdr_stays(tmp_path, guard, suffix, transfer, choices):
    clip = wide(tmp_path / f'phone{suffix}', transfer)
    assert clip.video.hdr and logic.keeps_hdr(clip, choices)
    result = made(clip, choices, guard)
    fact = streams(result.path, 'video')[0]
    assert (fact['codec_name'], fact['pix_fmt'], fact['color_transfer'], fact['color_primaries'], fact['color_space']) == (
        'hevc', 'yuv420p10le', transfer, 'bt2020', 'bt2020nc')
    assert suffix == '.mkv' or fact['codec_tag_string'] == 'hvc1'           # Apple's players open no other
    left, right = (brightness(result.path, x) for x in (0.2, 0.8))
    assert sorted((left, right)) == pytest.approx([200, 594], abs=6) and (left < right) == (choices.turn == 180)
    assert encode_texts.HDR_TO_NORMAL not in result.notes and result.path.suffix == suffix


def test_a_turn_alone_keeps_hdr_by_copying(tmp_path, guard):
    clip = wide(tmp_path / 'phone.mov')
    result = made(clip, logic.Choices(turn=90), guard)
    assert media.stream_hashes(result.path) == media.stream_hashes(clip.path) and media.read(result.path).video.hdr


def test_ordinary_h265_stays_h265(tmp_path, guard):
    ffmpeg('-i', helpers.quarters(tmp_path / 'flat.mp4', seconds=1).path, '-c:v', 'libx265', '-preset', 'ultrafast', '-x265-params',
           'log-level=error', '-c:a', 'copy', tmp_path / 'clip.mp4')
    result = made(media.read(tmp_path / 'clip.mp4'), logic.Choices(mirror=True), guard)
    fact = streams(result.path, 'video')[0]
    assert (fact['codec_name'], fact['pix_fmt']) == ('hevc', 'yuv420p') and seen(result.path) == ('lime', 'red', 'yellow', 'blue')


def test_hdr_in_webm_stays(tmp_path, guard):
    ffmpeg('-f', 'lavfi', '-i', 'color=gray:s=320x180:r=10:d=0.5,format=yuv420p10le', '-vf', 'setparams=color_primaries=bt2020:'
           'color_trc=smpte2084:colorspace=bt2020nc:range=tv', '-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8', tmp_path / 'clip.webm')
    clip = media.read(tmp_path / 'clip.webm')
    result = made(clip, logic.Choices(mirror=True), guard)
    fact = streams(result.path, 'video')[0]
    # The Mac's ffmpeg makes VP9 with 8 bits only, this clip too: too few for HDR, so its colours become normal ones, and that is said.
    stays = clip.video.bits > 8
    assert (fact['codec_name'], fact['pix_fmt'], fact['color_transfer']) == (
        ('vp9', 'yuv420p10le', 'smpte2084') if stays else ('vp9', 'yuv420p', 'bt709'))
    assert (encode_texts.HDR_TO_NORMAL in result.notes) != stays and (stays or sys.platform == 'darwin')


def test_hdr_becomes_normal_where_webm_has_too_few_bits(tmp_path, guard, monkeypatch):
    monkeypatch.setitem(engine()._deep, 'vp9', False)
    ffmpeg('-f', 'lavfi', '-i', 'color=gray:s=320x180:r=10:d=0.5,format=yuv420p10le', '-vf', 'setparams=color_primaries=bt2020:'
           'color_trc=smpte2084:colorspace=bt2020nc:range=tv', '-c:v', 'libsvtav1', '-preset', '12', tmp_path / 'clip.webm')
    clip = media.read(tmp_path / 'clip.webm')
    result = made(clip, logic.Choices(mirror=True), guard)
    fact = streams(result.path, 'video')[0]
    assert clip.video.hdr and not logic.keeps_hdr(clip, logic.Choices(mirror=True))
    assert (fact['pix_fmt'], fact['color_transfer']) == ('yuv420p', 'bt709') and encode_texts.HDR_TO_NORMAL in result.notes


# ----- the mirror -----

@pytest.mark.parametrize('turn', [0, 90, 180, 270])
def test_the_mirror_comes_after_the_turn_and_before_the_crop(tmp_path, guard, turn):
    clip = helpers.quarters(tmp_path / 'clip.mp4', seconds=1)
    top_left, top_right, bottom_left, bottom_right = SEEN[turn]
    result = made(clip, logic.Choices(turn=turn, mirror=True), guard, 'whole')
    assert seen(result.path) == (top_right, top_left, bottom_right, bottom_left)
    width, height = logic.turned_size(clip, turn)
    choices = logic.Choices(turn=turn, mirror=True, crop=logic.Crop(0, 0, width // 4 * 2, height // 4 * 2))
    part = made(clip, choices, guard, 'part')
    assert set(seen(part.path)) == {top_right}
    size = logic.result_size(clip, choices)
    drawn = preview.frame(clip, choices, 0.0, max_width=size[0], max_height=size[1])
    assert difference(drawn.rgb, pictures(part.path)[0]) < 4


def test_mirroring_a_crop_keeps_what_is_in_it():
    crop = logic.Crop(10, 20, 100, 60)
    there = logic.mirror_crop(crop, (320, 180))
    assert there == logic.Crop(210, 20, 100, 60) and logic.mirror_crop(there, (320, 180)) == crop
