"""Pictures out of videos: the right moment, the right way up, in the right colours. The test clips carry their
frame number in the picture (eight black or white bars: the bits of the number)."""
from __future__ import annotations

import math
import os
import sys

import pytest

from conftest import ffmpeg, make_clip
from core import encode, frames, hidden, media, proc
from core.errors import Cancelled, MediaError

BARS = r"geq=lum='if(mod(floor(N/pow(2,floor(X/20))),2),235,16)':cb=128:cr=128"
H264 = ('-c:v', 'libx264', '-preset', 'ultrafast', '-bf', '2')


def numbered(path, *, rate='30', seconds=4, filters='', sound=True, codec=H264, extra=()):
    """A clip whose picture says which frame it is, with a key frame every 40 frames."""
    ffmpeg('-f', 'lavfi', '-i', f'color=black:s=160x90:r={rate}:d={seconds},format=yuv420p,{BARS}{filters}',
           *(('-f', 'lavfi', '-i', f'sine=d={seconds}') if sound else ()), *codec, '-g', '40', *extra, path)
    return media.read(path)


def number(picture: frames.Picture) -> int:
    row = picture.height // 2 * picture.width
    return sum(1 << bit for bit in range(8)
               if picture.rgb[(row + int(picture.width / 8 * (bit + 0.5))) * 3] > 128)


def pixel(picture: frames.Picture, x: int, y: int) -> tuple[int, ...]:
    start = (y * picture.width + x) * 3
    return tuple(picture.rgb[start:start + 3])


def still(clip, seconds, **options):
    return frames.still(clip, seconds, max_width=160, max_height=90, **options)


def test_strip_times_are_spread_evenly_and_leave_out_the_very_ends():
    times = frames.strip_times(100, 10)
    assert times == [5, 15, 25, 35, 45, 55, 65, 75, 85, 95]
    short = frames.strip_times(4, 40)
    assert short[0] == pytest.approx(0.2) and short[-1] == pytest.approx(3.8) and short == sorted(short)


@pytest.mark.parametrize('name, rate', [('a.mp4', '30'), ('b.mkv', '30000/1001'), ('c.ts', '30'), ('d.mov', '60')])
def test_a_still_is_exactly_the_frame_shown(tmp_path, name, rate):
    clip = numbered(tmp_path / name, rate=rate, seconds=3)
    fps, start = float(clip.video.fps), clip.video.start
    for wanted in (0, 1, 38, 39, 40, 41, 77, 78):         # also right before and after key frames
        for inside in (0.05, 0.9):                        # early and late in the time the frame is shown
            assert number(still(clip, start + (wanted + inside) / fps)) == wanted


def test_a_still_of_a_clip_with_a_varying_frame_rate(tmp_path):
    clip = numbered(tmp_path / 'phone.mp4', filters=r",select='lt(n\,10)+not(mod(n\,7))+not(mod(n\,45))'",
                    extra=('-fps_mode', 'vfr'))
    assert not frames.steady(clip)
    kept = [n for n in range(120) if n < 10 or n % 7 == 0 or n % 45 == 0]
    for before, after in ((8, 9), (9, 14), (42, 45), (45, 49), (84, 90), (90, 91)):
        assert after == kept[kept.index(before) + 1]
        assert number(still(clip, before / 30 + 0.005)) == before
        assert number(still(clip, after / 30 - 0.005)) == before


def test_a_rate_that_only_looks_steady_is_not_trusted(tmp_path):
    """Phones say 30 and record 29.9: after a minute the frame's number would be wrong by several frames."""
    clip = numbered(tmp_path / 'phone.mp4', filters=",settb=1/90000,setpts='N*90000/29.9'", seconds=6,
                    extra=('-fps_mode', 'passthrough', '-enc_time_base', '1:90000', '-video_track_timescale', '90000'))
    streams = [dict(clip.info['streams'][0], r_frame_rate='30/1', avg_frame_rate='299/10')]
    clip = type(clip)(**{**vars(clip), 'info': {**clip.info, 'streams': streams}})
    assert not frames.steady(clip)
    assert number(still(clip, 170.5 / 29.9)) == 170


