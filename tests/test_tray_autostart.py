"""Start with Windows (app/autostart.py, a fake registry from conftest.py) and the tray icon (app/tray.py)."""
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from app import autostart, texts, titlebar, tray
from app.settings.computer import texts as computer_texts
from app.settings.page import SettingsPage
from app.window import MainWindow


# ----- Start with Windows -----
def test_start_with_windows_on_off_and_moved(fake_run_registry):
    assert autostart.state() == 'off'
    autostart.turn_on()
    command = fake_run_registry.get(autostart.RUN_KEY, autostart.NAME)
    assert command.endswith('run.pyw" --background') and 'python' in command.lower()   # pythonw.exe on Windows
    assert autostart.state() == 'on'
    fake_run_registry.values[(autostart.RUN_KEY, autostart.NAME)] = r'"C:\old\pythonw.exe" "C:\old\run.pyw" --background'
    assert autostart.state() == 'moved'
    autostart.turn_off()
    assert autostart.state() == 'off' and not fake_run_registry.values


def test_command_quotes_paths_with_spaces():
    assert autostart.command(Path(r'C:\A B\pythonw.exe'), Path(r'C:\A B\run.pyw')) == \
        r'"C:\A B\pythonw.exe" "C:\A B\run.pyw" --background'


def test_settings_switch_changes_the_start_up_list(qtbot, fake_run_registry):
    window = MainWindow()
    qtbot.addWidget(window)
    page = window.findChild(SettingsPage)
    assert not page.computer.start_with_windows.isChecked()
    page.computer.start_with_windows.setChecked(True)
    assert autostart.state() == 'on'
    page.computer.start_with_windows.setChecked(False)
    assert autostart.state() == 'off'


@pytest.mark.skipif(not titlebar.IS_WINDOWS, reason='only Windows starts it this way')
def test_a_start_switched_off_in_task_manager_is_said_and_left_alone(qtbot, fake_run_registry, monkeypatch):
    monkeypatch.setattr(tray, 'available', lambda: True)        # (else the note says that there is no tray here)
    autostart.turn_on()
    where, off, on = (autostart.APPROVED_KEY, autostart.NAME), b'\x03' + bytes(11), b'\x02' + bytes(11)
    assert not autostart.switched_off_in_windows()              # Windows notes nothing until it was switched once
    fake_run_registry.values[where] = off
    window = MainWindow()
    qtbot.addWidget(window)
    page = window.findChild(SettingsPage)
    note = page.computer.start_note
    assert page.computer.start_with_windows.isChecked() and note.text() == computer_texts.START_SWITCHED_OFF and not note.isHidden()
    page.computer.start_with_windows.setChecked(False)
    assert note.isHidden()
    page.computer.start_with_windows.setChecked(True)                    # still switched off in Windows, so still said
    assert note.text() == computer_texts.START_SWITCHED_OFF and not note.isHidden()
    assert fake_run_registry.values[where] == off               # the user's choice in Windows is never changed
    fake_run_registry.values[where] = on                        # switched on again there
    window.show()
    window.show_tool('settings')
    assert page.isVisible() and note.text() == '' and note.isHidden()


# ----- tray -----
def tray_window(qtbot, monkeypatch, close_to_tray=True):
    monkeypatch.setattr(tray, 'available', lambda: True)
    window = MainWindow()
    qtbot.addWidget(window)
    window.ctx.settings.set(tray.SETTING, close_to_tray)
    return window


def test_close_to_tray_setting_adds_and_removes_the_icon(qtbot, monkeypatch):
    window = tray_window(qtbot, monkeypatch)
    assert window.tray is not None
    assert not QApplication.instance().quitOnLastWindowClosed()
    assert window.hides_on_close(spontaneous=True)
    assert not window.hides_on_close(spontaneous=False)        # Cmd+Q, signing out: really close
    page = window.findChild(SettingsPage)
    page.computer.close_to_tray.setChecked(True)
    page.computer.close_to_tray.setChecked(False)
    assert window.tray is None
    assert QApplication.instance().quitOnLastWindowClosed()
    assert not window.hides_on_close(spontaneous=True)


@pytest.mark.skipif(not titlebar.IS_WINDOWS, reason='Windows draws its own Close button')
@pytest.mark.parametrize('close_to_tray', [True, False])
def test_title_bar_close_button_respects_close_to_tray(qtbot, monkeypatch, close_to_tray):
    window = tray_window(qtbot, monkeypatch, close_to_tray)
    assert window.start_hidden()
    icon = window.tray
    monkeypatch.setattr(QApplication, 'quit', lambda *_: None)
    window.show()

    qtbot.mouseClick(window.title_bar.buttons['close'], Qt.MouseButton.LeftButton)

    assert not window.isVisible()
    assert window.tray is (icon if close_to_tray else None)
    if close_to_tray:
        window.quit_app()


