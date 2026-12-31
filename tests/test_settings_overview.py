"""Settings begins with an overview and a search (app/settings/overview.py): every setting is found both ways, in both languages, and nothing
changes its value on the way."""
import json
import threading

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QApplication

from app.settings import texts
from app.settings.advanced import texts as advanced_texts
from app.settings.look import texts as look_texts
from app.settings.overview import WORD, plain
from app.window import MainWindow
from core import language, motion, moves, settings, system, widgets
from core.settings import COMPACT, MEDIA_KEYS, PLAYER, REOPEN_LIST, ROOMY
from tests.pages import using
from tests.test_update import installed  # noqa: F401 (a fixture)

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, app_look):
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1200, 800)
    win.show()
    qtbot.waitExposed(win)
    win.settings_page.advanced.check_programs = lambda **_: None        # no program is started
    win.show_tool('settings')
    return win


@pytest.fixture
def view(window):
    return window.settings_page.overview


def every_row(view) -> list:
    """(section, row) for every setting this computer has."""
    return [(key, row) for key, section in view.sections.items() for group in section.groups for row in group.rows if row not in section.absent]


def seen(view) -> list[str]:
    return [row.title.text() for _, row in every_row(view) if row.isVisible()]


def test_it_opens_with_the_six_sections_and_how_things_stand(window, view):
    page = window.settings_page
    assert list(view.rows) == ['general', 'look', 'player', 'files', 'computer', 'advanced']
    assert view.box.isVisible() and view.list.isVisible() and not view.back_line.isVisible() and seen(view) == []
    said = {key: row.now.text() for key, row in view.rows.items()}
    assert all(said.values()) and all(row.isVisible() and row.go.accessibleName() for row in view.rows.values())
    assert 'English' in said['general'] and 'v.' in said['general']
    assert settings.current().get('output_root') in said['files']
    assert said['look'] == 'Same as this computer · animations on'
    page.look.appearance.setCurrentIndex(page.look.appearance.findData('dark'))
    page.look.animations.click()
    assert view.rows['look'].now.text() == 'Dark · animations off'                 # at once
    for switch in (page.player.play_opened, page.player.media_keys, page.player.reopen_list):
        switch.setChecked(False)
    assert view.rows['player'].now.text() == texts.NOTHING_ON


@pytest.mark.parametrize('code', list(language.LANGUAGES))
def test_every_setting_is_in_the_overview_and_found_by_the_search(qtbot, isolated_settings, app_look, installed, code):        # noqa: F811
    """In the downloaded app, which has all of them. By its section, by its own title, and by every other word it has. Nothing is changed by
    looking."""
    language.use(code)
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    page = window.settings_page
    page.advanced.check_programs = lambda **_: None
    window.show_tool('settings')
    view = page.overview
    before = json.dumps(settings.current()._data, sort_keys=True)
    rows = every_row(view)
    assert len(rows) == 25 - (0 if system.IS_WINDOWS else 4) and len({id(row) for _, row in rows}) == len(rows)
    for key, row in rows:
        view.home()
        view.rows[key].go.click()
        assert view.open_key == key and row.isVisible(), row.title.text()
        section = view.sections[key]
        assert section.words[row], row.title.text()
        for asked in (row.title.text(), *section.words[row].split()):
            view.box.setText(asked.upper())
            assert row.isVisible(), f'{row.title.text()!r} is not found by {asked!r}'
            assert not view.nothing.isVisible() and not view.list.isVisible()
    view.home()
    assert json.dumps(settings.current()._data, sort_keys=True) == before


@pytest.mark.parametrize('code, typed, found', [
    ('en', 'dark mode', ['Light or dark']), ('en', 'español', ['Language']), ('en', 'ffprobe', ['Video engine (ffmpeg)']),
    ('en', 'hotkeys', ['Keyboard shortcuts']), ('en', 'autostart', ['Start with Windows'] if system.IS_WINDOWS else []),
    ('es-MX', 'modo oscuro', ['Claro u oscuro']), ('es-MX', 'MODO OSCURO', ['Claro u oscuro']), ('es-MX', 'actualizacion', ['Actualizaciones']),
    ('es-MX', 'musica', []), ('es-MX', 'telefono', [])])
def test_other_words_and_words_without_accents_lead_to_it(qtbot, app_look, code, typed, found):
    language.use(code)
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.settings_page.advanced.check_programs = lambda **_: None
    window.show_tool('settings')
    view = window.settings_page.overview
    view.box.setText(typed)
    assert seen(view) == found or found and set(found) <= set(seen(view)) and len(seen(view)) <= 2, seen(view)
    assert view.nothing.isVisible() == (not found)


def test_accents_and_capitals_do_not_count():
    assert WORD.findall(plain('Ícono, AÑO y Reproducción')) == ['icono', 'ano', 'y', 'reproduccion']


