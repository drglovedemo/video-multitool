"""Pulling a tab in the bar at the top as real Windows does it: the messages of the mouse and the keyboard, on the invisible desktop
(``perf/hidden_desktop.py``) at 100, 150 and 200 %. Nothing is seen or heard, and the mouse of the person at the computer is not touched."""
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = [pytest.mark.gui, pytest.mark.skipif(os.name != 'nt', reason='Windows only')]

CHECK = r"""
import ctypes, json, os, sys, traceback
from ctypes import wintypes
out, root, pictures = sys.argv[1:]
sys.path.insert(0, root)
found = {}
try:
    from design import silent
    assert silent.mute()
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QMenu
    app = QApplication([])
    from core import fonts, motion, theme
    from core.style import AppStyle
    fonts.load(); app.setStyle(AppStyle()); theme.apply('dark')
    from app import bars, titlebar
    from app.window import MainWindow
    window = MainWindow(lazy=True)
    window.resize(1300, 640)
    window.show()
    QTest.qWait(400)
    user = ctypes.WinDLL('user32', use_last_error=True)
    user.SendMessageW.restype = ctypes.c_ssize_t
    user.SendMessageW.argtypes = user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
    user.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    user.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    ratio, tabs, handle = window.devicePixelRatioF(), window.tabs, int(window.winId())
    found['ratio'] = ratio
    MOVED, DOWN, UP, RIGHT_DOWN, RIGHT_UP = 0x0200, 0x0201, 0x0202, 0x0204, 0x0205

    def at(x, y):                                       # px of the window's contents, as Windows counts
        place = tabs.mapTo(window, QPoint(x, y))
        return round(place.x() * ratio), round(place.y() * ratio)

    def packed(x, y):
        return (y & 0xFFFF) << 16 | x & 0xFFFF

    def mouse(message, x, y, wait=15):
        user.PostMessageW(handle, message, 1 if message in (MOVED, DOWN) else 2 if message == RIGHT_DOWN else 0, packed(*at(x, y)))
        QTest.qWait(wait)

    def key(code, message=0x0100):
        user.PostMessageW(handle, message, code, 0x00010001 if message == 0x0100 else 0xC0010001)
        QTest.qWait(40)

    def hit(x, y):
        point = wintypes.POINT(*at(x, y))
        user.ClientToScreen(handle, ctypes.byref(point))
        code = user.SendMessageW(handle, 0x0084, 0, packed(point.x, point.y))
        return next((name for name, number in titlebar.HT.items() if number == code), code)

    def place():
        rect = wintypes.RECT(); user.GetWindowRect(handle, ctypes.byref(rect))
        return [rect.left, rect.top, rect.right, rect.bottom]

    def order():
        return [window._places[number].id for number in tabs.line]

    def button(page):
        return next(tabs.pages[number].button for number in tabs.line if window._places[number].id == page)

    def picture(name):
        window.grab().copy(0, 0, round(1300 * ratio), round(90 * ratio)).save(os.path.join(pictures, f'{name} {round(100 * ratio)}.png'))

    def rest():
        for _ in range(200):
            QTest.qWait(10)
            if motion.at_rest() and not tabs.mark_moves():
                return
    standard, home = order(), place()
    found['standard'] = standard
    # ----- a click with a shaky hand -----  (at 200 % the screen is too narrow for all: the last ones stand in More)
    seen = [window._places[number].id for number in tabs.seen_line()]
    pulled = seen[-1]
    last, middle = button(pulled), bars.BAR.top(48) + 16
    x = last.x() + 30
    mouse(MOVED, x, middle); mouse(DOWN, x, middle, 60)
    found['open on the press'] = window.current_id() == pulled
    for dx, dy in ((3, 0), (5, 2), (-4, -3), (0, 9)):
        mouse(MOVED, x + dx, middle + dy)
    mouse(UP, x + 3, middle, 60)
    found['shaky click'] = order() == standard and place() == home
    # ----- pulled to the front, step by step -----
    rest(); mouse(DOWN, x, middle, 60)
    followed, steps = [], 12
    for step in range(1, steps + 1):
        spot = round(x + (30 - x) * step / steps)
        mouse(MOVED, spot, middle)
        if step == steps // 2:
            rest(); picture('pulled'); followed.append(abs(last.x() - (spot - 30)))
    found['under the hand'] = followed
    found['captured'] = place() == home and order()[0] == pulled
    mouse(UP, 30, middle, 30); rest(); picture('let go')
    found['at the front'] = order() == [pulled, *(page for page in standard if page != pulled)] and last.x() == bars.BAR.left
    found['saved'] = window.settings.get('tab_order')['bar'] == order()
    found['window stays'] = place() == home
    # ----- Esc, as Windows sends it -----
    before = order()
    second = button(before[3]); x = second.x() + 25
    mouse(DOWN, x, middle, 60); mouse(MOVED, x - 60, middle); mouse(MOVED, 40, middle)
    found['pulled again'] = order() != before
    key(0x1B); rest()
    found['Esc'] = order() == before
    mouse(MOVED, 300, middle); mouse(UP, 300, middle, 40); key(0x1B, 0x0101)
    found['after Esc'] = order() == before and tabs.keyboardGrabber() is None and place() == home
    # ----- let go far below -----
    mouse(DOWN, x, middle, 60); mouse(MOVED, x - 60, middle); mouse(MOVED, 40, middle); mouse(MOVED, 40, 300); mouse(UP, 40, 300, 40); rest()
    found['far away'] = order() == before and place() == home
    # ----- what moves the window -----
    end = tabs.groups()[0][-1].geometry().right()
    found['hits'] = [hit(button(before[0]).x() + 5, middle), hit(end - 3, middle), hit(end + 40, middle)]
    # ----- the right-click menu, by mouse and by keyboard -----
    def menu():
        return [open_ for open_ in app.topLevelWidgets() if isinstance(open_, QMenu) and open_.isVisible()]
    opened = window.current_id()
    x = button(before[2]).x() + 25
    mouse(MOVED, x, middle); mouse(RIGHT_DOWN, x, middle); mouse(RIGHT_UP, x, middle, 200)
    first = menu()
    found['right click'] = [action.text() for action in first[0].actions() if not action.isSeparator()] if first else None
    found['opens no page'] = window.current_id() == opened
    if first:
        next(action for action in first[0].actions() if action.text() == 'Move left').trigger(); first[0].close(); rest()
    found['moved left'] = order() == [before[0], before[2], before[1], *before[3:]]
    button(before[2]).setFocus()
    user.PostMessageW(handle, 0x007B, handle, -1)       # what Windows makes of the menu key and of Shift+F10
    QTest.qWait(150)
    found['menu key'] = len(menu()) == 1
    menu()[0].close()
    found['sounds'] = silent.muted_calls
except BaseException:
    found['error'] = traceback.format_exc()
open(out, 'w', encoding='utf-8').write(json.dumps(found))
os._exit(0)
"""


