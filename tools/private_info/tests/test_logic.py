"""Every kind of file: what it tells is found, the copy no longer tells it, and picture and sound are the same."""
import io
import os
from pathlib import Path

import pytest
from PIL import Image, ImageCms

from core import media
from tools.private_info import films, logic, pictures, texts
from tools.private_info.findings import Finding, PrivateError
from tools.private_info.tests import samples

PICTURES = ('photo.jpg', 'photo.png', 'photo.webp', 'photo.heic', 'photo.avif')
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()


@pytest.fixture
def guard(ctx, tmp_path):
    return ctx.guard(tmp_path / 'Output')


def kinds(report):
    return {finding.kind for finding in report.findings}


def words_in(data):
    return [word for word in (samples.PERSON, samples.CAMERA, samples.NOTE, samples.WHEN, samples.PLACE)
            if word.encode() in data or word.encode('utf-16-le') in data]


@pytest.mark.parametrize('name', PICTURES)
def test_a_picture(tmp_path, guard, name):
    source = samples.picture(tmp_path, name)
    before = source.read_bytes()
    report = logic.read(source)
    assert report.picture and {'place', 'device', 'date', 'name'} <= kinds(report)
    made = logic.save(guard, source)
    assert made.parent.name == 'Without private info' and made.name == f'photo (clean){source.suffix}'
    data = made.read_bytes()
    assert not words_in(data) and not logic.read(made).findings
    assert pictures.pixels(data) == pictures.pixels(before)
    assert source.read_bytes() == before
    with Image.open(made) as opened:
        assert not opened.getexif().get_ifd(0x8825) and 272 not in opened.getexif()


@pytest.mark.parametrize('name', ('turned.jpg', 'turned.png', 'turned.webp'))
def test_the_camera_s_turn_stays(tmp_path, guard, name):
    source = samples.picture(tmp_path, name, turn=6)
    made = logic.save(guard, source)
    with Image.open(made) as opened:
        opened.load()
        assert dict(opened.getexif()) == {274: 6}
    assert not logic.read(made).findings


def test_the_colour_profile_stays(tmp_path, guard):
    for name in ('p.jpg', 'p.png', 'p.webp'):
        samples.plain().save(tmp_path / name, exif=samples.exif(), icc_profile=SRGB)
        with Image.open(logic.save(guard, tmp_path / name)) as opened:
            assert opened.info['icc_profile'] == SRGB


def test_what_is_stored_after_the_picture_goes_too(tmp_path, guard):
    for name in ('motion.jpg', 'motion.png', 'motion.webp'):
        source = samples.picture(tmp_path, name)
        source.write_bytes(source.read_bytes() + b'....ftypmp42 and the place ' + samples.PLACE.encode())
        report = logic.read(source)
        assert any(one.says == texts.EXTRA_PICTURES for one in report.findings)
        assert samples.PLACE.encode() not in logic.save(guard, source).read_bytes()


def test_a_phone_photo_with_a_second_picture_inside(tmp_path, guard):
    source = samples.phone_photo(tmp_path / 'phone.jpg')
    with Image.open(source) as opened:
        assert opened.format == 'MPO' and opened.n_frames == 2
    assert samples.SECOND.encode() in source.read_bytes()
    report = logic.read(source)
    assert {'place', 'device', 'date', 'name', 'picture'} <= kinds(report)
    assert texts.PREVIEW_PICTURE not in [one.says for one in report.findings]          # (the second picture is not taken for one)
    made = logic.save(guard, source)
    data = made.read_bytes()
    assert not words_in(data) and samples.SECOND.encode() not in data and not logic.read(made).findings
    assert data.count(b'\xff\xd8\xff') == 1 and data.endswith(b'\xff\xd9')           # one picture, and nothing behind it
    with Image.open(made) as opened, Image.open(source) as was:
        assert opened.format == 'JPEG' and getattr(opened, 'n_frames', 1) == 1 and opened.getexif()[274] == 6
        assert opened.convert('RGB').tobytes() == was.convert('RGB').tobytes()


def test_an_heic_with_two_pictures_keeps_no_details_of_the_second(tmp_path, guard):
    import pillow_heif
    made = pillow_heif.from_pillow(samples.plain())
    made.add_from_pillow(samples.plain((60, 40)))
    for picture in made:
        picture.info['exif'] = samples.exif()
    made.save(tmp_path / 'two.heic')
    with Image.open(tmp_path / 'two.heic') as opened:
        opened.seek(1)
        assert opened.getexif()[315] == samples.PERSON
    data = logic.save(guard, tmp_path / 'two.heic').read_bytes()
    assert not words_in(data) and len(pictures.pixels(data)) == 2


