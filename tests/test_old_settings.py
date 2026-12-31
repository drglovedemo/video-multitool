"""Settings saved by versions that had two looks, Monitors and Monochrome: they open in the one look there is, without a word about it, and
everything else in them is kept, whatever happened to settings.json."""
import json
from pathlib import Path

import pytest

from app.window import MainWindow
from core import settings, theme

OUT = Path('/Out').absolute().as_posix()        # a whole path on Windows and on a Mac
# Written by v.0.9.2 itself, after many settings had been changed in its window (the folders were given other names).
SAVED = json.loads((Path(__file__).with_name('settings-v0.9.json')).read_text('utf-8').replace('{OUT}', OUT))


@pytest.fixture
def path(tmp_path):
    folder = tmp_path / 'saved'
    folder.mkdir()
    return folder / 'settings.json'


def test_everything_else_in_a_file_of_v_0_9_is_kept(path):
    assert SAVED['look'] == 'monitors' and len(SAVED) > 15
    path.write_text(json.dumps(SAVED), 'utf-8')
    old = settings.Settings(path)
    kept = {key: value for key, value in SAVED.items() if key != 'look'}
    assert old.problem is None and {key: old.get(key) for key in kept} == kept
    old.set('language', 'en')                                   # the first thing saved afterwards
    assert old.flush()
    saved = json.loads(path.read_text('utf-8'))
    assert {key: saved[key] for key in kept} == {**kept, 'language': 'en'} and 'look' not in saved


@pytest.mark.gui
def test_the_window_opens_with_a_file_of_v_0_9(qtbot, app_look, isolated_settings):
    """In the one look, light as it was chosen, with every choice where it was, and nothing said about it."""
    saved = {**SAVED, 'output_root': isolated_settings.get('output_root'), 'language': 'en', 'tool_paths': {'ffmpeg': '', 'ffprobe': ''}}
    isolated_settings.path.write_text(json.dumps(saved), 'utf-8')
    settings.reset()
    theme.apply(settings.current().get('appearance'))           # as app.main does
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitUntil(lambda: window._programs_missing is not None, timeout=15000)
    page = window.settings_page
    assert theme.PALETTE == theme.LIGHT and settings.current().problem is None
    assert page.look.appearance.currentData() == 'light' and page.files.keep_date.isChecked() and page.computer.close_to_tray.isChecked()
    assert not any(switch.isChecked() for switch in (page.look.animations, page.player.play_opened, page.computer.tell_when_done, page.computer.bring_forward))
    assert page.advanced.parallel_files.value() == 2
    assert 'settings' not in window.log_view.toPlainText().lower()


@pytest.mark.parametrize('saved', [{}, {'language': 'en'}, {'output_root': OUT, 'appearance': 'dark'}, {'look': 'monochrome'},
                                   {'look': 'no such look'}, {'look': None}, {'look': 5}, {'look': ['monitors']}])
def test_whatever_it_says_about_a_look_is_no_problem(path, saved):
    path.write_text(json.dumps(saved), 'utf-8')
    old = settings.Settings(path)
    assert old.problem is None and old.get('look') is None
    assert all(old.get(key) == value for key, value in saved.items() if key != 'look')


@pytest.mark.parametrize('damaged', [b'', b'\0' * 200, b'[1, 2]', b'{"look": "nothing", ', b'{\n  "look": "monitors",\n  "x"'])
def test_a_damaged_file_is_told_of_as_always_and_put_aside(path, damaged):
    path.write_bytes(damaged)
    found = settings.Settings(path)
    kind, kept, _why = found.problem
    assert kind == 'damaged' and kept.read_bytes() == damaged and found.get('look') is None
    assert settings.Settings(path).problem is None              # the next start, before anything was saved


def test_a_file_that_cannot_be_read_now_is_left_alone(path, monkeypatch):
    path.write_text(json.dumps(SAVED), 'utf-8')
    monkeypatch.setattr(settings, 'LOAD_STEP_S', 0)
    with monkeypatch.context() as busy:
        busy.setattr(Path, 'read_bytes', lambda _path: (_ for _ in ()).throw(PermissionError('in use')))
        found = settings.Settings(path)
    assert found.problem[0] == 'unreadable'
    found.set('language', 'en')
    assert found.flush() and json.loads(path.read_text('utf-8')) == SAVED
