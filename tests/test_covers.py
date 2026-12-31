"""Any picture as a cover (core/tags/pictures.py): JPG and PNG stay byte for byte, others are made into one, large ones become smaller."""
import io

import pytest
from PIL import Image

from conftest import make_clip
from core import tags
from core.tags import model, pictures


def bytes_of(kind: str, size=(120, 90), mode='RGB', colour=(200, 40, 40), **more) -> bytes:
    if kind in ('HEIF',):
        import pillow_heif
        pillow_heif.register_heif_opener()
    out = io.BytesIO()
    Image.new(mode, size, colour).save(out, kind, **more)
    return out.getvalue()


def opened(cover) -> Image.Image:
    return Image.open(io.BytesIO(cover.data))


@pytest.mark.parametrize('kind', ['JPEG', 'PNG'])
def test_a_jpg_or_png_goes_in_as_it_is(tmp_path, kind):
    data = bytes_of(kind)
    (tmp_path / 'picture').write_bytes(data)                    # what counts is what is in it, not its name
    assert tags.read_cover(tmp_path / 'picture').data == data and tags.cover_of(data).size == (120, 90)
    assert (tmp_path / 'picture').read_bytes() == data


@pytest.mark.parametrize('kind', ['WEBP', 'HEIF', 'AVIF', 'BMP', 'TIFF', 'GIF'])
def test_other_kinds_become_a_jpg(kind):
    cover = tags.cover_of(bytes_of(kind))
    assert cover.kind == 'jpeg' and cover.size == (120, 90)
    red, green, blue = opened(cover).convert('RGB').getpixel((60, 45))
    assert red > 170 and green < 80 and blue < 80


def test_a_picture_with_see_through_parts_stays_so():
    cover = tags.cover_of(bytes_of('WEBP', mode='RGBA', colour=(10, 200, 10, 90), lossless=True))
    assert cover.kind == 'png' and opened(cover).getpixel((5, 5))[3] == 90
    assert tags.cover_of(bytes_of('WEBP', mode='RGBA', colour=(10, 200, 10, 255))).kind == 'jpeg'


def test_a_photo_is_turned_as_its_camera_says():
    exif = Image.Exif()
    exif[274] = 6
    assert tags.cover_of(bytes_of('WEBP', exif=exif)).size == (90, 120)


@pytest.mark.parametrize('kind', ['JPEG', 'PNG', 'WEBP'])
def test_one_that_is_too_large_is_made_smaller(monkeypatch, kind):
    out = io.BytesIO()
    Image.effect_noise((1600, 1200), 90).convert('RGB').save(out, kind)
    monkeypatch.setattr(model, 'MOST_COVER', 300_000)
    assert len(out.getvalue()) > 300_000
    cover = tags.cover_of(out.getvalue())
    wide, high = cover.size
    assert len(cover.data) <= 300_000 and wide / high == pytest.approx(4 / 3, abs=0.02) and wide >= pictures.LEAST_SIDE


def test_what_is_no_picture_or_damaged_is_refused_in_words(tmp_path, monkeypatch):
    whole = bytes_of('WEBP', size=(600, 400))
    for data in (b'', b'nothing', whole[:40], whole[:len(whole) // 2], b'\xff\xd8\xff\xe0 nothing else', b'\x89PNG\r\n\x1a\n'):
        with pytest.raises(tags.BadDetail) as told:
            tags.cover_of(data)
        assert told.value.field == 'cover'
    monkeypatch.setattr(pictures, 'MOST_FILE', 10)
    (tmp_path / 'large.webp').write_bytes(whole)
    with pytest.raises(tags.BadDetail, match='too big'):
        tags.read_cover(tmp_path / 'large.webp')
    with pytest.raises(FileNotFoundError):
        tags.read_cover(tmp_path / 'gone.jpg')


def test_a_picture_that_would_fill_the_memory_is_refused(monkeypatch):
    monkeypatch.setattr(Image, 'MAX_IMAGE_PIXELS', 1000)
    with pytest.raises(tags.BadDetail, match='too big'):
        tags.cover_of(bytes_of('WEBP'))


def test_such_a_cover_is_read_back_from_a_video(tmp_path):
    cover = tags.cover_of(bytes_of('AVIF'))
    new = tags.write(make_clip(tmp_path / 'a.mp4', seconds=1), tmp_path / 'b.mp4', {'cover': cover})
    assert tags.read(new).cover == cover