@pytest.mark.parametrize('scale', ['1', '1.5', '2'])
def test_a_tab_is_pulled_on_real_windows(tmp_path, monkeypatch, scale):
    monkeypatch.syspath_prepend(str(ROOT / 'perf'))
    import common
    import hidden_desktop
    pictures = Path(os.environ.get('REAL_PICTURES') or tmp_path)
    env = {name: value for name, value in os.environ.items() if name != 'QT_QPA_PLATFORM'} | common.in_venv(common.VENV)
    env |= {'VIDEO_MULTITOOL_CONFIG': str(tmp_path / 'settings.json'), 'VIDEO_MULTITOOL_INSTANCE': f'tabs-{os.getpid()}-{scale}', 'QT_SCALE_FACTOR': scale,
            'VIDEO_MULTITOOL_MOTION': 'on'}
    (tmp_path / 'settings.json').write_text(json.dumps({'language': 'en', 'output_root': str(tmp_path / 'out'), 'appearance': 'dark'}), 'utf-8')
    program = hidden_desktop.run([common.PYTHON, '-c', CHECK, tmp_path / 'found.json', ROOT, pictures], env, cwd=tmp_path)
    try:
        program.wait(120)
    finally:
        program.terminate()
    found = json.loads((tmp_path / 'found.json').read_text('utf-8'))
    assert 'error' not in found, found['error']
    assert found['ratio'] % float(scale) == 0
    assert found['under the hand'] and max(found['under the hand']) <= 1, 'the tab is where the mouse is'
    assert found['hits'] == ['client', 'client', 'caption'], 'a tab is no part of the title bar, the empty room is'
    assert found['right click'] == ['Move left', 'Move right', 'Move to the front', 'Put under Extras', 'Standard order']
    wrong = [name for name in ('open on the press', 'shaky click', 'captured', 'at the front', 'saved', 'window stays', 'pulled again', 'Esc', 'after Esc',
                               'far away', 'opens no page', 'moved left', 'menu key') if not found[name]]
    assert wrong == [] and found['sounds'] == 0, found
