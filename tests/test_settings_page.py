"""The Settings page: grouped rows with fold-outs, the two programs, the files made, videos at once, the tests' list.

Hidden or off-screen windows only; clicks are sent to the window by the test, never to the real mouse.
"""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QGroupBox

from app import selftest, settings_page, texts, window_texts
from app.window import MainWindow
from core import motion, moves, parallel, programs
from core.widgets import FoldRow, SettingGroup, Switch

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1200, 800)
    win.show()
    qtbot.waitExposed(win)
    return win


def test_settings_are_grouped_rows_with_switches_not_boxes(window):
    page = window.settings_page
    assert list(page.groups) == ['Files', 'Programs', 'App', 'Advanced', 'Version and updates']
    assert [group.heading.text() for group in page.findChildren(SettingGroup)] == list(page.groups)
    assert page.findChildren(QGroupBox) == [] and page.findChildren(QCheckBox) == []
    for switch in (page.animations, page.close_to_tray, page.start_with_windows, page.bring_forward, page.play_opened):
        assert isinstance(switch, Switch) and switch.accessibleName()
    # each row: a title, a note in dim text, the control on the right; a thin line between rows (not the first)
    app_rows = page.groups['App'].rows
    assert [row.title.text() for row in app_rows] == [
        'Language', texts.VIDEOS_AT_ONCE, texts.APPEARANCE, texts.LOOK, texts.ANIMATIONS, texts.TRAY,
        texts.START_WITH_WINDOWS, texts.BRING_FORWARD, texts.TELL_WHEN_DONE, texts.PLAY_OPENED, texts.OPEN_WITH]
    assert page.language.parentWidget() is app_rows[0] and page.parallel_files.parentWidget() is app_rows[1]
    assert app_rows[1].note_labels[0].property('role') == 'dim'
    assert [row.title.text() for row in page.groups['Advanced'].rows] == [window_texts.SHORTCUTS, texts.RUN_TESTS]
    assert [row.title.text() for row in page.groups['Version and updates'].rows] == ['Updates']
    assert page.groups['Files'].parentWidget().maximumWidth() == 860


def test_videos_at_once_is_automatic_one_or_two(window):
    stepper = window.settings_page.parallel_files
    assert stepper.value() == 0 and (stepper.minimum(), stepper.maximum()) == (0, 2)
    assert stepper.text() == 'Automatic (1)' and parallel.file_workers() == 1
    stepper.setValue(2)
    assert window.settings.get('parallel_files') == 2 and parallel.file_workers() == 2


def test_a_higher_number_from_an_edited_file_shows_as_the_most_there_is(qtbot, isolated_settings):
    isolated_settings.set('parallel_files', 9)
    window = MainWindow()
    qtbot.addWidget(window)
    assert window.settings_page.parallel_files.value() == 2 == parallel.file_workers()


def test_the_tests_to_choose_from_are_the_pages_that_are_there(window):
    combo = window.settings_page.test_suite
    assert [(combo.itemData(n), combo.itemText(n)) for n in range(combo.count())] == \
        [(suite.key, suite.title) for suite in selftest.suites()]


def test_the_shortcuts_button_asks_the_window_for_the_list(qtbot, window):
    with qtbot.waitSignal(window.settings_page.shortcuts_wanted, timeout=1000):
        window.settings_page.shortcuts_button.click()


def test_rarely_used_parts_fold_out_and_back(qtbot, window):
    page = window.settings_page
    window.show_tool('settings')
    for row in (page.created_row, page.programs_row, page.tests_row):
        assert isinstance(row, FoldRow) and not row.is_open() and row.body.isHidden()
    assert not page.test_button.isVisible()                 # the tests start folded
    qtbot.mouseClick(page.tests_row, Qt.MouseButton.LeftButton)          # a click anywhere on the row
    assert page.tests_row.is_open() and page.test_button.isVisible()
    page.tests_row.chevron.click()                          # or its ›, which Tab reaches
    assert not page.tests_row.is_open() and page.tests_row.body.isHidden()
    qtbot.mouseClick(page.created_row, Qt.MouseButton.LeftButton)
    assert page.table.isVisible()


