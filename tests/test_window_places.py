"""What the window keeps ready for others (docs/contracts/window.md): Settings that waits until it is needed, a place for a quiet line above
the bottom bar, and files that only join the Player's queue."""
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from app import window as window_module
from app.window import MainWindow
from core import language, programs, settings
from core.widgets import button
from tests.pages import using

pytestmark = pytest.mark.gui


@pytest.fixture
def lazy(qtbot, app_look):
    window = MainWindow(lazy=True)
    qtbot.addWidget(window)
    window.resize(1000, 640)
    return window


# ---------- Settings waits ----------

def test_settings_is_built_after_the_window_and_all_pages(qtbot, lazy):
    assert lazy._settings_page is None and lazy.tabs.pages[-1].title == 'Settings'
    lazy.show()
    lazy.build_rest()
    qtbot.waitUntil(lambda: lazy._settings_page is not None, timeout=8000)
    assert {spec.section for spec, _empty in lazy._waiting.values()} <= {'extras'}, 'those under Extras wait until somebody wants them'
    assert lazy.stack.indexOf(lazy._settings_page) == len(lazy.tabs.pages) - 1 == lazy.stack.count() - 1


@pytest.mark.parametrize('ask', [lambda window: window.tabs.pages[-1].button.click(), lambda window: window.show_tool('settings')])
def test_settings_is_built_at_once_when_it_is_asked_for(lazy, ask):
    lazy.show()
    ask(lazy)
    assert lazy.stack.currentWidget() is lazy._settings_page and lazy._settings_page.overview.list.isVisible()
    assert lazy._waiting, 'the other pages still wait'


def test_change_in_the_bottom_bar_works_before_settings_is_there(lazy, monkeypatch, tmp_path):
    asked = []
    monkeypatch.setattr('PySide6.QtWidgets.QFileDialog.getExistingDirectory', lambda *_: asked.append(1) or '')
    lazy.bottom_bar.change_output.emit()
    assert asked == [1]


def test_updates_begin_as_soon_as_settings_is_there(qtbot, lazy, monkeypatch):
    from app.update.runner import Updates
    begun = []
    monkeypatch.setattr(Updates, 'startup', lambda self: begun.append(self))
    lazy.start_updates()
    assert begun == [] and lazy._settings_page is None
    lazy.build_all()
    assert begun == [lazy.settings_page.updates]
    lazy.start_updates()
    assert len(begun) == 2
    lazy.settings_page.updates._set_note('New version 9.9')
    assert lazy.bottom_bar.note.text() == 'New version 9.9'


def test_a_missing_program_and_a_first_start_open_setup_before_settings_was_seen(qtbot, lazy, monkeypatch):
    monkeypatch.setattr(programs, 'missing', lambda *_: ['ffmpeg'])
    lazy.show()
    lazy._programs_known(['ffmpeg'])
    assert lazy.bottom_bar.message() == window_module.texts.BAR_MISSING and lazy._settings_page is None
    setup = lazy.offer_setup(['ffmpeg'])
    assert setup.isVisible() and setup is lazy.settings_page.setup_window and setup.programs_step.isVisible()
    setup.close()
    settings.current().set(language.SETTING, None)
    assert lazy.offer_setup([]).language_step is not None


# ---------- the quiet line ----------

def test_the_line_stands_between_the_page_and_the_bottom_bar_and_takes_no_room_when_empty(qtbot, lazy):
    lazy.show()
    page, bar = lazy.page_area, lazy.bottom_bar
    assert not lazy.strip.isVisible()
    high = page.height()
    line = QLabel('Restart to finish the update')
    line.setFixedHeight(40)
    lazy.strip.show_line(line)
    QApplication.processEvents()
    assert line.isVisible() and lazy.strip.width() == lazy.centralWidget().width()
    assert lazy.strip.mapTo(lazy, QPoint(0, 0)).y() + 40 == bar.mapTo(lazy, QPoint(0, 0)).y() and page.height() == high - 40
    other = button('Another')
    lazy.strip.show_line(other)
    assert lazy.strip.line is other and line.isHidden()
    lazy.strip.clear()
    QApplication.processEvents()
    assert lazy.strip.line is None and not lazy.strip.isVisible() and page.height() == high


def test_tab_reaches_the_line_before_the_bottom_bar(qtbot, lazy):
    lazy.show()
    lazy.activateWindow()
    line = button('Restart now')
    lazy.strip.show_line(line)
    QApplication.processEvents()
    lazy.bottom_bar.button.setFocus()
    order = []
    for _ in range(120):
        QTest.keyClick(lazy.windowHandle(), Qt.Key.Key_Tab)
        QApplication.processEvents()
        order.append(QApplication.focusWidget())
        if order.count(order[0]) > 1:
            break
    if line not in order:
        pytest.skip('this computer is set to Tab through text boxes only')
    after = order[order.index(line) + 1]
    assert lazy.bottom_bar.isAncestorOf(after)


# ---------- files that only join the queue ----------

@using('player', 'convert')
def test_files_join_the_queue_and_nothing_else_changes(qtbot, lazy, tmp_path, monkeypatch):
    lazy.show_tool('convert')
    session = lazy.tool_widget('player').session
    playing = SimpleNamespace(called=[])
    monkeypatch.setattr(session, 'open', lambda entry, *_: playing.called.append(entry))
    monkeypatch.setattr(lazy, 'bring_forward', lambda: playing.called.append('forward'))
    files = [tmp_path / name for name in ('2.mp4', '10.mp4', '1.mp4')]
    for file in files:
        file.write_bytes(b'x')
    lazy.queue_paths([str(files[0])])
    qtbot.waitUntil(lambda: len(session.queue) == 1, timeout=5000)
    assert playing.called == [session.queue.entries[0]], 'the first one of an empty queue stands ready'
    session.queue.choose(session.queue.entries[0])                              # it is open now, and paused
    lazy.queue_paths([str(files[1]), str(files[2])])
    qtbot.waitUntil(lambda: len(session.queue) == 3, timeout=5000)
    assert [entry.path.name for entry in session.queue.entries] == ['2.mp4', '1.mp4', '10.mp4']
    assert len(playing.called) == 1 and session.current is session.queue.entries[0]
    assert lazy.current_id() == 'convert' and 'Added 2' in lazy.bottom_bar.message()