def test_hidden_start_keeps_the_icon_but_the_close_button_follows_the_setting(qtbot, monkeypatch):
    window = tray_window(qtbot, monkeypatch, close_to_tray=False)
    assert window.tray is None
    assert window.start_hidden()
    assert window.tray is not None and not window.isVisible()
    assert not window.hides_on_close(spontaneous=True)
    window.tray.remove()
    window.tray = None


def test_hidden_start_without_a_tray_shows_the_window(qtbot, monkeypatch):
    monkeypatch.setattr(tray, 'available', lambda: False)
    window = MainWindow()
    qtbot.addWidget(window)
    assert not window.start_hidden() and window.tray is None


def test_quit_from_the_tray_closes_a_hidden_window_and_ends_the_app(qtbot, monkeypatch):
    window = tray_window(qtbot, monkeypatch)
    quits = []
    monkeypatch.setattr(QApplication, 'quit', lambda *_: quits.append(1))
    window.show()
    window.hide()
    window.quit_app()
    assert quits == [1]
    assert window.tray is None
    assert QApplication.instance().quitOnLastWindowClosed()


def test_the_tray_menu_brings_the_window_back_and_quits(qtbot, monkeypatch):
    window = tray_window(qtbot, monkeypatch)
    quits = []
    monkeypatch.setattr(QApplication, 'quit', lambda *_: quits.append(1))
    window.show()
    window.hide()                                           # closed to the tray
    entries = {action.text(): action for action in window.tray.menu.actions() if action.text()}
    assert list(entries) == [texts.TRAY_SHOW, texts.TRAY_QUIT]
    entries[texts.TRAY_SHOW].trigger()
    assert window.isVisible() and quits == []
    entries[texts.TRAY_QUIT].trigger()
    assert quits == [1] and window.tray is None


# ----- "Small window" (the Player's) -----
def entries(window) -> list:
    window.tray.menu.aboutToShow.emit()
    return [action.text() for action in window.tray.menu.actions() if action.text()]


def test_the_tray_menu_offers_the_small_window_while_something_is_in_the_queue(qtbot, monkeypatch, tmp_path):
    window = tray_window(qtbot, monkeypatch)
    window.show()
    assert entries(window) == [texts.TRAY_SHOW, texts.TRAY_QUIT]
    clips = [tmp_path / name for name in ('one.mp4', 'two.mp4')]
    for clip in clips:
        clip.write_bytes(b'not really a video')
    window.queue_paths([str(clip) for clip in clips])
    page = window.tool_widget('player')
    qtbot.waitUntil(lambda: len(page.session.queue) == 2, timeout=10000)
    assert entries(window) == [texts.TRAY_SHOW, texts.TRAY_SMALL, texts.TRAY_QUIT]
    assert entries(window).count(texts.TRAY_SMALL) == 1        # opened again: still one
    window.hide()                                              # closed to the tray
    window.tray.small.trigger()
    assert page.small is not None and page.small.isVisible() and not window.isVisible()
    assert page.session.current is not None and not page.session.playing
    opened = page.small
    window.tray.small.trigger()                                # a second time: it stays, it is not switched off
    assert page.small is opened and opened.isVisible()
    opened.close()
    page.session.clear()
    assert entries(window) == [texts.TRAY_SHOW, texts.TRAY_QUIT]


def test_the_tray_knows_the_queue_of_a_player_that_is_not_made_yet(qtbot, monkeypatch):
    from core.settings import PLAYER, PLAYER_LIST, REOPEN_LIST
    window = tray_window(qtbot, monkeypatch)
    window.tool_widgets.pop('player', None)
    kept = window.settings.path.with_name(PLAYER_LIST)
    kept.unlink(missing_ok=True)
    assert texts.TRAY_SMALL not in entries(window)
    window.settings.update_section(PLAYER, queue=[['C:/clips/one.mp4', 5.0]], current=0)       # as v.0.9 kept it
    assert texts.TRAY_SMALL in entries(window)
    window.settings.update_section(PLAYER, queue=[], current=-1)
    kept.write_text('{"version": 1, "current": 0, "files": [["C:/clips/one.mp4", 5.0]]}', encoding='utf-8')
    assert texts.TRAY_SMALL in entries(window)
    window.settings.set(REOPEN_LIST, False)                    # it will not come back: nothing to show
    assert texts.TRAY_SMALL not in entries(window)
