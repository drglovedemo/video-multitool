"""The app's own parts as they look: status words with their sign, the problem look of rows, the bottom bar's states, the
window buttons, the error page of a page that failed to load, and the signs of the window's questions. Looks only: the
behaviour tests live beside each part.

Hidden or off-screen windows only; nothing waits for an answer.
"""
import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox, QPlainTextEdit

from app import bars, parts, titlebar
from app.settings.advanced import texts as advanced_texts
from app.window import MainWindow, ToolError
from core import jobs, programs, theme
from tests.pages import using

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1200, 800)
    win.show()
    qtbot.waitExposed(win)
    return win


def test_status_words_get_a_sign_by_their_role_and_stay_plain_text(qtbot):
    status = parts.StatusLabel('Found', 'ok')
    qtbot.addWidget(status)
    assert status.text() == 'Found' and status.icon_key() == 'check' and status.contentsMargins().left() > 0
    from core.widgets import set_role
    for role, key in (('error', 'error'), ('warning', 'warning'), ('dim', None)):
        set_role(status, role)
        assert status.icon_key() == key
        assert (status.contentsMargins().left() > 0) == (key is not None)     # no empty room without a sign
    checking = parts.StatusLabel('Checking…', 'dim', idle=('dim', 'refresh'))
    qtbot.addWidget(checking)
    assert checking.icon_key() == 'refresh'


def test_a_missing_program_gets_the_problem_look_and_words_without_glyphs(qtbot, window):
    page = window.settings_page
    page.advanced.show_programs(page.advanced._check_number, {'ffmpeg': (True, 'ffmpeg 8.0'), 'ffprobe': (False, 'not found')})
    assert page.advanced.program_rows['ffprobe'].property('problem') is True
    assert not page.advanced.program_rows['ffmpeg'].property('problem')
    assert page.advanced.status['ffmpeg'].text() == 'ffmpeg 8.0' and page.advanced.status['ffmpeg'].icon_key() == 'check'
    assert page.advanced.status['ffprobe'].icon_key() == 'error' and page.advanced.programs_summary.icon_key() == 'error'
    assert page.advanced.programs_summary.text() == advanced_texts.PROGRAMS_MISSING
    page.advanced.show_programs(page.advanced._check_number, {name: (True, '1.0') for name in programs.NEEDED})
    assert not page.advanced.program_rows['ffprobe'].property('problem') and page.advanced.programs_summary.icon_key() == 'check'


def test_the_bottom_bar_shows_problems_with_a_sign_and_progress_with_its_number(qtbot, window):
    bar = window.bottom_bar
    assert bar.height() == theme.FOOTER
    bar.show_message('Something broke', error=True)
    assert bar.sign.isVisibleTo(bar) and bar.text.property('role') == 'error'
    bar.show_message('Ready', announce=False)
    assert not bar.sign.isVisibleTo(bar) and bar.text.property('role') is None
    job = window.jobs.submit('Convert 3 files', 'convert', lambda job: None, start=False, ask_before_close=False)
    job.state, job.progress = jobs.RUNNING, 42
    job.changed.emit()
    assert bar.currentMessage() == 'Convert 3 files · 42%' and not bar.sign.isVisibleTo(bar)
    job.progress = None                                      # busy without a number
    job.changed.emit()
    assert bar.currentMessage() == 'Convert 3 files'
    job.state = jobs.DONE
    job.changed.emit()


@using('convert', 'trim')
def test_the_bottom_bar_says_where_the_open_page_saves(window):
    bar = window.bottom_bar
    window.resize(1280, 800)
    folder = bar.output.text()
    window.show_tool('convert')
    window.bus.saves.emit('convert', 'Next to the originals')
    assert bar.output.text() == 'Next to the originals' and not bar.change.isVisibleTo(bar) and not bar.output.toolTip()
    window.show_output()                                        # a new output folder does not hide it
    assert bar.output.text() == 'Next to the originals'
    window.show_tool('trim')
    assert bar.output.text() == folder and bar.change.isVisibleTo(bar) and bar.output.toolTip()
    window.show_tool('convert')
    assert bar.output.text() == 'Next to the originals'
    window.bus.saves.emit('convert', '')
    assert bar.output.text() == folder and bar.change.isVisibleTo(bar)


@pytest.mark.skipif(not titlebar.IS_WINDOWS, reason='Windows draws its own window buttons')
def test_window_buttons_fill_the_bar_and_have_a_sign_in_the_colour_of_the_words(qtbot, window, app_look):
    bar = window.title_bar
    assert bar.height() == theme.BAR
    assert {(key.width(), key.height()) for key in bar.buttons.values()} == {(bars.BAR.caption, theme.BAR)}
    signs = {}
    for mode in ('light', 'dark'):
        theme.apply(mode)
        signs[mode] = [key.icon().pixmap(titlebar.GLYPH, titlebar.GLYPH).toImage() for key in bar.buttons.values()]
    assert all(light != dark for light, dark in zip(signs['light'], signs['dark']))      # they change with the look


def test_a_page_that_failed_to_load_shows_the_problem_block_and_its_details(qtbot):
    page = ToolError('Convert', 'Traceback: boom')
    qtbot.addWidget(page)
    assert page.findChild(parts.ProblemBlock) is not None
    details = page.findChild(QPlainTextEdit)
    assert details.objectName() == 'Details' and details.toPlainText() == 'Traceback: boom' and details.isReadOnly()


def test_setup_rows_with_a_missing_program_get_the_problem_look(qtbot, window, monkeypatch):
    from app.setup import runner
    from app.setup.window import SetupWindow
    missing = ['ffprobe']
    monkeypatch.setattr(runner, 'missing_programs', lambda unit: missing)
    monkeypatch.setattr(runner, 'can_install', lambda unit: True)
    setup = SetupWindow(window.settings_page.installs, None)
    qtbot.addWidget(setup)
    row = setup.rows['ffmpeg']
    assert row.frame.property('problem') is True and row.status.icon_key() == 'error'
    missing.clear()
    setup.refresh()
    assert not row.frame.property('problem') and row.status.icon_key() == 'check'


def test_questions_use_the_apps_own_sign_instead_of_the_systems(qtbot):
    box = QMessageBox(QMessageBox.Icon.Question, 'Title', 'Restart now?')
    qtbot.addWidget(box)
    parts.box_icon(box, 'refresh')
    assert box.icon() == QMessageBox.Icon.NoIcon and not box.iconPixmap().isNull()
