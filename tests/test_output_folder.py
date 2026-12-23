"""The output folder typed in Settings: what is accepted, and why something is not."""
import os

import pytest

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
    page.output.setText('relative/folder')
    page.save_output()
    assert isolated_settings.get('output_root') == before                       # not used
    assert page.output_note.property('role') == 'error' and 'whole path' in page.output_note.text()
    target = tmp_path / 'B'
    page.output.setText(str(target))
    page.save_output()
    assert isolated_settings.get('output_root') == str(target)
    assert page.output_note.text().startswith('New jobs will use this folder. Files already made stay where they are')
