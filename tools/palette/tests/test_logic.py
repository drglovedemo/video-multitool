"""Picking the colours, opening pictures, and saving them."""
import pytest
from PIL import Image, ImageCms

from tools.palette import colours, save, source
from tools.palette.tests.scenes import COLOURS, bands


def codes(found):
    return [colour.code for colour in found]


def test_flat_colours_come_out_exactly_largest_first(tmp_path):
    path = bands(tmp_path, 'bands.png', COLOURS[:5], size=(600, 100))
    found = colours.main_colours(source.read_picture(path), 5)
    assert [colour.rgb for colour in found] == list(COLOURS[:5])
    assert found[0].code == '#1c3454' and abs(sum(colour.share for colour in found) - 1) < 1e-9


def test_no_more_colours_than_there_are():
    two = Image.new('RGB', (40, 40), (10, 20, 30))
    two.paste((200, 100, 0), (0, 0, 10, 40))
    assert codes(colours.main_colours(two, 8)) == ['#0a141e', '#c86400']
    one = Image.new('RGB', (5, 5), (255, 255, 255))
    assert codes(colours.main_colours(one, 6)) == ['#ffffff']


def test_a_small_bright_accent_is_not_lost():
    picture = Image.new('RGB', (200, 200))
    for x in range(200):
        picture.paste((40 + x // 4,) * 3, (x, 0, x + 1, 200))         # a wide grey ramp
    picture.paste((230, 20, 20), (0, 0, 20, 200))
    assert '#e61414' in codes(colours.main_colours(picture, 4))


def test_a_large_area_comes_before_a_speck():
    """Six wide bars and a small dark corner: asking for six gives the six bars."""
    bars = [(253, 0, 0), (0, 254, 0), (255, 255, 0), (0, 0, 254), (254, 0, 253), (0, 255, 255)]
    picture = Image.new('RGB', (600, 300))
    for number, colour in enumerate(bars):
        picture.paste(colour, (number * 100, 0, number * 100 + 100, 300))
    picture.paste((62, 0, 0), (0, 0, 60, 30))
    assert {colour.rgb for colour in colours.main_colours(picture, 6)} == set(bars)


def test_see_through_pixels_do_not_count():
    picture = Image.new('RGBA', (20, 20), (255, 0, 0, 0))
    assert colours.main_colours(picture, 6) == []
    picture.paste((0, 128, 0, 255), (0, 0, 2, 2))
    assert codes(colours.main_colours(picture, 6)) == ['#008000']


def test_a_share_is_never_nought():
    found = [colours.Colour(0, 0, 0, 0.999), colours.Colour(9, 9, 9, 0.001)]
    assert colours.percentages(found) == [100, 1]


def test_the_picture_is_turned_as_the_camera_says(tmp_path):
    picture = Image.new('RGB', (40, 20), (1, 2, 3))
    exif = Image.Exif()
    exif[274] = 6
    picture.save(tmp_path / 'turned.jpg', exif=exif)
    assert source.read_picture(tmp_path / 'turned.jpg').size == (20, 40)


def test_a_colour_profile_is_brought_to_srgb(tmp_path):
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    Image.new('RGB', (8, 8), (100, 150, 200)).save(tmp_path / 'profile.png', icc_profile=srgb)
    Image.new('RGB', (8, 8), (100, 150, 200)).save(tmp_path / 'broken.png', icc_profile=b'junk')
    for name in ('profile.png', 'broken.png'):
        found = colours.main_colours(source.read_picture(tmp_path / name), 3)
        assert all(abs(a - b) <= 2 for a, b in zip(found[0].rgb, (100, 150, 200)))


def test_sixteen_bit_greys_stay_grey(tmp_path):
    Image.new('I;16', (8, 8), 128 * 256).save(tmp_path / 'deep.png')
    assert colours.main_colours(source.read_picture(tmp_path / 'deep.png'), 3)[0].rgb == (128, 128, 128)


def test_a_large_picture_is_kept_smaller(tmp_path):
    Image.new('RGB', (4000, 1000), (5, 5, 5)).save(tmp_path / 'wide.jpg')
    assert source.read_picture(tmp_path / 'wide.jpg').size == (source.SHOWN, source.SHOWN // 4)


@pytest.mark.parametrize('name', ['broken.jpg', 'empty.png'])
def test_a_file_that_is_no_picture_is_said_so(tmp_path, name):
    (tmp_path / name).write_bytes(b'' if name == 'empty.png' else b'nonsense')
    with pytest.raises(source.SourceError, match=name):
        source.open_source([tmp_path / name])


def test_sound_alone_and_nothing_at_all(tmp_path):
    from conftest import ffmpeg
    ffmpeg('-f', 'lavfi', '-i', 'sine=duration=1', tmp_path / 'song.mp3')
    with pytest.raises(source.SourceError, match='song.mp3'):
        source.open_source([tmp_path / 'song.mp3'])
    with pytest.raises(source.SourceError):
        source.open_source([tmp_path / 'not there'])


def test_a_video_frame(tmp_path):
    from conftest import make_clip
    clip = make_clip(tmp_path / 'clip.mp4', seconds=3, size=(160, 90), sound=False)
    opened = source.open_source([clip])
    assert opened.picture.size == (160, 90) and opened.seconds == pytest.approx(1, abs=0.1)
    assert colours.main_colours(opened.picture, 4)


def test_the_saved_picture_and_text(tmp_path, ctx):
    path = bands(tmp_path, 'poster.png', COLOURS[:3])
    before = path.read_bytes()
    picture = source.read_picture(path)
    found = colours.main_colours(picture, 3)
    guard = ctx.guard(tmp_path / 'Output')
    text = save.save(guard, path, picture, found, 'txt')
    assert text.parent.name == 'Palettes' and text.name == 'poster, colours.txt'
    assert text.read_text(encoding='utf-8').splitlines()[0] == '#1c3454  rgb(28, 52, 84)  50 %'
    made = save.save(guard, path, picture, found, 'png')
    with Image.open(made) as sheet:
        assert sheet.width == save.WIDTH
        assert sheet.getpixel((save.MARGIN + 20, sheet.height - save.MARGIN - 120)) == COLOURS[0]
    assert save.save(guard, path, picture, found, 'png') != made        # nothing is written over
    assert path.read_bytes() == before
