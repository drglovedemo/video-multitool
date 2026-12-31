"""The Settings page: grouped rows with fold-outs, the two programs, the files made, videos at once, the tests' list.

Hidden or off-screen windows only; clicks are sent to the window by the test, never to the real mouse.
"""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QGroupBox

from app import rightclick, selftest, window_texts
from app.settings.advanced import section as advanced
from app.settings.files import texts as files_texts
from app.settings.general import texts as general_texts
from app.update import texts as update_texts
from app.settings.advanced import texts as advanced_texts
from app.settings.computer import texts as computer_texts
from app.settings.look import texts as look_texts
from app.settings.player import texts as player_texts
from app.window import MainWindow
from core import motion, moves, parallel, programs, system
from core.widgets import FoldRow, Switch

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
    """Where each setting stands."""
    page = window.settings_page
    rows = {key: [row.title.text() for group in section.groups for row in group.rows] for key, section in page.sections.items()}
    assert rows == {
        'general': ['Language', 'Updates', update_texts.EVERY, update_texts.THEN, window_texts.SHORTCUTS, general_texts.SETUP],
        'look': [look_texts.APPEARANCE, look_texts.TABS, look_texts.ANIMATIONS],
        'player': [player_texts.PLAY_OPENED, player_texts.MEDIA_KEYS, player_texts.REOPEN_LIST, player_texts.COMPACT],
        'files': [files_texts.OUTPUT_FOLDER, files_texts.KEEP_DATE, files_texts.CREATED],
        'computer': ['Move the app to ' + ('Applications' if system.IS_MAC else 'Programs'), computer_texts.OPEN_WITH, computer_texts.RIGHT_CLICK, computer_texts.START_MENU, computer_texts.BRING_FORWARD, computer_texts.TRAY, computer_texts.START_WITH_WINDOWS,
                     computer_texts.TELL_WHEN_DONE],
        'advanced': [advanced_texts.PROGRAMS, advanced_texts.VIDEOS_AT_ONCE, advanced_texts.RUN_TESTS]}
    assert page.findChildren(QGroupBox) == [] and page.findChildren(QCheckBox) == []
    assert all(switch.accessibleName() for switch in page.findChildren(Switch)) and len(page.findChildren(Switch)) == 12 + len(rightclick.entries())
    assert page.overview.maximumWidth() == 860


def test_videos_at_once_is_automatic_one_or_two(window):
    stepper = window.settings_page.advanced.parallel_files
    assert stepper.value() == 0 and (stepper.minimum(), stepper.maximum()) == (0, 2)
    assert stepper.text() == 'Automatic (1)' and parallel.file_workers() == 1
    stepper.setValue(2)
    assert window.settings.get('parallel_files') == 2 and parallel.file_workers() == 2


def test_a_higher_number_from_an_edited_file_shows_as_the_most_there_is(qtbot, isolated_settings):
    isolated_settings.set('parallel_files', 9)
    window = MainWindow()
    qtbot.addWidget(window)
    assert window.settings_page.advanced.parallel_files.value() == 2 == parallel.file_workers()


def test_the_tests_to_choose_from_are_the_pages_that_are_there(window):
    combo = window.settings_page.advanced.test_suite
    assert [(combo.itemData(n), combo.itemText(n)) for n in range(combo.count())] == \
        [(suite.key, suite.title) for suite in selftest.suites()]


def test_the_shortcuts_button_asks_the_window_for_the_list(qtbot, window):
    with qtbot.waitSignal(window.settings_page.shortcuts_wanted, timeout=1000):
        window.settings_page.general.shortcuts_button.click()


def test_rarely_used_parts_fold_out_and_back(qtbot, window):
    page = window.settings_page
    window.show_tool('settings')
    page.overview.open('advanced')
    for row in (page.files.created_row, page.advanced.programs_row, page.advanced.tests_row):
        assert isinstance(row, FoldRow) and not row.is_open() and row.body.isHidden()
    assert not page.advanced.test_button.isVisible()                 # the tests start folded
    qtbot.mouseClick(page.advanced.tests_row, Qt.MouseButton.LeftButton)          # a click anywhere on the row
    assert page.advanced.tests_row.is_open() and page.advanced.test_button.isVisible()
    page.advanced.tests_row.chevron.click()                          # or its ›, which Tab reaches
    assert not page.advanced.tests_row.is_open() and page.advanced.tests_row.body.isHidden()
    page.overview.open('files')
    qtbot.mouseClick(page.files.created_row, Qt.MouseButton.LeftButton)
    assert page.files.table.isVisible()


