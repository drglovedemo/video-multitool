"""What only the real Windows platform can show: which part of a window takes a click, what a click becomes, what happens on a window that waits
for an answer, and the title bar of the windows that open from the app. In a program of its own on the invisible desktop
(``perf/hidden_desktop.py``), with Windows' sounds replaced by a counter: nothing is seen or heard. The mouse is played by the messages Windows
would send."""
import json
import os
import sys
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
    from PySide6.QtCore import QEvent, QObject, QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog, QLabel, QMessageBox, QPushButton, QVBoxLayout
    app = QApplication([])
    from core import blocked, fonts, theme, widgets
    from core.style import AppStyle
    fonts.load(); app.setStyle(AppStyle()); theme.apply('dark')
    from app import dialogbar, titlebar
    from app.window import MainWindow
    window = MainWindow(lazy=True)
    window.resize(1000, 640)
    window.show()
    QTest.qWait(400)
    user = ctypes.WinDLL('user32', use_last_error=True)
    user.SendMessageW.restype = ctypes.c_ssize_t
    user.SendMessageW.argtypes = user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
    user.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    user.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user.IsWindowEnabled.argtypes = [wintypes.HWND]
    ratio = window.devicePixelRatioF()
    found['ratio'] = ratio

    def hwnd(widget):
        return int(widget.window().winId())

    def client(widget, where):                          # px of the window's contents, as Windows counts
        place = widget.mapTo(widget.window(), where)
        return round(place.x() * ratio), round(place.y() * ratio)

    def packed(x, y):
        return (y & 0xFFFF) << 16 | x & 0xFFFF

    def hit(widget, x, y):
        point = wintypes.POINT(x, y)
        user.ClientToScreen(hwnd(widget), ctypes.byref(point))
        code = user.SendMessageW(hwnd(widget), 0x0084, 0, packed(point.x, point.y))
        return next((name for name, number in titlebar.HT.items() if number == code), code)

    def mouse(widget, message, x, y):
        user.PostMessageW(hwnd(widget), message, 1 if message == 0x0201 else 0, packed(x, y))

    def click(widget, down, up):
        mouse(widget, 0x0200, *down); mouse(widget, 0x0201, *down); mouse(widget, 0x0202, *up)
        QTest.qWait(60)

    size = wintypes.RECT()
    user.GetClientRect(hwnd(window), ctypes.byref(size))
    # ----- 1: every pixel of the window's buttons and the pages' names -----
    bar, wrong = window.title_bar, []
    for name, button in bar.buttons.items():
        left, top = client(button, QPoint(0, 0))
        right, low = min(size.right, client(button, QPoint(button.width(), 0))[0]) - 1, client(button, QPoint(0, button.height()))[1] - 1
        for x in (left + 1, (left + right) // 2, right):
            for y in (top, top + 1, (top + low) // 2, low):
                if hit(window, x, y) != 'client':
                    wrong.append((name, x, y, hit(window, x, y)))
    for button in window.tabs.groups()[0] + window.tabs.groups()[1]:
        left, top = client(button, QPoint(0, 0))
        for y in range(top + 1, client(button, QPoint(0, button.height()))[1]):
            if hit(window, left + 4, y) != 'client':
                wrong.append((button.words(), y, hit(window, left + 4, y)))
    found['lost pixels'] = wrong
    free = window.tabs.groups()[0][-1].geometry().right() + 12
    x, y = client(window.tabs, QPoint(free, 20))
    found['free room'] = [hit(window, x, 1), hit(window, x, y), hit(window, size.right - 1, size.bottom // 2), hit(window, 0, size.bottom // 2),
                          hit(window, -3, size.bottom // 2), hit(window, size.right // 2, size.bottom + 2)]

    class Count(QObject):
        def __init__(self):
            super().__init__(); self.seen = []
        def eventFilter(self, _obj, event):
            if event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseButtonDblClick):
                self.seen.append(event.type().name)
            return False
    count = Count()
    window.windowHandle().installEventFilter(count)
    # ----- 2 and 3: a click is one press and one release; a page opens on the press; a release beside a button counts -----
    number = [n for n, each in enumerate(window.tabs.pages) if each.section == 'video'][1]
    page = window.tabs.pages[number].button
    middle = client(page, page.rect().center())
    mouse(window, 0x0200, *middle); mouse(window, 0x0201, *middle)
    QTest.qWait(80)
    found['on the press'] = window.tabs.current() == number
    mouse(window, 0x0202, *middle)
    QTest.qWait(80)
    found['after the release'] = [window.tabs.current() == number, page.isChecked(), list(count.seen)]
    clicks, test = [], QPushButton('Test', window)
    test.clicked.connect(lambda: clicks.append(1))
    test.setGeometry(300, 300, 100, 30); test.show(); test.raise_()
    edge = client(test, QPoint(97, 15))
    click(window, edge, client(test, QPoint(106, 15)))
    found['let go beside it'] = len(clicks)
    click(window, edge, client(test, QPoint(140, 15)))
    found['let go far away'] = len(clicks)
    for _ in range(5):
        click(window, edge, edge)
    found['quick clicks'] = len(clicks)
    maximize = bar.buttons['maximize']
    top = client(maximize, QPoint(20, 0))
    click(window, (top[0], 0), (top[0], 0))
    QTest.qWait(500)
    found['maximized by its first pixel'] = window.isMaximized()
    window.showNormal(); QTest.qWait(300)

    # ----- 7 and 8: a question over the window -----
    def look(dialog, name):
        wide, high = dialog.width(), dialog.height()
        rect = wintypes.RECT(); user.GetClientRect(hwnd(dialog), ctypes.byref(rect))
        strip = next(child for child in dialog.children() if isinstance(child, dialogbar.DialogBar))
        close = strip.buttons['close']
        right = min(rect.right, client(close, QPoint(close.width(), 0))[0]) - 1
        told = {'title': strip.title.text(), 'strip': hit(dialog, 40, client(strip, QPoint(0, 20))[1]), 'top': hit(dialog, 60, 1),
                'close': [hit(dialog, right, 0), hit(dialog, right - 10, client(strip, QPoint(0, strip.height() - 1))[1])],
                'beside': [round(wide * ratio) - rect.right - round(dialog.contentsMargins().right() * ratio),
                           round(high * ratio) - rect.bottom - round(dialog.contentsMargins().bottom() * ratio)],
                'inside': all(dialog.rect().adjusted(0, strip.height(), 0, 0).contains(part.geometry())
                              for part in dialog.findChildren(QPushButton) if part.parent() is dialog and part.isVisible())}
        dialog.grab().save(os.path.join(pictures, f'{name} {round(100 * ratio)}.png'))
        found[name] = told
        return close
    before = silent.muted_calls
    box = QMessageBox(QMessageBox.Icon.Question, 'Clear the list?', 'All videos go out of the list.', QMessageBox.StandardButton.Yes |
                      QMessageBox.StandardButton.Cancel, window)
    box.open(); QTest.qWait(300)
    close = look(box, 'question')
    asked, real = [], blocked.show_question
    blocked.show_question = lambda handle: (asked.append(int(handle)), real(handle))
    found['window waits'] = not user.IsWindowEnabled(hwnd(window))
    dealt = user.SendMessageW(hwnd(window), 0x0020, hwnd(window), 0x0201 << 16 | 0xFFFE)
    QTest.qWait(50)
    found['click behind'] = [dealt, asked == [hwnd(window)], app.activeWindow() is box, box.isVisible()]
    found['moved over'] = user.SendMessageW(hwnd(window), 0x0020, hwnd(window), 0x0200 << 16 | 0xFFFE) in (0, 1) and len(asked) == 1
    where = client(close, close.rect().center())
    click(box, where, where)
    found['closed by its button'] = [not box.isVisible(), box.standardButton(box.clickedButton()).name]
    for how in ('Esc', 'Alt+F4'):
        dialog = QDialog(window)
        dialog.setWindowTitle('Details')
        QVBoxLayout(dialog).addWidget(QLabel('Words'))
        dialog.resize(420, 240)
        dialog.open(); QTest.qWait(200)
        if how == 'Esc':
            look(dialog, 'details')
            was = dialog.pos()
            user.SetWindowPos(wintypes.HWND(hwnd(dialog)), None, 200, 200, 0, 0, 0x0001 | 0x0004)
            QTest.qWait(50)
            found['moves'] = dialog.pos() != was
            user.PostMessageW(hwnd(dialog), 0x0100, 0x1B, 0x00010001)
        else:
            user.PostMessageW(hwnd(dialog), 0x0112, 0xF060, 0)
        QTest.qWait(150)
        found[how] = not dialog.isVisible()
    found['window goes on'] = bool(user.IsWindowEnabled(hwnd(window))) and not dialogbar._questions().open
    found['sounds'] = silent.muted_calls - before
except BaseException:
    found['error'] = traceback.format_exc()
open(out, 'w', encoding='utf-8').write(json.dumps(found))
os._exit(0)
"""


@pytest.mark.parametrize('scale', ['1', '1.5', '2'])
def test_clicks_and_windows_as_windows_sees_them(tmp_path, monkeypatch, scale):
    monkeypatch.syspath_prepend(str(ROOT / 'perf'))
    import common
    import hidden_desktop
    pictures = Path(os.environ.get('REAL_PICTURES') or tmp_path)
    env = {name: value for name, value in os.environ.items() if name != 'QT_QPA_PLATFORM'} | common.in_venv(common.VENV)
    env |= {'VIDEO_MULTITOOL_CONFIG': str(tmp_path / 'settings.json'), 'VIDEO_MULTITOOL_INSTANCE': f'real-{os.getpid()}-{scale}', 'QT_SCALE_FACTOR': scale,
            'VIDEO_MULTITOOL_MOTION': 'off'}
    (tmp_path / 'settings.json').write_text(json.dumps({'language': 'en', 'output_root': str(tmp_path / 'out'), 'appearance': 'dark'}), 'utf-8')
    program = hidden_desktop.run([common.PYTHON, '-c', CHECK, tmp_path / 'found.json', ROOT, pictures], env, cwd=tmp_path)
    try:
        program.wait(120)
    finally:
        program.terminate()
    found = json.loads((tmp_path / 'found.json').read_text('utf-8'))
    assert 'error' not in found, found['error']
    assert found['ratio'] % float(scale) == 0
    assert found['lost pixels'] == []
    assert found['free room'] == ['top', 'caption', 'client', 'client', 'left', 'bottom']
    assert found['on the press'] and found['after the release'] == [True, True, ['MouseButtonPress', 'MouseButtonRelease']]
    assert (found['let go beside it'], found['let go far away'], found['quick clicks']) == (1, 1, 6)
    assert found['maximized by its first pixel']
    for name, title, top in (('question', 'Clear the list?', 'caption'), ('details', 'Details', 'top')):      # (a question keeps its size)
        told = found[name]
        assert told['title'] == title and told['strip'] == 'caption' and told['top'] == top and told['close'] == ['client', 'client']
        assert max(map(abs, told['beside'])) <= 2 and told['inside'], told
    assert found['window waits'] and found['click behind'] == [1, True, True, True] and found['moved over']
    assert found['closed by its button'] == [True, 'Cancel']
    assert found['moves'] and found['Esc'] and found['Alt+F4'] and found['window goes on']
    assert found['sounds'] == 0