def test_a_box_stored_after_an_heic_goes_too(tmp_path, guard):
    source = samples.picture(tmp_path, 'motion.heic')
    extra = b'a video with the place ' + samples.PLACE.encode()
    source.write_bytes(source.read_bytes() + (len(extra) + 8).to_bytes(4, 'big') + b'mpvd' + extra)
    made = logic.save(guard, source)
    assert samples.PLACE.encode() not in made.read_bytes() and made.stat().st_size == source.stat().st_size


def test_a_very_long_name_keeps_the_word_that_says_it_is_clean(tmp_path, guard):
    # Windows limits the whole path, a Mac only the name itself
    source = tmp_path / f'{"n" * (230 - len(str(tmp_path)) if os.name == "nt" else 240)}.jpg'
    Image.new('RGB', (20, 20), 'red').save(source, comment=b'Made by somebody')
    made = logic.save(guard, source)
    assert made.stem.endswith('n (clean)') and made.suffix == '.jpg'
    assert len(str(made)) <= 253 if os.name == 'nt' else len(made.name) == guard.longest_name(made.parent)
    assert logic.name_of(Path('beach.mov'), 200) == 'beach (clean).mov'


def test_a_moving_gif(tmp_path, guard):
    frames = [samples.plain(), samples.plain().rotate(180)]
    frames[0].save(tmp_path / 'move.gif', save_all=True, append_images=frames[1:], loop=0, duration=80,
                   comment=f'{samples.NOTE} by {samples.PERSON}'.encode())
    made = logic.save(guard, tmp_path / 'move.gif')
    with Image.open(made) as opened:
        assert opened.n_frames == 2 and opened.info['loop'] == 0 and 'comment' not in opened.info
    assert not words_in(made.read_bytes())


def test_a_picture_with_nothing_to_tell(tmp_path):
    for name in ('n.jpg', 'n.png', 'n.webp', 'n.gif', 'n.bmp'):
        samples.plain().save(tmp_path / name)
        assert logic.read(tmp_path / name).findings == ()


@pytest.mark.parametrize('name', ('trip.mp4', 'trip.mov', 'trip.mkv', 'song.mp3', 'song.m4a', 'song.flac', 'song.ogg',
                                  'song.opus', 'song.wav'))
def test_video_and_sound(tmp_path, guard, name):
    source = samples.film(tmp_path, name)
    before = source.read_bytes()
    report = logic.read(source)
    assert not report.picture and 'name' in kinds(report)
    made = logic.save(guard, source)
    assert not words_in(made.read_bytes()), [one for one in logic.read(made).findings]
    assert not logic.read(made).findings
    wanted = [value for number, value in sorted(media.stream_hashes(source).items())]
    got = [value for number, value in sorted(media.stream_hashes(made).items())]
    assert got == wanted[:len(got)] and got
    assert source.read_bytes() == before


def test_chapter_names_and_track_titles_are_listed(tmp_path):
    findings = logic.read(samples.film(tmp_path)).findings
    assert any(one.says == texts.CHAPTERS for one in findings)
    assert any(one.kind == 'text' and samples.PERSON in one.says for one in findings)


def test_the_language_of_a_track_stays(tmp_path, guard):
    made = logic.save(guard, samples.film(tmp_path))
    streams = media.probe(made)['streams']
    assert [s['tags'].get('language') for s in streams if s['codec_type'] == 'audio'] == ['spa']


def test_a_turned_video_stays_turned(tmp_path, guard):
    from conftest import ffmpeg
    plain = samples.film(tmp_path)
    ffmpeg('-display_rotation', '90', '-i', plain, '-map', '0', '-c', 'copy', tmp_path / 'turned.mp4')
    made = logic.save(guard, tmp_path / 'turned.mp4')
    assert films._turn(media.probe(made)['streams'][0]) == films._turn(media.probe(tmp_path / 'turned.mp4')['streams'][0])
    assert films._turn(media.probe(made)['streams'][0])


