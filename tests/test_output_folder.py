"""The output folder typed in Settings: what is accepted, and why something is not."""
import os
import threading
import time

import pytest

from app import texts
from app.settings.files import texts as files_texts
from app.window import MainWindow
from core import safety

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    return win


def test_output_folder_checks(tmp_path):
    assert safety.check_output_folder('')[0] is None
    assert safety.check_output_folder('Videos/Out')[1].startswith('Type the whole path')
    afile = tmp_path / 'notes.txt'
    afile.write_bytes(b'x')
    assert safety.check_output_folder(str(afile)) == (None, '“notes.txt” is a file, not a folder.')
    new = tmp_path / 'New output' / 'Inside'
    assert safety.check_output_folder(str(new) + os.sep) == (new, '')           # made when first used
    assert not new.exists()


@pytest.mark.skipif(os.name != 'nt', reason='a Mac allows these names')
@pytest.mark.parametrize('name', ['my|videos?', 'a<b', 'CON', 'nul.old', 'x' * 256])
def test_a_folder_windows_cannot_make_is_refused_at_once(tmp_path, name):
    folder, why = safety.check_output_folder(str(tmp_path / name / 'Inside'))
    assert folder is None and f'“{name}”' in why


def test_output_folder_problems_are_in_the_apps_language(tmp_path, monkeypatch):
    from core import language
    afile = tmp_path / 'notes.txt'
    afile.write_bytes(b'x')
    try:
        language.use(language.SPANISH)
        assert safety.check_output_folder('')[1].startswith('Escribe una carpeta')
        assert safety.check_output_folder('Videos/Out')[1].startswith('Escribe la ruta completa')
        assert safety.check_output_folder(str(afile))[1] == '“notes.txt” es un archivo, no una carpeta.'
        monkeypatch.setattr(safety.os, 'access', lambda *a, **k: False)
        assert safety.check_output_folder(str(tmp_path / 'New'))[1].startswith('Esta app no tiene permiso')
    finally:
        language.use(language.ENGLISH)


def test_a_typed_folder_is_checked_and_the_change_explained(qtbot, window, isolated_settings, tmp_path):
    page = window.settings_page
    window.show_tool('settings')
    before = isolated_settings.get('output_root')
    page.files.output.setText('relative/folder')
    page.files.save_output()
    qtbot.waitUntil(lambda: page.files.output_note.property('role') == 'error')
    assert isolated_settings.get('output_root') == before                       # not used
    assert page.files.output_note.property('role') == 'error' and 'whole path' in page.files.output_note.text()
    target = tmp_path / 'B'
    page.files.output.setText(str(target))
    page.files.save_output()
    qtbot.waitUntil(lambda: isolated_settings.get('output_root') == str(target))
    assert page.files.output_note.text().startswith('New files go here now. Files already made stay where they are')


@pytest.mark.alone
def test_a_drive_that_does_not_answer_does_not_hold_the_window(qtbot, window, isolated_settings, tmp_path, monkeypatch):
    """A network drive that is off takes some 20 s to say so. What is typed meanwhile counts, not the late answer."""
    page, answer, asked = window.settings_page, threading.Event(), []
    window.show_tool('settings')
    page.overview.open('files')
    before, real = isolated_settings.get('output_root'), safety.check_output_folder

    def slow(text):
        asked.append((text, threading.current_thread() is threading.main_thread()))
        if 'far' in text:
            answer.wait(10)
        return real(text)
    monkeypatch.setattr(safety, 'check_output_folder', slow)
    far, near = tmp_path / 'far', tmp_path / 'near'
    try:
        page.files.output.setText(str(far))
        begun = time.monotonic()
        page.files.save_output()
        page.files.save_output()                              # Enter, then the box loses the focus: one question
        assert time.monotonic() - begun < 1 and page.files.output_note.isVisible() and page.files.output_note.text() == files_texts.CHECKING
        qtbot.waitUntil(lambda: len(asked) == 1)
        assert isolated_settings.get('output_root') == before
        page.files.output.setText(str(near))
        page.files.save_output()
        qtbot.waitUntil(lambda: isolated_settings.get('output_root') == str(near))
    finally:
        answer.set()
    qtbot.wait(200)
    assert isolated_settings.get('output_root') == str(near) and page.files.output.text() == str(near)
    assert asked == [(str(far), False), (str(near), False)]


def test_going_back_to_the_folder_in_use_ends_the_question(qtbot, window, isolated_settings, tmp_path, monkeypatch):
    page, answer = window.settings_page, threading.Event()
    window.show_tool('settings')
    before = isolated_settings.get('output_root')
    monkeypatch.setattr(safety, 'check_output_folder', lambda text: (answer.wait(10), (tmp_path / 'far', ''))[1])
    page.files.output.setText(str(tmp_path / 'far'))
    page.files.save_output()
    page.files.output.setText(before)
    page.files.save_output()
    answer.set()
    qtbot.wait(200)
    assert isolated_settings.get('output_root') == before and not page.files.output_note.isVisible()


@pytest.mark.skipif(os.name != 'nt', reason='drives are a Windows thing')
def test_a_drive_that_is_not_there_is_not_called_forbidden():
    from core import texts
    drive = next(f'{letter}:\\' for letter in 'QXYZWVUTSRPONMLKJIHGB' if not os.path.exists(f'{letter}:\\'))
    assert safety.check_output_folder(drive + 'Videos') == (None, texts.FOLDER_NO_DRIVE.format(drive=drive))