def test_after_the_last_frame_the_last_one_stays(tmp_path):
    clip = numbered(tmp_path / 'a.mp4', seconds=2)
    assert number(still(clip, 2.0)) == number(still(clip, 50)) == 59
    ffmpeg('-i', clip.path, '-f', 'lavfi', '-i', 'sine=d=5', '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
           tmp_path / 'long.mkv')
    longer = media.read(tmp_path / 'long.mkv')
    assert longer.seconds > 4.5
    assert number(still(longer, 4)) == 59
    assert number(frames.small(longer, 4, height=90)) >= 57


def test_a_still_fits_and_is_never_larger_than_the_video(tmp_path):
    clip = media.read(make_clip(tmp_path / 'a.mp4', seconds=1))
    big = frames.still(clip, 0, max_width=4000, max_height=4000)
    small = frames.still(clip, 0, max_width=80, max_height=4000)
    assert (big.width, big.height) == (160, 90) and (small.width, small.height) == (80, 45)


def test_turned_and_stretched_clips(tmp_path):
    clip = numbered(tmp_path / 'a.mp4', seconds=1)
    ffmpeg('-display_rotation', '90', '-i', clip.path, '-c', 'copy', tmp_path / 'turned.mp4')
    turned = media.read(tmp_path / 'turned.mp4')
    picture = frames.small(turned, 0.51, height=160)
    assert (picture.width, picture.height) == (90, 160)
    straight = still(clip, 0.5)
    exact = frames.still(turned, 0.5, max_width=90, max_height=160)
    assert pixel(exact, 45, 149) == pytest.approx(pixel(straight, 10, 45), abs=12)      # a quarter turn to the left
    assert pixel(exact, 45, 90) == pytest.approx(pixel(straight, 69, 45), abs=12)
    make_clip(tmp_path / 'wide.mp4', seconds=1, extra=('-aspect', '32:9'))
    picture = frames.small(media.read(tmp_path / 'wide.mp4'), 0.5, height=45)
    assert (picture.width, picture.height) == (160, 45)


@pytest.mark.parametrize('size, stored', [((1280, 720), 'bt709'), ((640, 360), 'bt601')])
@pytest.mark.parametrize('tagged', [False, True])
def test_colours_of_a_video_that_does_not_say_how_they_are_stored(tmp_path, size, stored, tagged):
    """HD ones are watched, and converted, as HD (bt709); ffmpeg alone would take them for old TV's: red came out (187, 45, 32)."""
    source = tmp_path / 'clip.mp4'
    name = {'bt709': 'bt709', 'bt601': 'smpte170m'}[stored]
    ffmpeg('-f', 'lavfi', '-i', f'color=0xC83C1E:s={size[0]}x{size[1]}:r=10:d=1,format=gbrp', '-vf',
           f'scale=out_color_matrix={stored}:out_range=tv,format=yuv420p,setparams=colorspace={name if tagged else "unknown"}',
           '-c:v', 'libx264', '-crf', 5, *(['-colorspace', name] if tagged else []), source)
    clip = media.read(source)
    assert bool(clip.info['streams'][0].get('color_space')) == tagged
    for picture in (frames.still(clip, 0.5, max_width=160, max_height=90), frames.small(clip, 0.5, height=48)):
        assert tuple(picture.rgb[:3]) == pytest.approx((200, 60, 30), abs=5)


