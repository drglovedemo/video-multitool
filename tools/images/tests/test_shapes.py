"""Cutting to a shape: which part stays, the new file, and the frame on the page."""
import io

import pytest
from PIL import ExifTags, Image
from PySide6.QtCore import QPoint, Qt

from core import safety
from tools.images import convert, shapes, texts, texts_es_mx
from tools.images.tests.test_convert import SRGB, blue, camera, guard, opened, picture, saved  # noqa: F401 (guard: a fixture)
from tools.images.tests.test_page import page, settle  # noqa: F401 (page: a fixture)
from tools.images.ui import RESULT, ImagesPage, usable


@pytest.mark.parametrize('size', [(500, 342), (1920, 1080), (1080, 1920), (1000, 1000), (4000, 30), (1, 1), (1, 9)])
@pytest.mark.parametrize('key', shapes.SHAPES)
@pytest.mark.parametrize('place', [0, 0.5, 1])
def test_the_part_is_inside_and_as_large_as_it_can_be(size, key, place):
    left, top, right, bottom = shapes.part(size, key, place) or (0, 0, *size)
    assert 0 <= left < right <= size[0] and 0 <= top < bottom <= size[1]
    assert right - left == size[0] or bottom - top == size[1]           # only one side is cut
    across, down = shapes.SHAPES[key]
    if min(size) > 100:
        assert abs((right - left) - (bottom - top) * across / down) <= max(1, across / down)


def test_where_the_part_lies():
    assert shapes.part((500, 342), '1:1', 0) == (0, 0, 342, 342)
    assert shapes.part((500, 342), '1:1') == (79, 0, 421, 342)
    assert shapes.part((500, 342), '1:1', 1) == (158, 0, 500, 342)
    assert shapes.part((342, 500), '1:1', 1) == (0, 158, 342, 500)
    assert shapes.part((1920, 1080), '16:9') is None and shapes.part((500, 342), '') is None


def test_every_shape_has_words():
    assert list(texts.SHAPES) == list(shapes.SHAPES) == list(texts_es_mx.SHAPES)


@pytest.mark.parametrize('target', convert.FORMATS)
def test_a_wide_picture_becomes_a_square(tmp_path, guard, target):          # noqa: F811
    source = saved(tmp_path, 'wide.png', picture((160, 90)), 'PNG')
    before = source.read_bytes()
    for place, is_blue in ((0, True), (1, False)):                      # the left half is blue
        result = convert.convert(guard, source, convert.Options(target, shape='1:1', place=place))
        made = opened(result.path).convert('RGB')
        assert made.size == (90, 90) == (result.width, result.height) and 'cut' in result.notes
        assert blue(made.getpixel((10 if is_blue else 80, 45))) is is_blue
    assert source.read_bytes() == before


def test_the_side_length_is_of_the_cut_picture(tmp_path, guard):            # noqa: F811
    source = saved(tmp_path, 'wide.png', picture((1600, 900)), 'PNG')
    assert opened(convert.convert(guard, source, convert.Options('jpg', side=500, shape='1:1')).path).size == (500, 500)


def test_a_turned_photo_is_cut_as_it_is_seen(tmp_path, guard):              # noqa: F811
    source = saved(tmp_path, 'photo.jpg', picture((160, 90)), 'JPEG', exif=camera(orientation=6), icc_profile=SRGB, quality=95)
    made = opened(convert.convert(guard, source, convert.Options('jpg', 'high', shape='1:1', place=0)).path)
    assert made.size == (90, 90) and blue(made.getpixel((45, 5)))       # upright its upper half is blue
    exif = made.getexif()
    assert exif[271] == 'Made Up Camera' and exif.get_ifd(0x8769)[36867] == '2001:02:03 04:05:06' and exif.get_ifd(0x8825)[1] == 'N'
    assert made.info['icc_profile'] == SRGB


def with_small_picture() -> bytes:
    """Camera details as cameras write them: with a small copy of the whole picture behind them."""
    small = io.BytesIO()
    picture((16, 9)).save(small, 'JPEG')
    data = bytearray(camera()[6:])
    order = 'little' if data[:2] == b'II' else 'big'
    first = int.from_bytes(data[4:8], order)
    link = first + 2 + 12 * int.from_bytes(data[first:first + 2], order)
    data += b'\0' * (len(data) % 2)
    data[link:link + 4] = len(data).to_bytes(4, order)
    at = len(data) + 2 + 2 * 12 + 4
    data += (2).to_bytes(2, order)
    for tag, value in ((513, at), (514, len(small.getvalue()))):
        data += tag.to_bytes(2, order) + (4).to_bytes(2, order) + (1).to_bytes(4, order) + value.to_bytes(4, order)
    return convert.EXIF_HEAD + bytes(data) + b'\0\0\0\0' + small.getvalue()