def test_programs_summary_says_installed_or_missing(window):
    page = window.settings_page
    both = {name: (True, '1.0') for name in ('ffmpeg', 'ffprobe')}
    page.advanced.programs_row.set_open(False)
    page.advanced.show_programs(page.advanced._check_number, both)
    assert page.advanced.programs_summary.text() == advanced_texts.PROGRAMS_ALL_FOUND and page.advanced.programs_summary.property('role') == 'ok'
    assert not page.advanced.programs_row.is_open()
    page.advanced.show_programs(page.advanced._check_number, both | {'ffprobe': (False, 'not found')})
    assert page.advanced.programs_summary.text() == advanced_texts.PROGRAMS_MISSING
    assert page.advanced.programs_summary.property('role') == 'error'
    assert page.advanced.programs_row.is_open()                      # what's missing (and its Install) shows by itself


def make(guard, name='clip.mp4'):
    with guard.workspace('Convert') as work:
        (work / name).write_bytes(b'made by the app')
        return guard.finalize(work / name, guard.folder('Convert'), name, source='test', kind='convert')


def test_created_files_row_counts_them(qtbot, window, guard):
    page = window.settings_page

    def visit():
        with qtbot.waitSignal(page.files.created_read):
            page.files.refresh()
    visit()
    assert page.files.created_count.text() == 'None yet'
    make(guard)
    visit()
    assert page.files.created_count.text() == '1 file' and page.files.table.rowCount() == 0
    page.files.created_row.set_open(True)                 # (folded, the list is not filled: slow with thousands of files)
    assert page.files.table.rowCount() == 1
    shown = page.files.table.item(0, 2)
    visit()                                         # every visit: nothing new, so nothing is filled again
    assert page.files.table.item(0, 2) is shown
    make(guard)
    visit()
    assert page.files.table.rowCount() == 2 and page.files.created_count.text().startswith('2 files')


def test_with_animations_the_page_makes_room_for_a_fold(qtbot, window, monkeypatch):
    """(tests/test_frame.py looks at the pictures on the way.)"""
    from core import motion, moves
    monkeypatch.setenv(motion.ENV, 'on')

    def finish():
        qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)
    page = window.settings_page
    window.show_tool('settings')
    finish()
    page.overview.open('advanced')
    finish()
    page.advanced.tests_row.set_open(True)
    assert id(page.scroll) in moves._sheets and page.advanced.tests_row.body.isVisible()
    finish()
    page.advanced.tests_row.set_open(False)
    assert id(page.scroll) in moves._sheets
    finish()
    assert page.advanced.tests_row.body.isHidden()


def test_what_the_page_asks_for_waits_until_it_has_come_in(window, qtbot, monkeypatch):
    """The first time: programs that start and words that come in the middle of the movement would hold it up."""
    monkeypatch.setenv(motion.ENV, 'on')
    page, seen = window.settings_page, []
    monkeypatch.setattr(advanced, 'program_report', lambda: seen.append(('programs', bool(moves._sheets))) or {
        name: (True, '8.0') for name in programs.NEEDED})
    shown = page.files.show_created
    page.files.created_read.disconnect(shown)
    page.files.created_read.connect(lambda *answer: (seen.append(('files', bool(moves._sheets))), shown(*answer)))
    window.show_tool('settings')
    qtbot.waitUntil(lambda: bool(moves._sheets), timeout=3000)
    assert page.advanced.programs_summary.text() == advanced_texts.CHECKING and seen == []
    qtbot.waitUntil(lambda: page.advanced.programs_summary.text() == advanced_texts.PROGRAMS_ALL_FOUND and page.files.created_count.text() != '', timeout=5000)
    assert sorted(seen) == [('files', False), ('programs', False)]
    window.tabs.open(0)
    qtbot.waitUntil(lambda: not moves._sheets, timeout=3000)
    window.show_tool('settings')                                # from now on only the files are read again, at once
    qtbot.waitUntil(lambda: len(seen) == 3, timeout=3000)
    assert seen[2][0] == 'files' and page.advanced.programs_summary.text() == advanced_texts.PROGRAMS_ALL_FOUND


def test_a_check_asked_for_meanwhile_is_not_followed_by_the_one_that_waited(window, qtbot, monkeypatch):
    asked = []
    monkeypatch.setattr(advanced, 'program_report', lambda: asked.append(1) or {name: (True, '8.0') for name in programs.NEEDED})
    page = window.settings_page
    page.advanced.check_programs(after=100)
    page.advanced.check_programs()
    qtbot.waitUntil(lambda: page.advanced.programs_summary.text() == advanced_texts.PROGRAMS_ALL_FOUND, timeout=3000)
    qtbot.wait(200)
    assert asked == [1]
