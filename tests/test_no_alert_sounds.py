"""The app never plays a Windows alert sound. Looked at with the real Windows platform, in a program of its own on the invisible desktop, with Windows'
sound calls replaced by a counter (design/silent.py): the tests here use ``offscreen``, where Qt never makes these sounds."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

CHECK = r"""
import sys, traceback
out, root = sys.argv[1:]
sys.path.insert(0, root)
try:
    from design import silent
    assert silent.mute()
    from PySide6.QtGui import QAccessible, QAccessibleEvent
    from PySide6.QtWidgets import QApplication, QLabel, QMessageBox
    from app import activity
    from core import style
    app = QApplication([])
    app.setStyle(style.AppStyle())
    QAccessible.setActive(True)                 # as when a screen reader or another helper program listens

    def sounds(action):
        before = silent.muted_calls
        action()
        app.processEvents()
        return silent.muted_calls - before

    words = QLabel('Saved 1 file')
    words.show()
    # the counter works: the old way does make a sound
    assert sounds(lambda: QAccessible.updateAccessibility(QAccessibleEvent(words, QAccessible.Event.Alert))) == 1
    assert sounds(lambda: activity.tell_reader(words, 'Saved 1 file')) == 0
    for kind in QMessageBox.Icon:
        box = QMessageBox(kind, 'Title', 'Words', parent=words)
        signed = not box.iconPixmap().isNull()
        assert sounds(box.open) == 0, kind
        assert (not box.iconPixmap().isNull()) == signed, kind      # the sign is still there
        box.close()
    said = 'quiet'
except BaseException:
    said = traceback.format_exc()
open(out, 'w', encoding='utf-8').write(said)
"""


@pytest.mark.skipif(os.name != 'nt', reason='Windows only: a Mac plays no such sounds')
def test_messages_and_boxes_make_no_windows_sound(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / 'perf'))
    import common
    import hidden_desktop
    env = {name: value for name, value in os.environ.items() if name != 'QT_QPA_PLATFORM'} | common.in_venv(common.VENV)
    program = hidden_desktop.run([common.PYTHON, '-c', CHECK, tmp_path / 'said.txt', ROOT], env, cwd=tmp_path)
    program.wait(120)
    assert (tmp_path / 'said.txt').read_text('utf-8') == 'quiet'


def test_no_code_brings_the_sounds_back():
    """These are what plays them; a message for a screen reader goes through ``app.activity.tell_reader``."""
    for folder in ('app', 'core', 'tools'):
        for path in (ROOT / folder).rglob('*.py'):
            if 'tests' not in path.parts:
                code = path.read_text('utf-8')
                for sound in ('QAccessibleEvent(', '.beep(', 'MessageBeep', 'winsound'):
                    assert sound not in code, f'{path.name}: {sound}'