def test_a_very_long_folder_is_shortened_in_its_line_and_whole_in_the_tooltip(window, view):
    long = '/'.join(['C:'] + ['AVeryLongFolderNameWithoutAnySpace'] * 7)
    settings.current().set('output_root', long)
    window.resize(960, 600)
    QApplication.processEvents()
    row = view.rows['files']
    assert row.now.is_cut() and row.now.text() == row.toolTip() == long and '…' in row.now.shown_text()
    assert view.width() <= 860 and window.settings_page.scroll.horizontalScrollBar().maximum() == 0
    assert row.height() == view.rows['look'].height() and view.rows['look'].toolTip() == ''


def test_a_setting_saved_on_another_thread_is_shown_by_the_window_s_own(qtbot, window, view, monkeypatch):
    """An install clears a program's path from its own thread; widgets may only be touched on the window's."""
    where, real = [], view.refresh
    monkeypatch.setattr(view, 'refresh', lambda: (where.append(threading.current_thread() is threading.main_thread()), real()))
    other = threading.Thread(target=lambda: settings.current().set('output_root', 'D:/Elsewhere'))
    other.start()
    other.join()
    qtbot.waitUntil(lambda: view.rows['files'].now.text() == 'D:/Elsewhere', timeout=3000)
    assert where and all(where)


def test_nothing_found_says_so_plainly(view):
    view.box.setText('karaoke <b>')
    assert view.nothing.isVisible() and 'karaoke <b>' in view.nothing.text() and seen(view) == []
    assert view.nothing.textFormat() == Qt.TextFormat.PlainText


def test_a_setting_that_was_found_works_right_there(qtbot, window, view):
    view.box.setText('animations')
    control = window.settings_page.look.animations
    assert control.isVisible() and seen(view) == [look_texts.ANIMATIONS]
    qtbot.mouseClick(control, Qt.MouseButton.LeftButton)
    assert settings.current().get(motion.SETTING) is False
    qtbot.keyClick(view.box, Qt.Key.Key_Escape)
    assert view.box.text() == '' and view.list.isVisible() and seen(view) == []
    view.box.setText('x')
    assert view.clear.isVisible()
    qtbot.mouseClick(view.clear, Qt.MouseButton.LeftButton)
    assert view.box.text() == '' and not view.clear.isVisible()


