"""The app icon: four frames on a black square with round corners, one of them an outline and one grey."""
import struct
import sys

import pytest

from core import theme

SMALL = (16, 20, 24, 32, 40, 48)                # a tray, a taskbar and a list of files, at every display scale
ALL_SIZES = SMALL + (64, 128, 256)
MARGINS = (0, theme.MAC_ICON_MARGIN)


@pytest.mark.parametrize('size', ALL_SIZES)
def test_icon_has_the_right_size_and_fills_its_square(qapp, size):
    image = theme._draw_icon(size)
    assert (image.width(), image.height()) == (size, size)
    for x, y in ((size // 2, 0), (size // 2, size - 1), (0, size // 2), (size - 1, size // 2)):
        assert image.pixelColor(x, y).name() == theme.LOGO_GROUND and image.pixelColor(x, y).alpha() == 255


@pytest.mark.parametrize('size', ALL_SIZES)
def test_the_corners_are_round_and_see_through(qapp, size):
    image, last = theme._draw_icon(size), size - 1
    assert all(image.pixelColor(x, y).alpha() < 60 for x in (0, last) for y in (0, last))
    middle = round(size * 28 / 128 * .5)                            # well inside the curve of a corner of 28 of 128
    assert image.pixelColor(middle, middle).alpha() == 255


@pytest.mark.parametrize('margin', MARGINS)
@pytest.mark.parametrize('size', ALL_SIZES)
def test_the_frames_can_be_told_apart_at_every_size(qapp, size, margin):
    image = theme._draw_icon(size, margin)

    def at(x, y):
        return image.pixelColor(int(size * x), int(size * y)).name()
    low, high = (.33, .67)
    assert at(low, low) == at(high, low) == theme.LOGO_WHITE and at(high, high) == theme.LOGO_GREY
    assert at(low, high) == theme.LOGO_GROUND                       # the third one is only an outline
    assert theme.LOGO_WHITE in {image.pixelColor(x, int(size * high)).name() for x in range(size // 2)}


@pytest.mark.parametrize('margin', MARGINS)
@pytest.mark.parametrize('size', ALL_SIZES)
def test_every_edge_of_a_frame_is_sharp(qapp, size, margin):
    """On whole pixels: across the middle of the frames there are only the logo's own colours, and the picture is even."""
    image, empty = theme._draw_icon(size, margin), round(size * margin)
    edge, side, gap, line = theme._logo_measures(size - 2 * empty)
    assert 2 * (edge + side) + gap == size - 2 * empty and min(edge, gap) >= 2 and side - 2 * line >= 1
    upper, lower = empty + edge + side // 2, empty + edge + side + gap + side // 2
    for y, colours in ((upper, {theme.LOGO_GROUND, theme.LOGO_WHITE}),
                       (lower, {theme.LOGO_GROUND, theme.LOGO_WHITE, theme.LOGO_GREY})):
        assert {image.pixelColor(x, y).name() for x in range(empty, size - empty)} == colours


def test_the_logo_has_no_colour_of_its_own():
    for colour in (theme.LOGO_GROUND, theme.LOGO_WHITE, theme.LOGO_GREY):
        assert colour[1:3] == colour[3:5] == colour[5:7]


def test_app_icon_holds_every_size(qapp):
    sizes = {(s.width(), s.height()) for s in theme.app_icon().availableSizes()}
    assert {(n, n) for n in ALL_SIZES} <= sizes


def test_ico_file_holds_every_size(qapp, tmp_path):
    path = tmp_path / 'app.ico'
    assert theme.save_ico(path)
    data = path.read_bytes()
    reserved, kind, count = struct.unpack('<HHH', data[:6])
    assert (reserved, kind, count) == (0, 1, len(theme.ICO_SIZES))
    sizes = [struct.unpack('<BBBBHHII', data[6 + 16 * i:22 + 16 * i])[0] or 256 for i in range(count)]
    assert sizes == list(theme.ICO_SIZES)
    assert data[data.rindex(b'\x89PNG'):][:4] == b'\x89PNG'           # the 256 px size is stored as PNG


def test_the_corners_of_a_small_picture_are_also_in_its_mask(qapp, tmp_path):
    """Parts of Windows that know no half-transparent pixels use the mask: without it the corners would be black there."""
    path = tmp_path / 'app.ico'
    assert theme.save_ico(path)
    data = path.read_bytes()
    size, *_, length, offset = struct.unpack('<BBBBHHII', data[6:22])
    row = (size + 31) // 32 * 4
    mask = data[offset + length - row * size:offset + length]
    assert size == 16 and mask[0] & 0b10000000 and mask[-row] & 0b10000000      # both left corners
    assert not mask[row * (size // 2)] and not mask[row * (size // 2) + 1]      # nothing is missing in the middle


@pytest.mark.skipif(sys.platform != 'darwin', reason='needs the Mac program iconutil')
def test_icns_file_is_written(qapp, tmp_path):
    path = tmp_path / 'app.icns'
    assert theme.save_icns(path)
    assert path.stat().st_size > 1000 and path.read_bytes()[:4] == b'icns'


def test_the_mac_icon_leaves_an_empty_margin_so_it_does_not_look_too_big(qapp):
    """macOS draws icons about 80 % of the canvas; the Mac Dock and .icns use ``theme.MAC_ICON_MARGIN``."""
    plain, mac = theme._draw_icon(128), theme._draw_icon(128, theme.MAC_ICON_MARGIN)
    edge = round(128 * theme.MAC_ICON_MARGIN)
    assert plain.pixelColor(64, 1).alpha() == 255                       # the normal icon touches the top edge
    assert mac.pixelColor(64, edge - 2).alpha() == 0 and mac.pixelColor(64, edge + 3).alpha() == 255
    assert mac.pixelColor(edge - 2, 64).alpha() == 0 and mac.pixelColor(127 - edge + 2, 64).alpha() == 0
