"""The Mac app's layered icon (packager/mac_icon.py): what lies ready made in git belongs to the design, and both Mac forms take it."""
import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from core import theme
from core import hidden
from packager import mac_icon, recipe

AGAIN = 'after a change of the drawing: gh workflow run Mac --ref <branch> -f what=icon, then put its files in assets/mac-icon'


def pictures(icns: bytes) -> dict[bytes, bytes]:
    found, at = {}, 8
    while at < len(icns):
        size = struct.unpack('>I', icns[at + 4:at + 8])[0]
        found[icns[at:at + 4]] = icns[at + 8:at + size]
        at += size
    return found


def test_the_design_in_git_is_the_one_that_is_drawn():
    there = {path.relative_to(mac_icon.SOURCE).as_posix(): path.read_bytes() for path in mac_icon.SOURCE.rglob('*') if path.is_file()}
    assert there == {name: text.encode() for name, text in mac_icon.files().items()}, 'run: python packager/mac_icon.py'


def test_the_ready_made_files_were_made_from_this_design():
    assert json.loads(mac_icon.PAPER.read_text('utf-8')) == mac_icon.paper(), AGAIN


@pytest.mark.parametrize('name, value', [('GROUND', (('#ffffff', '#000000'),) * 2),
                                         ('LAYERS', {**mac_icon.LAYERS, 'now': (mac_icon.frame(100, 100), mac_icon.INK, .5, .2)})])
def test_a_changed_drawing_is_noticed(monkeypatch, name, value):
    before = mac_icon.paper()['design']
    monkeypatch.setattr(mac_icon, name, value)
    assert mac_icon.paper()['design'] != before


def test_the_ready_made_files_are_whole():
    assert (mac_icon.FOLDER / 'Assets.car').read_bytes()[:8] == b'BOMStore'
    icns = (mac_icon.FOLDER / 'AppIcon.icns').read_bytes()
    assert icns[:4] == b'icns' and struct.unpack('>I', icns[4:8])[0] == len(icns)
    assert {b'ic09', b'ic10'} <= set(pictures(icns))                    # 512 and 1024 px, for large previews on macOS 14 and 15
    for name in mac_icon.MADE:                                          # nothing of the computer they were made on
        assert not re.search(rb'/Users/\w', (mac_icon.FOLDER / name).read_bytes()), name


def test_every_look_has_colours_of_its_own_and_none_is_a_colour():
    document = json.loads(mac_icon.files()['icon.json'])
    assert [group['layers'][0]['name'] for group in document['groups']] == ['now', 'done', 'next']      # from front to back
    for group in document['groups']:
        fills = group['layers'][0]['fill-specializations']
        assert [fill.get('appearance') for fill in fills] == [None, 'dark', 'tinted'] and group['layers'][0]['glass']
    colours = re.findall(r'srgb:([\d.]+),([\d.]+),([\d.]+),', mac_icon.files()['icon.json'])
    assert len(colours) == 13 and all(red == green == blue for red, green, blue in colours)


def test_the_drawing_is_the_logo_four_frames_that_fill_a_square_evenly():
    boxes = {}
    for name in mac_icon.LAYERS:
        path = ET.fromstring(mac_icon.files()[f'Assets/{name}.svg'])[0].get('d')
        boxes[name] = [(int(x), int(y)) for x, y in re.findall(r'M(\d+) (\d+)', path)]
    low, high, corner = mac_icon.NEAR, mac_icon.FAR, mac_icon.CORNER
    assert boxes['done'] == [(low + corner, low), (high + corner, low)] and boxes['next'] == [(high + corner, high)]
    assert boxes['now'][0] == (low + corner, high) and len(boxes['now']) == 2       # an outline: a frame with a hole
    assert high + mac_icon.SIDE == 1024 - low and mac_icon.GAP * 13 / 1024 > 1      # one pixel between two frames at 16 px


def test_git_does_not_leave_the_mac_icon_out():
    """.gitignore has rules against icon files that are made on each computer."""
    for name in (*mac_icon.MADE, 'made.json', 'AppIcon.icon/icon.json'):
        assert hidden.run(['git', 'check-ignore', '-q', str(mac_icon.FOLDER / name)], cwd=recipe.ROOT).returncode == 1, name


def test_the_packaged_mac_app_gets_both_icons():
    assert recipe.info_plist()['CFBundleIconName'] == 'AppIcon' and recipe.MAC_ICON == mac_icon.FOLDER
    assert [(Path(source).name, folder) for source, folder in recipe.mac_icon_datas(True)] == [('Assets.car', '.')]
    assert recipe.mac_icon_datas(False) == []
    spec = (recipe.ROOT / 'packager' / 'video_multitool.spec').read_text('utf-8')
    assert spec.count("recipe.MAC_ICON / 'AppIcon.icns'") == 2 and 'recipe.mac_icon_datas()' in spec


def test_the_packaged_mac_app_leaves_the_dock_icon_to_macos(qapp, monkeypatch):
    monkeypatch.setattr(theme.system, 'IS_MAC', True)
    monkeypatch.setattr(theme.sys, 'frozen', True, raising=False)
    assert theme.dock_icon() is None
    monkeypatch.setattr(theme.sys, 'frozen', False, raising=False)      # from the project folder, else Python's would show
    assert max(size.width() for size in theme.dock_icon().availableSizes()) >= 512
    monkeypatch.setattr(theme.system, 'IS_MAC', False)
    assert theme.dock_icon() is theme.app_icon()


def test_the_start_asks_for_the_dock_icon():
    start = (recipe.ROOT / 'app' / 'main.py').read_text('utf-8')
    assert 'dock_icon()' in start and 'setWindowIcon(app_icon())' not in start
