"""Details in places of a picture or a film where hardly any program shows them, and what may stay."""
import struct

import pytest
from PIL import Image

from tools.private_info import logic, pictures
from tools.private_info.tests import samples

PERSON = samples.PERSON.encode()
SAY = b'\0\0\0\0en\0' + PERSON + b'\0by ' + PERSON + b'\0'


@pytest.fixture
def guard(ctx, tmp_path):
    return ctx.guard(tmp_path / 'Output')


def cleaned(guard, path) -> bytes:
    """The copy: something was found, nothing is left of it, and the picture is the same."""
    before = path.read_bytes()
    assert logic.read(path).findings
    made = logic.save(guard, path)
    data = made.read_bytes()
    assert not logic.read(made).findings and path.read_bytes() == before
    assert pictures.pixels(data) == pictures.pixels(before)
    return data


@pytest.mark.parametrize('name', ['phone.jpg', 'phone.heic', 'phone.png', 'phone.avif'])
@pytest.mark.parametrize('maker, rights', [('Apple', 'Copyright Apple Inc., 2022'), ('Google', 'Copyright (c) 2016 Google Inc.')])
def test_the_colour_profile_of_a_phone_names_its_maker_and_the_photo_can_be_cleaned(name, maker, rights, tmp_path, guard):
    details = Image.Exif()
    details.load(samples.exif())
    details[271] = maker
    path = tmp_path / name
    kind = {'.heic': 'HEIF', '.avif': 'AVIF', '.jpg': 'JPEG', '.png': 'PNG'}[path.suffix]
    pictures._register_heif()
    colours = samples.profile('Display P3', rights)
    samples.plain().save(path, kind, exif=details.tobytes(), icc_profile=colours)
    assert any(one.kind == 'device' and one.says == maker for one in logic.read(path).findings)
    data = cleaned(guard, path)
    assert samples.CAMERA.encode() not in data and PERSON not in data
    if name != 'phone.png':             # (packed there)
        assert rights.encode('utf-16-be') in data


def test_a_name_in_the_colour_profile_is_no_excuse(tmp_path, guard):
    """Only the maker may be in it: who made the picture is still looked for in all of the copy."""
    samples.plain().save(tmp_path / 'own.jpg', exif=samples.exif(), icc_profile=samples.profile('Mine', samples.PERSON))
    with pytest.raises(logic.PrivateError, match=samples.PERSON):
        logic.save(guard, tmp_path / 'own.jpg')


@pytest.mark.parametrize('where, new', [
    (['meta', 'iprp', 'ipco'], samples.box(b'udes', SAY)), (['meta', 'iprp', 'ipco'], samples.box(b'cdtm', b'\0' * 4 + PERSON)),
    (['meta', 'iprp', 'ipco'], samples.box(b'uuid', b'0123456789abcdef' + PERSON)),
    (['meta'], samples.box(b'CAMx', PERSON)), (['mdat'], PERSON), ([], samples.box(b'free', PERSON))])
@pytest.mark.parametrize('name', ['still.heic', 'still.avif'])
def test_an_heic_says_nothing_outside_the_usual_places(where, new, name, tmp_path, guard):
    pictures._register_heif()
    path = tmp_path / name
    samples.plain((128, 96)).save(path, 'HEIF' if name.endswith('heic') else 'AVIF')
    assert not logic.read(path).findings
    whole = path.read_bytes()
    path.write_bytes(samples.put_in(whole, [one.encode() for one in where], new) if where else whole + new)
    assert PERSON not in cleaned(guard, path)


def test_a_moving_avif_does_not_tell_when_it_was_made(tmp_path, guard):
    path = tmp_path / 'moving.avif'
    frames = [samples.plain((64, 48)).rotate(90 * turn) for turn in range(4)]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=100)
    assert 'date' in {one.kind for one in logic.read(path).findings}
    data = cleaned(guard, path)
    for name in (b'mvhd', b'tkhd', b'mdhd'):
        at = data.index(name) + 4
        assert not any(data[at + 4:at + (20 if data[at] else 12)])
    path.write_bytes(samples.put_in(data, [b'moov', b'trak'], samples.box(b'udta', samples.box(b'\xa9xyz', samples.PLACE.encode()))))
    assert samples.PLACE.encode() not in cleaned(guard, path)


def test_a_bmp(tmp_path, guard):
    plain = tmp_path / 'plain.bmp'
    for made in (samples.plain((33, 20)), samples.plain((33, 20)).convert('P'), samples.plain((33, 20)).convert('1')):
        made.save(plain)
        assert not logic.read(plain).findings
        data = plain.read_bytes()
        (start,) = struct.unpack('<I', data[10:14])
        photo = samples.picture(tmp_path, 'photo.jpg').read_bytes()
        between = data[:10] + struct.pack('<I', start + len(PERSON)) + data[14:start] + PERSON + data[start:]
        for number, changed in enumerate((data + PERSON, data + photo, between, data[:6] + b'ABCD' + data[10:])):
            path = tmp_path / f'{made.mode}{number}.bmp'
            path.write_bytes(changed)
            left = cleaned(guard, path)
            assert PERSON not in left and samples.CAMERA.encode() not in left and int.from_bytes(left[2:6], 'little') == len(left)