def test_hdr_is_toned_down(tmp_path):
    """White paper in an HDR video (203 nits) is stored as a middle value: untreated it would look grey."""
    levels = {'smpte2084': (0.3691, 0.5807, 0.7518), 'arib-std-b67': (0.38, 0.75, 1.0)}
    for transfer, (dark, white, bright) in levels.items():
        ffmpeg('-f', 'lavfi', '-i', 'color=black:s=160x90:r=10:d=1,format=yuv420p10le,geq=lum='
               f"'if(lt(X,40),64+876*{dark},if(lt(X,80),64+876*{white},if(lt(X,120),64+876*{bright},64)))'"
               ":cb=512:cr=512,"
               f"setparams=color_primaries=bt2020:color_trc={transfer}:colorspace=bt2020nc",
               '-c:v', 'ffv1',
               tmp_path / f'{transfer}.mkv')
        clip = media.read(tmp_path / f'{transfer}.mkv')
        assert clip.video.hdr
        for picture in (still(clip, 0.5), frames.small(clip, 0.5, height=90)):
            assert 95 < pixel(picture, 20, 45)[0] < 125
            assert 200 < pixel(picture, 60, 45)[0] < 235
            assert pixel(picture, 100, 45)[0] >= 252
            assert pixel(picture, 140, 45)[0] <= 3
            assert max(pixel(picture, 60, 45)) - min(pixel(picture, 60, 45)) <= 3      # white stays white


def hdr_code(rgb, transfer) -> tuple[int, ...]:
    """What an HDR video stores (10 bit; brightness, blue, red) for a colour as a normal screen shows it."""
    light = [(value / 255) ** 2.4 for value in rgb]
    wide = [sum(part * value for part, value in zip(row, light)) for row in
            ((0.6274, 0.3293, 0.0433), (0.0691, 0.9195, 0.0114), (0.0164, 0.0880, 0.8956))]
    if transfer == 'smpte2084':
        powers = [(203 * value / 10000) ** 0.1593017578125 for value in wide]
        red, green, blue = (((0.8359375 + 18.8515625 * power) / (1 + 18.6875 * power)) ** 78.84375 for power in powers)
    else:
        screen = [203 * value / 1000 for value in wide]            # BT.2100: the 1.2 is for the brightness, not for each colour
        bright = 0.2627 * screen[0] + 0.6780 * screen[1] + 0.0593 * screen[2]
        scene = [value * bright ** (1 / 1.2 - 1) for value in screen]
        red, green, blue = (math.sqrt(3 * value) if value <= 1 / 12 else 0.17883277 * math.log(12 * value - 0.28466892) + 0.55991073
                            for value in scene)
    bright = 0.2627 * red + 0.6780 * green + 0.0593 * blue
    return round(64 + 876 * bright), round(512 + 896 * (blue - bright) / 1.8814), round(512 + 896 * (red - bright) / 1.4746)


@pytest.mark.parametrize('transfer', ['smpte2084', 'arib-std-b67'])
@pytest.mark.parametrize('colour', [(28, 100, 50), (45, 60, 130), (130, 40, 40), (128, 128, 128)])
def test_strong_hdr_colours_are_not_made_stronger(tmp_path, guard, transfer, colour):
    """A saved frame, the palette and a converted video show the same colours."""
    code = hdr_code(colour, transfer)
    ffmpeg('-f', 'lavfi', '-i', 'color=black:s=160x90:r=10:d=1,format=yuv420p10le,geq=lum={}:cb={}:cr={},'.format(*code) +
           f'setparams=color_primaries=bt2020:color_trc={transfer}:colorspace=bt2020nc:range=tv', '-c:v', 'ffv1', tmp_path / 'hdr.mkv')
    clip = media.read(tmp_path / 'hdr.mkv')
    assert pixel(frames.still(clip, 0.5, max_width=160, max_height=90), 80, 45) == pytest.approx(colour, abs=6)
    made = encode.make(clip, encode.Settings(quality='high'), guard, 'Out', 'normal')
    assert pixel(frames.still(media.read(made.path), 0.5, max_width=160, max_height=90), 80, 45) == pytest.approx(colour, abs=6)