def test_the_small_picture_among_the_details_goes(tmp_path, guard):         # noqa: F811
    source = saved(tmp_path, 'photo.jpg', picture((160, 90)), 'JPEG', exif=with_small_picture())
    assert opened(source).getexif().get_ifd(ExifTags.IFD.IFD1).get(514)                 # it is there before
    made = opened(convert.convert(guard, source, convert.Options('jpg', shape='1:1')).path)
    assert not made.getexif().get_ifd(ExifTags.IFD.IFD1) and made.info['exif'].count(b'\xff\xd8') == 0
    assert made.getexif()[271] == 'Made Up Camera'


@pytest.mark.parametrize('mode', ['RGB', 'RGBA', 'L', 'LA', 'P', '1', 'I;16', 'CMYK'])
@pytest.mark.parametrize('profile', [None, SRGB])
def test_the_small_picture_for_the_screen(tmp_path, mode, profile):
    made = picture((400, 200)).convert('L').convert('I;16') if mode == 'I;16' else picture((400, 200), mode)
    source = saved(tmp_path, 'in.tif', made, 'TIFF', **({'icc_profile': profile} if profile else {}))
    assert convert.preview(source, 100).size == (100, 50)


# ----- the page -----
def wide_ones(tmp_path):
    return [saved(tmp_path, f'{name}.png', picture(size), 'PNG') for name, size in
            (('one', (400, 200)), ('two', (400, 200)), ('square', (200, 200)))]


def framed(qtbot, page, tmp_path):          # noqa: F811
    files = [path.resolve() for path in wide_ones(tmp_path)]
    page.accept_files(files)
    settle(qtbot, page)
    page.shape.choose('1:1')
    qtbot.waitUntil(lambda: page.framer.image is not None, timeout=20_000)
    return files


def test_the_frame_is_there_only_with_a_shape(qtbot, tmp_path, page):       # noqa: F811
    page.shape.choose('1:1')
    assert not page.framing.isVisibleTo(page)               # no picture yet
    page.shape.choose('')
    framed(qtbot, page, tmp_path)
    assert page.framing.isVisibleTo(page) and page.framed_name.text() == 'one.png' and page.framed_hint.text() == texts.FRAME_DRAG
    page.shape.choose('')
    assert not page.framing.isVisibleTo(page)


def test_each_picture_keeps_its_own_frame(qtbot, tmp_path, page):           # noqa: F811
    one, two, square = framed(qtbot, page, tmp_path)
    page.resize(1100, 700)
    qtbot.wait(300)
    middle = page.framer.frame_rect().center().toPoint()
    qtbot.mousePress(page.framer, Qt.MouseButton.LeftButton, pos=middle)
    qtbot.mouseMove(page.framer, middle + QPoint(5000, 0))
    qtbot.mouseRelease(page.framer, Qt.MouseButton.LeftButton, pos=middle + QPoint(5000, 0))
    assert (page.rows[one].place, page.rows[two].place) == (1.0, 0.5)
    page.rows[two].item.setSelected(True)
    qtbot.waitUntil(lambda: page.framed_name.text() == 'two.png' and page.framer.image is not None)
    qtbot.keyClick(page.framer, Qt.Key.Key_Left, Qt.KeyboardModifier.ShiftModifier)
    assert page.rows[two].place == 0.4 and page.rows[one].place == 1.0
    page.tree.clearSelection()
    page.rows[square].item.setSelected(True)
    assert page.framed_hint.text() in (texts.READING, texts.FRAME_FITS) and not page.framer.movable()
    page.start()
    settle(qtbot, page)
    folder = safety.output_folder() / 'Images'
    made = {path.stem: opened(path).convert('RGB') for path in folder.iterdir()}
    assert {picture_.size for picture_ in made.values()} == {(200, 200)}
    assert not blue(made['one'].getpixel((5, 100))) and blue(made['two'].getpixel((5, 100)))
    assert 'cut' not in page.rows[square].result.notes
    assert texts.NOTES['cut'].format(width=200, height=200) in page.rows[one].item.text(RESULT)


def test_another_frame_can_be_made_and_the_first_is_not_made_twice(qtbot, tmp_path, page):      # noqa: F811
    one, _two, square = framed(qtbot, page, tmp_path)
    page.start()
    settle(qtbot, page)
    assert not page.pending() or not page.main.isEnabled()
    page._placed(0.9)
    assert page.pending() == [page.rows[one]] and page.main.text() == texts.CONVERT_ONE
    page._placed(0.5)
    assert not page.main.isEnabled()
    page.shape.choose('')
    assert page.rows[square] not in page.pending()          # it was not cut: the same file as without a shape


def test_the_shape_is_remembered_but_not_an_unknown_one(qtbot, ctx, page):  # noqa: F811
    page.shape.choose('16:9')
    again = ImagesPage(ctx)
    qtbot.addWidget(again)
    assert again.options().shape == '16:9'
    assert usable({'shape': '5:1'})['shape'] == ''


def test_a_picture_that_cannot_be_shown_says_so(qtbot, tmp_path, page):     # noqa: F811
    files = wide_ones(tmp_path)[:1]
    page.accept_files(files)
    settle(qtbot, page)
    files[0].write_bytes(b'broken since')
    page.shape.choose('1:1')
    qtbot.waitUntil(lambda: page.framed_hint.text() == texts.NOT_READABLE.format(name='one.png'), timeout=20_000)
