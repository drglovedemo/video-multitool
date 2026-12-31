"""What only shows when the parts are together: Explorer's entry and the Player's queue, the line about an update beside everything else that
opens at the bottom, setup's four steps under the app's own title bar, menus that are only filled as they open."""
import ctypes
import os
import uuid
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QAbstractSpinBox, QApplication, QComboBox

from app import handover, rightclick, single
from app.setup import texts as setup_texts
from app.update import panel
from app.window import MINIMUM_SIZE, MainWindow
from core import hidden, language, programs, system
from core.playback.outputs import Output
from tests.pages import using
from tests.test_drop_downs import on_screen, turn
from tests.test_layout import _Ready, cut_off, settle

pytestmark = pytest.mark.gui
windows = pytest.mark.skipif(not system.IS_WINDOWS, reason='Windows only')


@pytest.fixture
def window(qtbot, app_look):
    made = MainWindow()
    qtbot.addWidget(made)
    made.resize(*MINIMUM_SIZE)
    made.show()
    qtbot.waitExposed(made)
    return made


# ---------- Explorer's "Add to queue" ----------

def as_windows_reads_it(line: str) -> list[str]:
    count = ctypes.c_int()
    split = ctypes.windll.shell32.CommandLineToArgvW
    split.argtypes, split.restype = (ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_int)), ctypes.POINTER(ctypes.c_wchar_p)
    return split(line, ctypes.byref(count))[:count.value]


@windows
@using('player', 'convert')
def test_what_explorer_starts_for_two_files_adds_them_to_the_open_apps_queue(qtbot, window, tmp_path, monkeypatch):
    """The very command line in the registry, once per file and both at once, as Explorer does it."""
    name = f'vm-together-{uuid.uuid4().hex}'
    monkeypatch.setenv(handover.NAME_ENV, name)
    handed_over, server = single.claim([])
    assert not handed_over and server is not None
    incoming = single.Incoming(server)
    incoming.queued.connect(window.queue_paths)
    incoming.ready.connect(lambda *_: pytest.fail('they were opened, not queued'))
    incoming.wake.connect(lambda: pytest.fail('the window was brought forward'))
    window.show_tool('convert')
    session = window.tool_widget('player').session
    monkeypatch.setattr(session, 'open', lambda *_, **__: None)
    files = [tmp_path / name for name in ('A day & night 2.mp4', 'Año nuevo 10.mp4')]
    for file in files:
        file.write_bytes(b'x')
    command = rightclick.this_command()
    started = [hidden.popen(as_windows_reads_it(command.replace('%1', str(file))), env={**os.environ, handover.NAME_ENV: name}) for file in files]
    qtbot.waitUntil(lambda: len(session.queue) == 2, timeout=20000)
    assert [entry.path.name for entry in session.queue.entries] == ['A day & night 2.mp4', 'Año nuevo 10.mp4']
    assert not session.playing and window.current_id() == 'convert' and 'Added 2' in window.bottom_bar.message()
    qtbot.waitUntil(lambda: all(one.poll() is not None for one in started), timeout=20000)
    assert [one.returncode for one in started] == [0, 0]
    incoming.stop_listening()


def test_explorers_word_and_the_apps_word_for_the_queue_are_one():
    assert rightclick.FLAG is handover.QUEUE


# ---------- the line about an update ----------

@using('convert')
def test_the_update_line_makes_room_for_activity_and_goes_with_the_page_to_the_full_screen(qtbot, window):
    window.show_tool('convert')
    panel.show_line(window.strip, _Ready(window))
    line = window.strip.line

    def stacked():
        """The page, Activity, the line and the bottom bar, one under the other with nothing on top of another."""
        settle(qtbot)
        parts = [part for part in (window.page_area, window.drawer, window.strip, window.bottom_bar) if part.isVisible()]
        places = [(part.mapTo(window, QPoint()).y(), part.height()) for part in parts]
        assert all(top + high <= below for (top, high), (below, _) in zip(places, places[1:])), places
        assert places[-1][0] + places[-1][1] <= window.height() and line.height() >= line.sizeHint().height()
        return len(parts)
    assert stacked() == 3
    window.toggle_drawer()
    assert stacked() == 4 and cut_off(window.strip) == []
    window.toggle_drawer()
    window.title_bar.toggle_fullscreen()
    stacked()
    assert window.strip.line is line
    line.later.click()
    assert not window.strip.isVisible()


# ---------- setup ----------

@pytest.mark.parametrize('code', list(language.LANGUAGES))
def test_setups_four_steps_cut_nothing_under_the_apps_title_bar_and_the_wheel_changes_nothing(qtbot, window, monkeypatch, code):
    monkeypatch.setattr(programs, 'missing', lambda *_: list(programs.NEEDED))
    window.settings.set(language.SETTING, code)
    setup = window.settings_page.open_setup()
    qtbot.waitExposed(setup)
    seen, sizes = [], set()
    for go_on in (lambda: setup.language_continue.click(), lambda: setup.look_step.go_on.click(), lambda: setup.show_programs(), None):
        settle(qtbot)
        assert cut_off(setup) == [], setup.windowTitle()
        for box in (*setup.findChildren(QComboBox), *setup.findChildren(QAbstractSpinBox)):
            turn(box)
        seen.append(setup.windowTitle())
        sizes.add(setup.size().toTuple())
        if go_on is not None:
            go_on()
    assert len(set(seen)) == 4 and setup_texts.OPTIONS_TITLE in seen and len(sizes) == 1, (seen, sizes)
    setup.close()


# ---------- menus ----------

@using('player')
def test_a_menu_that_is_filled_as_it_opens_is_placed_by_what_is_then_in_it(qtbot, window, tmp_path):
    window.show_tool('player')
    page = window.tool_widget('player')
    page.queue.show()
    QApplication.processEvents()
    page.session.folders = [str(tmp_path / 'A folder with quite a long name, longer than the entries above it')]
    add = page.queue.add
    qtbot.mousePress(add, Qt.MouseButton.LeftButton)
    own, place = on_screen(add), add.menu.geometry()
    assert len(add.menu.actions()) > page.queue._usual
    add.menu.close()
    assert not place.intersects(own) and place.right() == own.right()


@using('player')
def test_the_sound_menu_with_its_outputs_opens_beside_its_button(qtbot, window, tmp_path, monkeypatch):
    window.show_tool('player')
    page = window.tool_widget('player')
    sound = page.sound
    page.session.outputs.there = [Output('a', 'Speakers'), Output('b', 'Headphones & more')]
    monkeypatch.setattr(page.session, 'clip', SimpleNamespace(audio=[1], video=None))
    monkeypatch.setattr(page.session, 'choices', lambda kind: [(0, 'English', True)] if kind == 'audio' else [])
    monkeypatch.setattr(page.session, 'track', lambda kind: 0)
    page.session.queue.add([tmp_path / 'one.mp4'])
    page.session.queue.choose(page.session.queue.entries[0])
    sound.refresh()
    sound.setEnabled(True)
    qtbot.mousePress(sound, Qt.MouseButton.LeftButton)
    own, place = on_screen(sound), sound.menu.geometry()
    assert [action.text() for action in sound.places.actions()][1:] == ['Speakers', 'Headphones && more']
    sound.menu.close()
    assert not place.intersects(own)