def test_places_in_a_subtitle_track_are_found_and_the_track_goes(tmp_path, guard):
    from conftest import ffmpeg
    (tmp_path / 'log.srt').write_text('1\n00:00:00,000 --> 00:00:01,000\nGPS (12.3456, -45.6789, 100)\n', encoding='utf-8')
    ffmpeg('-i', samples.film(tmp_path), '-i', tmp_path / 'log.srt', '-map', '0', '-map', '1', '-c', 'copy',
           '-c:s', 'mov_text', tmp_path / 'drone.mp4')
    report = logic.read(tmp_path / 'drone.mp4')
    assert any(one.says == texts.PLACE_TRACK for one in report.findings)
    made = logic.save(guard, tmp_path / 'drone.mp4')
    assert not [s for s in media.probe(made)['streams'] if s['codec_type'] == 'subtitle']
    assert b'12.3456, -45' not in made.read_bytes()


def test_a_copy_that_still_tells_is_not_saved(tmp_path, guard, monkeypatch):
    source = samples.picture(tmp_path, 'photo.jpg')
    data = source.read_bytes()
    real = pictures.clean

    def nothing_cut(path):
        old, cleaned, findings = real(path)
        return (old, data, findings) if path == source else (old, cleaned, findings)
    monkeypatch.setattr(pictures, 'clean', nothing_cut)
    with pytest.raises(PrivateError, match=samples.CAMERA):
        logic.save(guard, source)
    assert not list(guard.folder(logic.FOLDER).iterdir())


def test_old_words_left_anywhere_are_noticed(tmp_path):
    (tmp_path / 'x').write_bytes(b'..' + samples.PERSON.encode('utf-16-le') + b'..')
    assert logic.left_in(tmp_path / 'x', [Finding('name', 'n', samples.PERSON), Finding('text', 't', 'ab')]) == ['n']


def test_a_copy_that_would_look_different_is_not_saved(tmp_path, guard, monkeypatch):
    source = samples.picture(tmp_path, 'photo.png')
    real = pictures.pixels
    seen = iter((1, 2))
    monkeypatch.setattr(pictures, 'pixels', lambda data: (real(data), next(seen)))
    with pytest.raises(PrivateError, match=texts.CHANGED[:20]):
        logic.save(guard, source)


def test_an_heic_s_small_preview_goes_too(tmp_path, guard):
    import pillow_heif
    pillow_heif.register_heif_opener()
    samples.plain((640, 480)).save(tmp_path / 'phone.heic', format='HEIF', thumbnails=[128])
    with Image.open(tmp_path / 'phone.heic') as opened:
        assert opened.info['thumbnails']
    report = logic.read(tmp_path / 'phone.heic')
    assert any(one.says == texts.PREVIEW_PICTURE for one in report.findings)
    made = logic.save(guard, tmp_path / 'phone.heic')
    with Image.open(made) as opened:
        assert not opened.info['thumbnails'] and opened.n_frames == 1
    assert pictures.pixels(made.read_bytes()) == pictures.pixels((tmp_path / 'phone.heic').read_bytes())
    assert not logic.read(made).findings


def test_what_cannot_be_cleaned_is_said(tmp_path):
    samples.plain().save(tmp_path / 'scan.tiff')
    with pytest.raises(PrivateError) as refused:
        logic.read(tmp_path / 'scan.tiff')
    assert str(refused.value) == f'{texts.CANNOT_KIND} {texts.CANNOT_PICTURE}'


@pytest.mark.parametrize('name, data', [('bad.jpg', b'nonsense'), ('cut.png', pictures.PNG_HEAD + b'\0\0'),
                                        ('bad.webp', b'RIFF'), ('bad.heic', b'\0\0\0\x18ftypheic'), ('bad.gif', b'GIF89a')])
def test_a_broken_file_is_said(tmp_path, name, data):
    (tmp_path / name).write_bytes(data)
    with pytest.raises(PrivateError, match=name):
        logic.read(tmp_path / name)


def test_half_a_jpg(tmp_path):
    data = io.BytesIO()
    samples.plain().save(data, 'JPEG')
    (tmp_path / 'half.jpg').write_bytes(data.getvalue()[:400])
    with pytest.raises(PrivateError, match='half.jpg'):
        logic.read(tmp_path / 'half.jpg')


def test_nothing_usable_chosen(tmp_path):
    with pytest.raises(PrivateError):
        logic.choose([tmp_path / 'missing'])