@using('convert')
def test_ctrl_f_goes_to_the_search_from_a_section(qtbot, window, view):
    view.open('look')
    window.activateWindow()
    QApplication.processEvents()
    qtbot.keyClick(QApplication.focusWidget() or window, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
    qtbot.keyRelease(window, Qt.Key.Key_Control)
    assert view.open_key is None and view.box.isVisible() and view.box.hasFocus()


def test_a_section_opens_and_there_are_three_ways_back(qtbot, window, view):
    window.activateWindow()
    settings_tab = window.tabs.pages[-1].button
    for back in (view.back.click, lambda: qtbot.keyClick(QApplication.focusWidget(), Qt.Key.Key_Escape), settings_tab.click):
        qtbot.mouseClick(view.rows['player'], Qt.MouseButton.LeftButton)          # anywhere on the row
        assert view.open_key == 'player' and not view.box.isVisible() and view.back_line.isVisible()
        assert seen(view)[0] == 'Play at once when I double-click a video'
        back()
        assert view.open_key is None and view.box.isVisible() and seen(view) == []
    assert settings_tab.isChecked() and window.stack.currentWidget() is window.settings_page


def test_another_click_on_settings_also_ends_a_search(window, view):
    view.box.setText('folder')
    window.tabs.pages[-1].button.click()
    assert view.box.text() == '' and view.list.isVisible()


@using('convert')
def test_another_page_and_back_keeps_the_section(window, view):
    view.open('files')
    window.show_tool('convert')
    window.tabs.pages[-1].button.click()                                    # opens Settings: not "another click"
    assert view.open_key == 'files' and window.settings_page.files.output.isVisible()


def test_the_keyboard_follows(qtbot, window, view):
    """Space on a section's › leads to the way back, Esc to the row it came from. Who uses the mouse sees no ring anywhere."""
    window.activateWindow()
    QApplication.processEvents()
    go = view.rows['files'].go
    QTest.keyClick(window.windowHandle(), Qt.Key.Key_Tab)                   # the person is on the keyboard now
    go.setFocus(Qt.FocusReason.TabFocusReason)
    qtbot.keyClick(go, Qt.Key.Key_Space)
    assert view.open_key == 'files' and QApplication.focusWidget() is view.back
    qtbot.keyClick(view.back, Qt.Key.Key_Escape)
    assert view.open_key is None and QApplication.focusWidget() is go
    widgets._key_guard()._use_keys(False)
    qtbot.mouseClick(view.rows['look'], Qt.MouseButton.LeftButton)
    assert not isinstance(QApplication.focusWidget(), QAbstractButton)
    qtbot.keyClick(QApplication.focusWidget(), Qt.Key.Key_Escape)
    assert view.open_key is None


def test_a_missing_program_is_seen_in_the_overview_and_its_section_shows_it(qtbot, window, view):
    page, row = window.settings_page, view.rows['advanced']
    good = {name: (True, '8.0') for name in ('ffmpeg', 'ffprobe')}
    page.advanced.show_programs(page.advanced._check_number, good)
    assert row.now.text() == f'{advanced_texts.NOW_FOUND} · 1 video at once' and not row.property('problem')
    page.advanced.show_programs(page.advanced._check_number, {**good, 'ffprobe': (False, 'not found')})
    assert 'ffprobe' in row.now.text() and 'ffmpeg' not in row.now.text()
    assert row.now.property('role') == 'error' and row.now.icon_key() and row.property('problem')
    qtbot.mouseClick(row, Qt.MouseButton.LeftButton)
    assert view.open_key == 'advanced' and page.advanced.programs_row.is_open() and page.advanced.paths['ffprobe'].isVisible()


@using('player')
def test_the_media_keys_stand_in_two_places_and_are_one_setting(window, monkeypatch):
    page, session = window.settings_page.player, window.tool_widget('player').session
    assert page.media_keys.isChecked() and session.media_keys
    page.media_keys.click()
    assert settings.current().section(PLAYER)[MEDIA_KEYS] is False and not session.media_keys
    session.save()                                                          # what the Player saves later says the same
    assert settings.current().section(PLAYER)[MEDIA_KEYS] is False
    session.set_media_keys(True)                                            # its "…" menu
    assert page.media_keys.isChecked() and settings.current().section(PLAYER)[MEDIA_KEYS] is True


@using('player')
@pytest.mark.parametrize('on', [True, False])
def test_the_last_list_is_reopened_unless_that_is_switched_off(qtbot, isolated_settings, tmp_path, on):
    files = [str(tmp_path / name) for name in ('1.mp4', '2.mp4')]
    isolated_settings.update_section(PLAYER, queue=[[files[0], 5.0], [files[1], 6.0]], current=1, volume=40, volume_scale=1, shuffle=True)
    isolated_settings.set(REOPEN_LIST, on)
    window = MainWindow()
    qtbot.addWidget(window)
    queue = window.tool_widget('player').session.queue
    assert [str(entry.path) for entry in queue.entries] == (files if on else [])
    assert (queue.current is not None) == on
    assert queue.shuffle and window.tool_widget('player').session.volume == 40        # all else is as it was
    assert window.settings_page.player.reopen_list.isChecked() == on


@using('player')
def test_compact_rows_are_switched_here_and_in_the_players_menu(window):
    session, switch = window.tool_widget('player').session, window.settings_page.player.compact
    switch.click()
    assert session.row_height == COMPACT and window.tool_widget('player').queue.compact.isChecked()
    session.set_row_height(ROOMY)
    assert not switch.isChecked() and session.row_height == ROOMY


@using('player')
def test_files_that_only_join_the_queue_are_kept_in_its_own_file(qtbot, window, isolated_settings, tmp_path):
    """``window.queue_paths``: nothing opens or plays, and they are there at the next start."""
    import json
    from conftest import make_clip
    first, second = (make_clip(tmp_path / f'{name}.mp4', seconds=1) for name in 'ab')
    session = window.tool_widget('player').session
    window.queue_paths([str(first)])
    qtbot.waitUntil(lambda: session.clip is not None, timeout=20000)
    window.queue_paths([str(second)])
    qtbot.waitUntil(lambda: len(session.queue) == 2, timeout=20000)
    assert session.current.name == 'a.mp4' and not session.playing
    session.save(wait=True)
    kept = json.loads(isolated_settings.path.with_name('player-list.json').read_text('utf-8'))
    assert [line[0].rpartition(name)[1] for line, name in zip(kept['files'], ('a.mp4', 'b.mp4'))] == ['a.mp4', 'b.mp4'] and kept['current'] == 0


def test_what_this_computer_does_not_have_is_never_found(qtbot, app_look, monkeypatch):
    monkeypatch.setattr(system, 'IS_WINDOWS', False)
    window = MainWindow()
    qtbot.addWidget(window)
    window.settings_page.advanced.check_programs = lambda **_: None
    window.show()
    window.show_tool('settings')
    page, view = window.settings_page, window.settings_page.overview
    for word in ('autostart', 'multimedia'):
        view.box.setText(word)
        assert seen(view) == []
    view.open('computer')
    assert not page.computer.start_with_windows.isVisible() and page.computer.bring_forward.isVisible()


def test_a_section_goes_over_as_a_page_does(qtbot, window, view, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    view.rows['look'].go.click()
    assert id(view.scroll) in moves._sheets and view.open_key == 'look'
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)
    assert window.settings_page.look.appearance.isVisible()


def test_every_row_has_search_words_in_both_languages(window, view):
    from app.settings import page as settings_page
    assert all(section.words.get(row, '').strip() for section in view.sections.values() for group in section.groups for row in group.rows)
    import importlib
    for section in view.sections:
        for code in ('texts', 'texts_es_mx'):
            module = importlib.import_module(f'{settings_page.__package__}.{section}.{code}')
            assert all(value.strip() for name, value in vars(module).items() if name.endswith('_WORDS'))