@pytest.mark.parametrize('transfer', ['smpte2084', 'arib-std-b67'])
def test_hdr_keeps_its_colours_at_every_size(tmp_path, transfer):
    """At the video's own size skin came out magenta: ffmpeg loses the colour there with some ways of scaling."""
    skin = 150, 90, 50
    code = hdr_code(skin, transfer)
    ffmpeg('-f', 'lavfi', '-i', 'color=black:s=320x180:r=10:d=1,format=yuv420p10le,geq=lum={}:cb={}:cr={},'.format(*code) +
           f'setparams=color_primaries=bt2020:color_trc={transfer}:colorspace=bt2020nc:range=tv', '-c:v', 'ffv1', tmp_path / 'hdr.mkv')
    clip = media.read(tmp_path / 'hdr.mkv')
    assert clip.video.hdr
    for width, height in ((320, 180), (318, 179), (160, 90), (80, 45)):
        picture = frames.still(clip, 0.5, max_width=width, max_height=height)
        assert pixel(picture, picture.width // 2, picture.height // 2) == pytest.approx(skin, abs=5), (width, height)
    assert pixel(frames.small(clip, 0.5, height=180), 50, 50) == pytest.approx(skin, abs=5)


def test_grab_hands_over_every_picture(tmp_path):
    clip = media.read(make_clip(tmp_path / 'a.mp4', seconds=3))
    got = {}
    frames.grab(clip, [0.5, 1.5, 2.5], height=45, on_frame=got.__setitem__)
    red, green, blue = (pixel(got[n], 40, 20) for n in range(3))
    assert red[0] > 200 > red[1] and green[1] > 200 > green[0] and blue[2] > 200 > blue[0]


def test_one_single_frame(tmp_path):
    clip = numbered(tmp_path / 'one.mp4', sound=False, seconds=1, extra=('-frames:v', '1'))
    for seconds in frames.strip_times(clip.seconds, 5):
        assert number(frames.small(clip, seconds, height=90)) == 0
    assert number(still(clip, 0)) == 0


def test_a_damaged_clip_has_empty_places_and_no_error(tmp_path):
    clip = numbered(tmp_path / 'a.mkv', seconds=8, codec=('-c:v', 'ffv1'), sound=False)
    whole = clip.path.read_bytes()
    clip.path.write_bytes(whole[:len(whole) // 2])
    assert frames.small(clip, 0.5, height=90) is not None
    assert frames.small(clip, 7.9, height=90) is None
    clip.path.unlink()
    assert frames.small(clip, 0.5, height=90) is None
    with pytest.raises(MediaError):
        still(clip, 0.5)


def test_sound_alone_has_no_pictures(tmp_path):
    ffmpeg('-f', 'lavfi', '-i', 'sine=d=1', tmp_path / 'a.m4a')
    with pytest.raises(MediaError):
        still(media.read(tmp_path / 'a.m4a'), 0)


def test_cancel_is_heard_before_anything_starts(tmp_path):
    clip = media.read(make_clip(tmp_path / 'a.mp4', seconds=1))
    cancel = proc.CancelToken()
    cancel.cancel()
    with pytest.raises(Cancelled):
        frames.small(clip, 0, height=45, cancel=cancel)
    with pytest.raises(Cancelled):
        still(clip, 0, cancel=cancel)


def test_small_pictures_let_other_programs_go_first(tmp_path, monkeypatch):
    """Asked of a program that surely still runs. On a Mac it may be lower than wanted: once a HEIC picture was saved, the library for it (x265) has put this
    whole program at 19, the lowest, and what it starts begins there."""
    waits = hidden.popen([sys.executable, '-c', 'import time; time.sleep(60)'])
    try:
        frames._Gentle().attach(waits)
        if os.name == 'nt':
            import ctypes
            assert ctypes.windll.kernel32.GetPriorityClass(int(waits._handle)) == 0x4000
        else:
            assert os.getpriority(os.PRIO_PROCESS, waits.pid) >= 10
    finally:
        waits.kill()
        waits.wait()
    used, run = [], frames._run
    monkeypatch.setattr(frames, '_run', lambda args, cancel: used.append(type(cancel)) or run(args, cancel))
    clip = media.read(make_clip(tmp_path / 'a.mp4', seconds=1))
    assert frames.small(clip, 0, height=45) and used == [frames._Gentle]
