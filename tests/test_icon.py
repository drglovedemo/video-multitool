"""The app icon: four frames, one of them outlined in red, on black."""
import struct
import sys

import pytest

from core import theme

ALL_SIZES = (16, 24, 32, 48, 64, 128, 256)


@pytest.mark.parametrize('size', ALL_SIZES)
def test_icon_has_the_right_size_and_fills_its_square(qapp, size):
    image = theme._draw_icon(size)
    assert (image.width(), image.height()) == (size, size)
    for x, y in ((0, 0), (size - 1, size - 1), (size // 2, 1)):
        assert image.pixelColor(x, y).name() == theme.DARK['ground'] and image.pixelColor(x, y).alpha() == 255


@pytest.mark.parametrize('size', ALL_SIZES)
def test_the_frames_can_be_told_apart_at_every_size(qapp, size):
    image = theme._draw_icon(size)

    def at(x, y):
        return image.pixelColor(int(size * x), int(size * y)).name()
    assert at(.3, .3) == at(.7, .3) == theme.DARK['text'] and at(.7, .7) == theme.DARK['edge']
    assert at(.3, .7) == theme.DARK['ground']                       # the third one is only an outline
    colours = {image.pixelColor(x, int(size * .7)).name() for x in range(size // 2)}
    assert theme.DARK['live'] in colours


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