def test_a_moving_webp_keeps_only_its_pictures(tmp_path, guard):
    path = tmp_path / 'moving.webp'
    frames = [samples.plain((64, 48)).rotate(90 * turn) for turn in range(3)]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=100, lossless=True)
    assert not logic.read(path).findings
    data = path.read_bytes()
    at = data.index(b'ANMF')
    size = int.from_bytes(data[at + 4:at + 8], 'little')
    exif = samples.exif()
    exif += bytes(len(exif) & 1)
    extra = b'EXIF' + struct.pack('<I', len(exif)) + exif
    data = data[:at + 4] + struct.pack('<I', size + len(extra)) + data[at + 8:at + 8 + size] + extra + data[at + 8 + size:]
    path.write_bytes(data[:4] + struct.pack('<I', len(data) - 8) + data[8:])
    assert PERSON not in cleaned(guard, path)


def test_parts_that_are_longer_than_they_should_be(tmp_path, guard):
    import zlib
    samples.plain().save(tmp_path / 'a.png', dpi=(72, 72))
    data = (tmp_path / 'a.png').read_bytes()
    at = data.index(b'pHYs')
    body = b'pHYs' + data[at + 4:at + 13] + PERSON
    (tmp_path / 'a.png').write_bytes(data[:at - 4] + struct.pack('>I', 9 + len(PERSON)) + body + struct.pack('>I', zlib.crc32(body)) + data[at + 17:])
    assert PERSON not in cleaned(guard, tmp_path / 'a.png')
    samples.plain().convert('CMYK').save(tmp_path / 'b.jpg')
    data = (tmp_path / 'b.jpg').read_bytes()
    at = data.index(b'Adobe')
    size = int.from_bytes(data[at - 2:at], 'big')
    (tmp_path / 'b.jpg').write_bytes(data[:at - 2] + (size + len(PERSON)).to_bytes(2, 'big') + data[at:at + size - 2] + PERSON + data[at + size - 2:])
    assert PERSON not in cleaned(guard, tmp_path / 'b.jpg')
    frames = [samples.plain(), samples.plain().rotate(180)]
    frames[0].save(tmp_path / 'c.gif', save_all=True, append_images=frames[1:], loop=0)
    data = (tmp_path / 'c.gif').read_bytes()
    at = data.index(b'NETSCAPE2.0') + 15
    (tmp_path / 'c.gif').write_bytes(data[:at] + bytes([len(PERSON)]) + PERSON + data[at:])
    assert PERSON not in cleaned(guard, tmp_path / 'c.gif')


def test_theora_from_an_ogg_file_brings_its_words_along(tmp_path, guard):
    from conftest import ffmpeg
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=size=160x90:rate=10:duration=1', '-c:v', 'libtheora', '-metadata:s:v', f'ARTIST={samples.PERSON}', tmp_path / 'old.ogv')
    path = tmp_path / 'film.mkv'
    ffmpeg('-i', tmp_path / 'old.ogv', '-c', 'copy', '-map_metadata', '-1', '-fflags', '+bitexact', path)
    assert PERSON in path.read_bytes()
    report = logic.read(path)
    assert samples.PERSON in {one.says for one in report.findings} and not report.partial
    made = logic.save(guard, path)
    assert PERSON not in made.read_bytes() and not logic.read(made).findings


def test_more_in_the_description_of_subtitles_is_noticed(tmp_path):
    from conftest import ffmpeg
    (tmp_path / 'w.srt').write_text('1\n00:00:00,100 --> 00:00:00,900\nHello\n', 'utf-8')
    path = tmp_path / 'film.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=size=160x90:rate=10:duration=1', '-i', tmp_path / 'w.srt', '-pix_fmt', 'yuv420p', '-c:s', 'mov_text',
           '-map_metadata', '-1', '-fflags', '+bitexact', path)
    assert not logic.read(path).findings
    data = path.read_bytes()
    at = data.index(b'ftab')                    # its box gets another name, and is then one that nobody knows
    path.write_bytes(data[:at] + b'CAMx' + data[at + 4:])
    assert logic.read(path).findings


def test_a_long_animation_is_compared_without_keeping_it_in_memory(tmp_path):
    frames = [Image.new('L', (400, 300), 6 * number) for number in range(40)]
    frames[0].save(tmp_path / 'long.gif', save_all=True, append_images=frames[1:], duration=50)
    data = (tmp_path / 'long.gif').read_bytes()
    kept = pictures.pixels(data)
    assert len(kept) == 40 and len({one[2] for one in kept}) == 40
    assert sum(len(one[2]) for one in kept) < 400 * 300
