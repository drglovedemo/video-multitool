"""Converting: every kind into every kind, the camera's turn and details, the colour profile, limits."""
import io

import pytest
from PIL import Image, ImageCms

from tools.images import convert

convert.register_heif()
SOURCES = {'jpg': 'JPEG', 'png': 'PNG', 'webp': 'WEBP', 'avif': 'AVIF', 'heic': 'HEIF'}
TARGETS = tuple(convert.FORMATS)
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()


@pytest.fixture
def guard(ctx, tmp_path):
    return ctx.guard(tmp_path / 'Output')


def picture(size=(64, 40), mode='RGB'):
    made = Image.new('RGB', size, (200, 60, 30))
    made.paste((20, 90, 200), (0, 0, size[0] // 2, size[1]))       # the left half blue
    return made.convert(mode)


def saved(folder, name, image, format_, **options):
    path = folder / name
    image.save(path, format=format_, **options)
    return path


def camera(orientation=1) -> bytes:
    exif = Image.Exif()
    exif[274] = orientation
    exif[271] = 'Made Up Camera'
    exif.get_ifd(0x8769)[36867] = '2001:02:03 04:05:06'
    exif.get_ifd(0x8825).update({1: 'N', 2: (1.0, 2.0, 3.0)})
    return exif.tobytes()


def opened(path):
    made = Image.open(path)
    made.load()
    return made


def blue(pixel):
    return pixel[2] > 120 and pixel[0] < 100


@pytest.mark.parametrize('target', TARGETS)
@pytest.mark.parametrize('kind', SOURCES)
def test_every_kind_into_every_kind(tmp_path, guard, kind, target):
    source = saved(tmp_path, f'in.{kind}', picture(), SOURCES[kind])
    before = source.read_bytes()
    result = convert.convert(guard, source, convert.Options(target))
    assert result.path.name == 'in' + convert.FORMATS[target][0] and result.path.parent.name == 'Images'
    made = opened(result.path)
    assert made.format == {'jpg': 'JPEG', 'heic': 'HEIF'}.get(target, target.upper()) and made.size == (64, 40)
    assert blue(made.convert('RGB').getpixel((5, 20))) and not result.notes
    assert source.read_bytes() == before and result.size == result.path.stat().st_size


@pytest.mark.parametrize('target', TARGETS)
def test_the_camera_s_turn_details_and_profile(tmp_path, guard, target):
    source = saved(tmp_path, 'photo.jpg', picture(), 'JPEG', exif=camera(orientation=6), icc_profile=SRGB, quality=95)
    result = convert.convert(guard, source, convert.Options(target))
    made = opened(result.path)
    assert made.size == (40, 64) == (result.width, result.height)
    assert blue(made.convert('RGB').getpixel((20, 5))) and not blue(made.convert('RGB').getpixel((20, 58)))
    exif = made.getexif()
    assert exif.get(274, 1) == 1                                    # turned once, not twice
    assert exif[271] == 'Made Up Camera' and exif.get_ifd(0x8769)[36867] == '2001:02:03 04:05:06'
    assert exif.get_ifd(0x8825)[1] == 'N'
    assert made.info['icc_profile'] == SRGB
    again = convert.load(result.path)[0]
    assert again.size == (40, 64)


@pytest.mark.parametrize('target', TARGETS)
def test_a_turned_heic_is_turned_once(tmp_path, guard, target):
    source = saved(tmp_path, 'phone.heic', picture(), 'HEIF', exif=camera(orientation=6))
    shown = convert.load(source)[0]
    result = convert.convert(guard, source, convert.Options(target))
    assert opened(result.path).size == shown.size
    info = convert.info(source)
    assert (info.width, info.height) == shown.size


@pytest.mark.parametrize('target', TARGETS)
def test_see_through_parts(tmp_path, guard, target):
    image = picture(mode='RGBA')
    image.putalpha(Image.new('L', image.size, 0))
    source = saved(tmp_path, 'clear.png', image, 'PNG')
    result = convert.convert(guard, source, convert.Options(target))
    made = opened(result.path)
    if target == 'jpg':
        assert result.notes == ('flattened',) and min(made.getpixel((10, 10))) > 245
    else:
        assert not result.notes and made.convert('RGBA').getpixel((10, 10))[3] == 0


def test_a_channel_with_nothing_see_through_is_not_said(tmp_path, guard):
    source = saved(tmp_path, 'solid.png', picture(mode='RGBA'), 'PNG')
    assert convert.info(source).see_through
    assert not convert.convert(guard, source, convert.Options('jpg')).notes


@pytest.mark.parametrize('target', TARGETS)
@pytest.mark.parametrize('mode, format_', [('L', 'PNG'), ('P', 'PNG'), ('1', 'PNG'), ('LA', 'PNG'), ('I;16', 'PNG'),
                                           ('CMYK', 'JPEG'), ('P', 'GIF'), ('F', 'TIFF')])
def test_other_kinds_of_pixels(tmp_path, guard, target, mode, format_):
    image = Image.new(mode, (32, 24), 128 * 256 if mode == 'I;16' else 128) if mode in ('I;16', 'F') else picture((32, 24), mode)
    source = saved(tmp_path, f'odd.{format_.lower()}', image, format_)
    result = convert.convert(guard, source, convert.Options(target))
    assert opened(result.path).size == (32, 24)


def test_deep_greys_stay_grey(tmp_path, guard):
    source = saved(tmp_path, 'deep.png', Image.new('I;16', (8, 8), 128 * 256), 'PNG')
    result = convert.convert(guard, source, convert.Options('png'))
    assert opened(result.path).getpixel((2, 2)) == 128


def test_a_tiff_keeps_its_details_without_its_layout(tmp_path, guard):
    source = saved(tmp_path, 'scan.tiff', picture(), 'TIFF', tiffinfo={271: 'Made Up Camera'})
    made = opened(convert.convert(guard, source, convert.Options('jpg')).path)
    assert made.getexif()[271] == 'Made Up Camera' and 273 not in made.getexif()


def test_of_a_moving_picture_only_the_first_frame_and_it_is_said(tmp_path, guard):
    frames = [Image.new('RGB', (20, 20), colour) for colour in ('red', 'green')]
    frames[0].save(tmp_path / 'moving.gif', save_all=True, append_images=frames[1:])
    result = convert.convert(guard, tmp_path / 'moving.gif', convert.Options('png'))
    assert result.notes == ('first_frame',) and opened(result.path).convert('RGB').getpixel((5, 5))[0] > 200


@pytest.mark.parametrize('extra, notes', [(b'', ()), (b'<rdf:Description hdrgm:Version="1.0"/>', ('no_hdr',))])
def test_a_phone_photo_with_a_second_picture_is_no_moving_picture(tmp_path, guard, extra, notes):
    main, second = Image.new('RGB', (120, 80), 'red'), Image.new('L', (60, 40), 200)
    main.save(tmp_path / 'phone.jpg', 'MPO', save_all=True, append_images=[second])
    with (tmp_path / 'phone.jpg').open('ab') as handle:
        handle.write(extra)                 # (phones write it in the second picture's own details)
    with Image.open(tmp_path / 'phone.jpg') as opened_:
        assert opened_.n_frames == 2
    result = convert.convert(guard, tmp_path / 'phone.jpg', convert.Options('png'))
    assert result.notes == notes and opened(result.path).size == (120, 80)


def _box(kind: bytes, body: bytes) -> bytes:
    return (8 + len(body)).to_bytes(4, 'big') + kind + body


@pytest.mark.parametrize('listed, picture_, extra', [
    (b'auxCurn:com:apple:photo:2020:aux:hdrgainmap', b'', True), (b'infe....tmap', b'', True), (b'infe....hvc1', b'', False),
    (b'infe....av01', b'any four letters: tmap', False)])
def test_heic_and_avif_can_have_extra_brightness_too(tmp_path, listed, picture_, extra):
    photo = tmp_path / 'photo.heic'
    photo.write_bytes(_box(b'ftyp', b'heic0000') + _box(b'meta', listed) + _box(b'mdat', picture_))
    assert convert.has_extra_brightness(photo) == extra


def test_the_lost_brightness_of_a_heic_is_said(tmp_path, guard):
    source = saved(tmp_path, 'photo.heic', picture(), 'HEIF')
    assert convert.convert(guard, source, convert.Options('jpg')).notes == ()
    with source.open('ab') as handle:
        handle.write(_box(b'free', b'urn:com:apple:photo:2020:aux:hdrgainmap'))
    assert convert.convert(guard, source, convert.Options('jpg')).notes == ('no_hdr',)


def test_the_longest_side_is_only_ever_made_smaller(tmp_path, guard):
    source = saved(tmp_path, 'wide.png', picture((200, 100)), 'PNG')
    assert opened(convert.convert(guard, source, convert.Options('png', side=50)).path).size == (50, 25)
    assert opened(convert.convert(guard, source, convert.Options('png', side=4000)).path).size == (200, 100)


@pytest.fixture
def noisy(tmp_path):
    return saved(tmp_path, 'noise.png', Image.effect_noise((400, 300), 60).convert('RGB'), 'PNG')


@pytest.mark.parametrize('target', TARGETS)
def test_a_largest_size_is_kept(guard, noisy, target):
    free = convert.convert(guard, noisy, convert.Options(target, level='high'))
    limit = free.size // 3
    result = convert.convert(guard, noisy, convert.Options(target, level='high', limit=limit))
    assert result.path.stat().st_size <= limit and set(result.notes) <= {'lower_quality', 'shrunk'} and result.notes


def test_quality_is_lowered_before_the_picture_is_made_smaller(guard, noisy):
    low = len(convert.encode(convert.load(noisy)[0], 'jpg', convert.LOWEST, None, None))
    result = convert.convert(guard, noisy, convert.Options('jpg', level='high', limit=low * 2))
    assert result.notes == ('lower_quality',) and (result.width, result.height) == (400, 300)
    result = convert.convert(guard, noisy, convert.Options('jpg', limit=low // 2))
    assert result.notes == ('shrunk',) and result.width < 400 and result.size <= low // 2


def test_a_limit_nothing_fits(guard, noisy):
    with pytest.raises(convert.ImageError, match='noise.png'):
        convert.convert(guard, noisy, convert.Options('jpg', limit=20))
    assert not list(guard.folder('Images').glob('*'))


def test_details_too_large_for_the_format_are_left_out_and_said(tmp_path, guard):
    exif = Image.Exif()
    exif[270] = 'x' * 70_000
    source = saved(tmp_path, 'full.png', picture(), 'PNG', exif=exif.tobytes())
    result = convert.convert(guard, source, convert.Options('jpg'))
    assert result.notes == ('no_details',)


def test_nothing_is_written_over(tmp_path, guard):
    source = saved(tmp_path, 'twice.png', picture(), 'PNG')
    one = convert.convert(guard, source, convert.Options('jpg')).path
    two = convert.convert(guard, source, convert.Options('jpg')).path
    assert one != two and one.exists() and two.exists()


@pytest.mark.parametrize('name, data', [('bad.jpg', b'nonsense'), ('empty.png', b''), ('cut.heic', b'\0\0\0\x18ftypheic')])
def test_a_file_that_is_no_picture_is_said_so(tmp_path, guard, name, data):
    (tmp_path / name).write_bytes(data)
    with pytest.raises(convert.ImageError, match=name):
        convert.info(tmp_path / name)
    with pytest.raises(convert.ImageError, match=name):
        convert.convert(guard, tmp_path / name, convert.Options('jpg'))


def test_half_a_picture_is_refused(tmp_path, guard):
    data = io.BytesIO()
    Image.effect_noise((200, 200), 60).save(data, 'JPEG')
    (tmp_path / 'half.jpg').write_bytes(data.getvalue()[:len(data.getvalue()) // 2])
    with pytest.raises(convert.ImageError, match='half.jpg'):
        convert.convert(guard, tmp_path / 'half.jpg', convert.Options('png'))


def looks(path) -> tuple[int, int, int]:
    """The colour in the middle, as an ordinary screen shows it."""
    with Image.open(path) as made:
        profile, seen = made.info.get('icc_profile'), made.convert('RGB')
    if profile:
        seen = ImageCms.profileToProfile(seen, ImageCms.ImageCmsProfile(io.BytesIO(profile)), ImageCms.createProfile('sRGB'))
    return seen.getpixel((seen.width // 2, seen.height // 2))


@pytest.mark.parametrize('target', TARGETS)
@pytest.mark.parametrize('kind, name', [('HEIF', 'p3.heic'), ('AVIF', 'p3.avif')])
def test_wide_colours_that_are_only_said_by_number_stay(kind, name, target, tmp_path, guard):
    """A phone's colours (Display P3) without a colour profile: the same numbers mean a duller colour in an ordinary picture."""
    path = tmp_path / name
    seen = Image.new('RGB', (64, 64), (200, 90, 60))
    if kind == 'HEIF':
        seen.save(path, kind, quality=95, color_primaries=12, transfer_characteristics=13, matrix_coefficients=6, full_range_flag=1)
    else:
        seen.save(path, kind, quality=95)
        data = path.read_bytes()
        at = data.index(b'colrnclx') + 8
        path.write_bytes(data[:at] + b'\0\x0c' + data[at + 2:])
    made = convert.convert(guard, path, convert.Options(target, 'high'))
    assert looks(made.path) == pytest.approx((216, 81, 49), abs=4) and not made.notes      # P3 to sRGB, by the usual matrix


def test_a_picture_for_hdr_screens_says_why_it_looks_dull(tmp_path, guard):
    seen = Image.new('RGB', (64, 64), (150, 160, 100))
    seen.save(tmp_path / 'hdr.heic', 'HEIF', quality=95, color_primaries=9, transfer_characteristics=16, matrix_coefficients=9, full_range_flag=1)
    assert convert.convert(guard, tmp_path / 'hdr.heic', convert.Options('png')).notes == ('hdr_colours',)
    seen.save(tmp_path / 'usual.heic', 'HEIF', quality=95)
    made = convert.convert(guard, tmp_path / 'usual.heic', convert.Options('png'))
    with Image.open(made.path) as opened:
        assert made.notes == () and not opened.info.get('icc_profile')


def test_a_dark_grey_of_16_bits_stays_dark(tmp_path, guard):
    import struct
    for value, grey in ((200, 0), (2570, 10), (51400, 200)):
        Image.frombytes('I;16', (16, 16), struct.pack('<H', value) * 256).save(tmp_path / f'{value}.png')
        with Image.open(convert.convert(guard, tmp_path / f'{value}.png', convert.Options('png')).path) as made:
            assert made.getpixel((8, 8)) == pytest.approx(grey, abs=1)
