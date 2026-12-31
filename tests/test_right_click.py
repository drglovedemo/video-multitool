"""Explorer's "Add to Video Multitool's queue" (app/rightclick.py) and its row in Settings. The registry is a fake one in every test
(conftest.py): the real one is never read or written."""
from pathlib import Path

import pytest

from app import launch, rightclick
from app.settings.computer import texts
from app.window import MainWindow
from conftest import FakeRegistry
from core import media, system

PROGRAM = Path(r'C:\Some where\Video Multitool.exe')


@pytest.fixture
def packaged(monkeypatch):
    monkeypatch.setattr(launch, 'packaged', lambda: True)
    monkeypatch.setattr(launch, 'program', lambda: (PROGRAM, None))


def test_every_video_and_sound_type_and_folders_get_the_entry_and_nothing_else(packaged):
    registry = FakeRegistry()
    rightclick.turn_on('Add it', registry, icon=PROGRAM)
    keys = rightclick.keys()
    assert len(keys) == len(media.VIDEO | media.AUDIO) + 1 and r'Software\Classes\Directory\shell\VideoMultitool.Queue' in keys
    assert r'Software\Classes\SystemFileAssociations\.mp4\shell\VideoMultitool.Queue' in keys
    assert r'Software\Classes\SystemFileAssociations\.mp3\shell\VideoMultitool.Queue' in keys
    assert not any('.jpg' in key for key in keys)
    for key in keys:
        assert registry.get(key, '') == 'Add it' and registry.get(key, 'MultiSelectModel') == 'Player'    # up to 100 files
        assert registry.get(key, 'Icon') == str(PROGRAM)
        assert registry.get(key + r'\command', '') == f'"{PROGRAM}" --queue "%1"'
    assert len(registry.values) == 4 * len(keys)


def test_from_source_it_starts_run_pyw(monkeypatch):
    monkeypatch.setattr(launch, 'program', lambda: (Path(r'C:\py\pythonw.exe'), Path(r'C:\app\run.pyw')))
    assert rightclick.this_command() == r'"C:\py\pythonw.exe" "C:\app\run.pyw" --queue "%1"'


def test_switching_off_removes_only_its_own_entries(packaged):
    registry = FakeRegistry()
    others = {(r'Software\Classes\SystemFileAssociations\.mp4\shell\Other\command', ''): 'x',
              (r'Software\Classes\SystemFileAssociations\.mp4', 'PerceivedType'): 'video',
              (r'Software\Classes\Directory\shell\VideoMultitool.QueueNot', ''): 'y'}
    registry.values.update(others)
    rightclick.turn_on('Add it', registry, icon=PROGRAM)
    rightclick.turn_off(registry)
    assert registry.values == others


def test_the_state_says_off_on_or_moved(packaged, monkeypatch):
    registry = FakeRegistry()
    assert rightclick.state(registry) == 'off'
    rightclick.turn_on('Add it', registry, icon=PROGRAM)
    assert rightclick.state(registry) == 'on'
    monkeypatch.setattr(launch, 'program', lambda: (PROGRAM.with_name('other.exe'), None))
    assert rightclick.state(registry) == 'moved'
    rightclick.turn_on('Add it', registry, icon=PROGRAM)
    assert rightclick.state(registry) == 'on'


@pytest.mark.gui
@pytest.mark.skipif(not system.IS_WINDOWS, reason='Windows only')
def test_its_line_follows_the_apps_language_and_nothing_else_is_written(packaged, monkeypatch):
    registry = FakeRegistry()
    assert not rightclick.keep_up('Agregar', registry) and registry.values == {}            # off stays off
    rightclick.turn_on('Add it', registry, icon=PROGRAM)
    assert not rightclick.keep_up('Add it', registry)
    assert rightclick.keep_up('Agregar', registry) and {registry.get(key, '') for key in rightclick.keys()} == {'Agregar'}
    monkeypatch.setattr(launch, 'program', lambda: (PROGRAM.with_name('elsewhere.exe'), None))
    assert not rightclick.keep_up('Add it', registry)                   # it belongs to the app in another folder


@pytest.mark.skipif(not system.IS_WINDOWS, reason='the row is there on Windows only')
def test_the_settings_row_is_off_at_first_switches_it_and_says_when_it_moved(qtbot, app_look, packaged, fake_run_registry, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show_tool('settings')
    row = window.settings_page.computer
    assert not row.right_click.isChecked() and rightclick.state() == 'off'          # off until somebody switches it on
    row.right_click.click()
    assert rightclick.state() == 'on'
    assert fake_run_registry.values[(rightclick.keys()[0], '')] == texts.RIGHT_CLICK_LABEL
    monkeypatch.setattr(launch, 'program', lambda: (PROGRAM.with_name('other.exe'), None))
    row.shown()
    assert row.right_click.isChecked() and row.right_click_note.text() == texts.START_MOVED and row.now()[1] == 'warning'
    row.right_click.click()                                                          # off, on again: put right
    row.right_click.click()
    assert rightclick.state() == 'on' and not row.right_click_note.text()
    row.right_click.click()
    assert rightclick.state() == 'off' and not [key for key, _ in fake_run_registry.values if 'VideoMultitool.Queue' in key]
