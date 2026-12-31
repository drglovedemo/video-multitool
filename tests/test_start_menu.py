"""The Start menu's shortcut and its row in Settings. conftest.py gives every test its own Start menu folder (``fake_start_menu``):
the real one is never written. The .lnk files here are real ones, written by Windows into that folder."""
import sys
from pathlib import Path

import pytest

from app import launch, shortcut, startmenu
from app.settings.computer import texts
from app.window import MainWindow
from core import system

pytestmark = [pytest.mark.gui, pytest.mark.usefixtures('qapp'), pytest.mark.skipif(not system.IS_WINDOWS, reason='Windows only')]


@pytest.fixture
def packaged(monkeypatch):
    """As the downloaded app: one program, no script."""
    monkeypatch.setattr(launch, 'packaged', lambda: True)
    monkeypatch.setattr(launch, 'program', lambda: (Path(sys.executable), None))


def test_the_shortcut_is_made_read_and_taken_out(packaged, fake_start_menu, monkeypatch):
    assert startmenu.state() == 'off'
    startmenu.turn_off()                                    # nothing there: nothing to do
    startmenu.turn_on()
    assert startmenu.state() == 'on' and [p.name for p in fake_start_menu.iterdir()] == ['Video Multitool.lnk']
    monkeypatch.setattr(launch, 'program', lambda: (Path(sys.executable).with_name('elsewhere.exe'), None))
    assert startmenu.state() == 'moved'
    monkeypatch.setattr(launch, 'program', lambda: (Path(sys.executable), None))
    startmenu.turn_on()                                     # again: made anew
    assert startmenu.state() == 'on'
    startmenu.turn_off()
    assert startmenu.state() == 'off' and not list(fake_start_menu.iterdir())


def test_from_source_the_shortcut_starts_run_pyw(fake_start_menu, monkeypatch):
    startmenu.turn_on()
    assert startmenu.state() == 'on'
    assert str(shortcut.ROOT / 'run.pyw').encode('utf-16-le') in (fake_start_menu / startmenu.NAME).read_bytes()
    program = launch.program()[0]
    monkeypatch.setattr(launch, 'program', lambda: (program, Path(r'C:\moved\run.pyw')))
    assert startmenu.state() == 'moved'                     # the same Python, the app's folder somewhere else


def test_a_shortcut_somebody_else_made_is_never_touched(fake_start_menu):
    fake_start_menu.mkdir()
    mine = fake_start_menu / startmenu.NAME
    mine.write_bytes(b'somebody elses')
    assert startmenu.foreign() and startmenu.state() == 'off'
    startmenu.turn_off()
    with pytest.raises(startmenu.OtherShortcut):
        startmenu.turn_on()
    assert mine.read_bytes() == b'somebody elses'


def test_the_settings_row_makes_it_says_when_it_moved_and_takes_it_away(qtbot, app_look, packaged, fake_start_menu, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show_tool('settings')
    row = window.settings_page.computer
    assert not row.start_menu.isChecked() and startmenu.state() == 'off'
    row.start_menu.click()
    qtbot.waitUntil(row.start_menu.isEnabled, timeout=30000)        # written by a job, not on the window's thread
    assert startmenu.state() == 'on' and row.start_menu.isChecked()
    assert texts.NOW_START_MENU.lower() in row.now()[0].lower()
    monkeypatch.setattr(launch, 'program', lambda: (Path(sys.executable).with_name('elsewhere.exe'), None))
    row.shown()
    assert row.start_menu.isChecked() and row.start_menu_note.text() == texts.START_MOVED
    assert row.now()[1] == 'warning'
    monkeypatch.setattr(launch, 'program', lambda: (Path(sys.executable), None))
    row.start_menu.click()                                          # off
    assert startmenu.state() == 'off' and not row.start_menu_note.text()


def test_the_settings_row_leaves_another_shortcut_alone(qtbot, app_look, fake_start_menu):
    fake_start_menu.mkdir()
    (fake_start_menu / startmenu.NAME).write_bytes(b'somebody elses')
    window = MainWindow()
    qtbot.addWidget(window)
    window.show_tool('settings')
    row = window.settings_page.computer
    row.start_menu.click()
    assert not row.start_menu.isChecked() and row.start_menu_note.text() == texts.START_MENU_OTHER
    assert (fake_start_menu / startmenu.NAME).read_bytes() == b'somebody elses'