def test_programs_summary_says_installed_or_missing(window):
    page = window.settings_page
    both = {name: (True, '1.0') for name in ('ffmpeg', 'ffprobe')}
    page.programs_row.set_open(False)
    page.show_programs(page._check_number, both)
    assert page.programs_summary.text() == texts.PROGRAMS_ALL_FOUND and page.programs_summary.property('role') == 'ok'
    assert not page.programs_row.is_open()
    page.show_programs(page._check_number, both | {'ffprobe': (False, 'not found')})
    assert page.programs_summary.text() == texts.PROGRAMS_MISSING
    assert page.programs_summary.property('role') == 'error'
    assert page.programs_row.is_open()                      # what's missing (and its Install) shows by itself


def make(guard, name='clip.mp4'):
    with guard.workspace('Convert') as work:
        (work / name).write_bytes(b'made by the app')
        return guard.finalize(work / name, guard.folder('Convert'), name, source='test', kind='convert')


def test_created_files_row_counts_them(qtbot, window, guard):
    page = window.settings_page

    def visit():
        with qtbot.waitSignal(page.created_read):
            page.refresh()
    visit()
    assert page.created_count.text() == 'None yet'
    make(guard)
    visit()
    assert page.created_count.text() == '1 file made by the app, newest first' and page.table.rowCount() == 0
    page.created_row.set_open(True)                 # (folded, the list is not filled: slow with thousands of files)
    assert page.table.rowCount() == 1
    shown = page.table.item(0, 2)
    visit()                                         # every visit: nothing new, so nothing is filled again
    assert page.table.item(0, 2) is shown
    make(guard)
    visit()
    assert page.table.rowCount() == 2 and page.created_count.text().startswith('2 files made by the app')


def test_with_animations_the_page_makes_room_for_a_fold(qtbot, window, monkeypatch):
    """(tests/test_frame.py looks at the pictures on the way.)"""
    from core import motion, moves
    monkeypatch.setenv(motion.ENV, 'on')

    def finish():
        qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)
    page = window.settings_page
    window.show_tool('settings')
    finish()
    page.tests_row.set_open(True)
    assert id(page.scroll) in moves._sheets and page.tests_row.body.isVisible()
    finish()
    page.tests_row.set_open(False)
    assert id(page.scroll) in moves._sheets
    finish()
    assert page.tests_row.body.isHidden()


def test_what_the_page_asks_for_waits_until_it_has_come_in(window, qtbot, monkeypatch):
    """The first time: programs that start and words that come in the middle of the movement would hold it up."""
    monkeypatch.setenv(motion.ENV, 'on')
    page, seen = window.settings_page, []
    monkeypatch.setattr(settings_page, 'program_report', lambda: seen.append(('programs', bool(moves._sheets))) or {
        name: (True, '8.0') for name in programs.NEEDED})
    shown = page.show_created
    page.created_read.disconnect(shown)
    page.created_read.connect(lambda *answer: (seen.append(('files', bool(moves._sheets))), shown(*answer)))
    window.show_tool('settings')
    qtbot.waitUntil(lambda: bool(moves._sheets), timeout=3000)
    assert page.programs_summary.text() == texts.CHECKING and seen == []
    qtbot.waitUntil(lambda: page.programs_summary.text() == texts.PROGRAMS_ALL_FOUND and page.created_count.text() != '', timeout=5000)
    assert sorted(seen) == [('files', False), ('programs', False)]
    window.tabs.open(0)
    qtbot.waitUntil(lambda: not moves._sheets, timeout=3000)
    window.show_tool('settings')                                # from now on only the files are read again, at once
    qtbot.waitUntil(lambda: len(seen) == 3, timeout=3000)
    assert seen[2][0] == 'files' and page.programs_summary.text() == texts.PROGRAMS_ALL_FOUND


def test_a_check_asked_for_meanwhile_is_not_followed_by_the_one_that_waited(window, qtbot, monkeypatch):
    asked = []
    monkeypatch.setattr(settings_page, 'program_report', lambda: asked.append(1) or {name: (True, '8.0') for name in programs.NEEDED})
    page = window.settings_page
    page.check_programs(after=100)
    page.check_programs()
    qtbot.waitUntil(lambda: page.programs_summary.text() == texts.PROGRAMS_ALL_FOUND, timeout=3000)
    qtbot.wait(200)
    assert asked == [1]
