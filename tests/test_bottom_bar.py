"""The line at the bottom: a message too long for it ends in "…", its tooltip and screen readers have all of it, a click on it
opens Activity; the output folder and the update note give way before words are cut. Off-screen windows only."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible, QGuiApplication, QImage
from PySide6.QtWidgets import QFileDialog, QMenu

from app import window_texts
from app.window import MainWindow
from core import jobs
from core.errors import MultitoolError

pytestmark = pytest.mark.gui

LONG = ('Your settings file was damaged, so Video Multitool started with the standard settings. The old file was kept as '
        '“settings.broken-20261222-031500.json” in the same folder. <b>Not bold</b>')


@pytest.fixture
def window(qtbot, app_look):
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1000, 700)
    win.show()
    qtbot.waitExposed(win)
    qtbot.waitUntil(lambda: not win.jobs.active(), timeout=15000)
    return win


def painted_right_edge(widget) -> int:
    """The last column of the widget that has words on it."""
    picture = widget.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    empty = picture.pixel(picture.width() - 1, 0)
    return max((x for x in range(picture.width()) for y in range(0, picture.height(), 2)
                if picture.pixel(x, y) != empty), default=0)


def test_a_long_message_ends_in_an_ellipsis_and_is_kept_whole(qtbot, window):
    bar = window.bottom_bar
    bar.show_message(LONG, error=True)
    assert bar.currentMessage() == LONG and bar.text.is_cut()
    assert bar.text.shown_text().endswith('…') and LONG.startswith(bar.text.shown_text()[:-1].rstrip())
    assert 'settings.broken-20261222-031500.json' in bar.text.tip() and '&lt;b&gt;' in bar.text.tip()
    assert QAccessible.queryAccessibleInterface(bar.text).text(QAccessible.Text.Name) == LONG
    edge = painted_right_edge(bar.text)
    assert bar.text.width() // 2 < edge < bar.text.width()          # painted, and nothing is cut at the edge
    # more room: more words; a short message is whole and its tooltip only says what a click does
    fewer = len(bar.text.shown_text())
    window.resize(1500, 700)
    qtbot.waitUntil(lambda: len(bar.text.shown_text()) > fewer)
    bar.show_message('Saved 2 videos')
    assert not bar.text.is_cut() and bar.text.shown_text() == 'Saved 2 videos'
    assert 'Saved' not in bar.text.tip() and window_texts.MESSAGE_TIP in bar.text.tip()


def test_a_click_on_a_failed_jobs_words_opens_activity_on_that_job(qtbot, window):
    def fail(_job):
        raise MultitoolError('a long reason')
    failed = window.jobs.submit('Convert 3 files', 'convert', fail)
    qtbot.waitUntil(lambda: 'a long reason' in window.bottom_bar.currentMessage())
    window.drawer.tabs.setCurrentIndex(1)
    qtbot.mouseClick(window.bottom_bar.text, Qt.MouseButton.LeftButton)
    assert window.drawer.isVisible() and window.drawer.tabs.currentWidget() is window.drawer.panel
    assert window.drawer.tree.currentItem() is window.drawer.panel.items[failed]
    qtbot.mouseClick(window.bottom_bar.text, Qt.MouseButton.LeftButton)
    assert window.drawer.isVisible()                                # a second click never closes it
    window.bottom_bar.show_message('Saved 2 videos')
    assert window.bottom_bar.job is None


def test_a_running_jobs_words_lead_to_it_too(qtbot, window):
    job = window.jobs.submit('Trim 12 videos', 'trim', lambda _job: None, start=False, ask_before_close=False)
    job.state = jobs.RUNNING
    job.changed.emit()
    assert window.bottom_bar.job is job
    job.state = jobs.DONE
    job.changed.emit()


def test_the_words_can_still_be_copied(qtbot, window, monkeypatch):
    copied = []
    monkeypatch.setattr(QMenu, 'popup', lambda menu, _pos: menu.actions()[0].trigger())
    monkeypatch.setattr(QGuiApplication, 'clipboard',
                        staticmethod(lambda: type('Clip', (), {'setText': lambda self, text: copied.append(text)})()))
    window.bottom_bar.show_message(LONG)
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QContextMenuEvent
    window.bottom_bar.text.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(5, 5), QPoint(5, 5)))
    assert copied == [LONG]


@pytest.mark.parametrize('width', [960, 1280, 1700])
def test_nothing_in_the_bar_is_cut_by_its_neighbour(qtbot, qapp, app_look, in_language, width):
    """With a job running, a long output folder and a new version out, in both languages."""
    from app.activity import BottomBar
    from app.update import texts as update_texts
    manager = jobs.JobManager()
    bar = BottomBar(manager)
    qtbot.addWidget(bar)
    bar.resize(width, bar.height())
    bar.show()
    folder = 'D:/Videos of the family/Converted for the television'
    bar.show_output(folder)
    note = update_texts.NOTE_AVAILABLE.format(version='10.11.12')
    bar.show_note(note, 'tip')

    def nothing_cut():
        qapp.processEvents()
        shown = [part for part in (bar.text, bar.note, bar.output, bar.change, bar.button) if part.isVisible() and part.text()
                 or part is bar.note]
        for left, right in zip(shown, shown[1:]):
            assert left.geometry().right() < right.geometry().left()
        assert bar.button.geometry().right() <= bar.width() and bar.text.width() >= 60
        assert [part.text() for part in shown[1:] if part.width() < part.sizeHint().width()] == []
    nothing_cut()
    job = manager.submit('Convert 12 videos', 'convert', lambda job: None, start=False)
    job.state, job.progress = jobs.RUNNING, 0
    waiting = manager.submit('Trim', 'trim', lambda job: None, start=False)
    bar.refresh()
    nothing_cut()
    # what gave way is still said: by the note's name, the folder's tooltip and the button that changes it
    assert bar.note.accessibleName() == note and bar.output.toolTip() == folder and bar.change.text()
    for ended in (job, waiting):
        ended.state = jobs.DONE
    bar.refresh()


def test_the_output_folder_is_named_where_there_is_room_and_change_chooses_another(window, qtbot, monkeypatch, tmp_path):
    bar, chosen = window.bottom_bar, tmp_path / 'Films' / 'Results'
    chosen.mkdir(parents=True)
    monkeypatch.setattr(QFileDialog, 'getExistingDirectory', lambda *a, **k: str(chosen))
    window.resize(1500, 700)
    bar.change.click()
    qtbot.waitUntil(lambda: window.settings.get('output_root') == str(chosen))         # (it is checked in the background)
    assert bar.output.text() == 'Save to Films/Results' and bar.output.toolTip() == str(chosen)
    assert bar.change.text() == window_texts.CHANGE
    bar.resize(500, bar.height())
    assert bar.output.text() == '' and bar.change.text() == window_texts.SAVE_TO_SHORT      # then the button says it


def test_a_pages_own_line_is_shown_while_that_page_is_open_and_a_job_runs(window):
    here, bar = window.current_id(), window.bottom_bar
    bar.show_message(window_texts.READY)
    job = window.jobs.submit('Convert', here, lambda _job: None, start=False, ask_before_close=False)
    job.state = jobs.RUNNING
    window.bus.status.emit(here, 'Converting 2 of 5. About 4 minutes left.')
    assert bar.currentMessage() == 'Converting 2 of 5. About 4 minutes left.'
    window.show_tool('settings')
    assert bar.currentMessage() == 'Convert · 0%'                   # elsewhere: the job itself
    window.show_tool(here)
    assert bar.currentMessage() == 'Converting 2 of 5. About 4 minutes left.'
    window.bus.status.emit(here, '')
    job.state = jobs.DONE
    job.changed.emit()
    assert bar.currentMessage() == window_texts.READY


def test_the_start_up_check_does_not_wipe_a_problem_that_was_just_said(qtbot):
    """Files opened together with the app: why they were not taken may come before the programs were looked for."""
    win = MainWindow()
    qtbot.addWidget(win)
    win.bottom_bar.show_message(window_texts.NO_PAGE_TAKES, error=True)
    qtbot.waitUntil(lambda: win._programs_missing is not None, timeout=10000)
    assert win._programs_missing == [] and win.bottom_bar.currentMessage() == window_texts.NO_PAGE_TAKES


def said(qtbot, window, words):
    window.bus.message.emit(words)
    qtbot.wait(20)


def test_what_was_said_about_a_page_leaves_with_it(window, qtbot):
    bar, here = window.bottom_bar, window.current_id()
    qtbot.waitUntil(lambda: window._programs_missing is not None, timeout=10000)
    said(qtbot, window, 'The video that was open stays open.')
    window.show_tool(here)
    assert bar.currentMessage() == 'The video that was open stays open.'
    window.show_tool('settings')
    assert bar.currentMessage() == window_texts.READY and not bar.sign.isVisible()
    window.show_tool(here)
    assert bar.currentMessage() == window_texts.READY
    window._programs_said = 'Something is missing.'
    window.take_files([])                                       # refused: no page takes nothing at all
    qtbot.wait(20)
    window.show_tool('settings')
    assert bar.currentMessage() == 'Something is missing.' and bar.text.property('role') == 'error'       # still true everywhere


def test_words_that_come_with_the_change_of_page_stay(window, qtbot):
    """"Sent 1 file to Trim" is said while the page changes, before or after."""
    here = window.current_id()
    window.show_tool('settings')
    window.bus.message.emit('Sent 1 file.')
    window.show_tool(here)
    qtbot.wait(20)
    assert window.bottom_bar.currentMessage() == 'Sent 1 file.'
    window.show_tool('settings')
    assert window.bottom_bar.currentMessage() == window_texts.READY


def test_what_concerns_the_whole_app_stays_on_every_page(window, qtbot):
    window.tell_settings_not_saved('test')
    qtbot.wait(20)
    window.show_tool('settings')
    assert window.bottom_bar.currentMessage() == window_texts.SETTINGS_NOT_SAVED
