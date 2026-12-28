"""Files handed to a page: sent from another one, dropped on the window, or added to a list.

A refused transfer must never look like a success: the Bus returns the page's reason, the sender shows it, and nothing is
queued for later. Adding files tells apart "added", "already in the list", "nothing usable" and "nothing found". No dialog
waits in these tests.
"""
import pytest
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import QMessageBox

from app import registry, window_texts
from app.window import OPENED_FILES_GO_TO, MainWindow
from core import clipboard
from core import page_texts
from core.bus import Bus, busy_note, intake_note, missing_note
from tests.pages import using

pytestmark = pytest.mark.gui
SPECS = [loaded.spec for loaded in registry.discover()]
TAKERS = [spec for spec in SPECS if 'video' in spec.accepts]


def test_intake_notes_tell_the_cases_apart():
    assert intake_note(3, 0, 0) == 'Added 3 files.'
    assert intake_note(1, 2, 1) == 'Added 1 file. 2 already in the list. Skipped 1 that could not be used.'
    assert intake_note(0, 1, 0) == 'That file is already in the list.'
    assert intake_note(0, 2, 0) == 'Those files are already in the list.'
    assert intake_note(0, 0, 2).startswith('Nothing was added: 2 files could not be used')
    assert intake_note(0, 0, 0) == 'Nothing was added: no videos were found there.'
    assert busy_note('Trim') == 'Trim is busy. No files were added. Try again when it finishes.'


def test_the_bus_reports_a_refusal_and_does_not_switch_pages():
    bus = Bus()
    shown, taken = [], []
    bus.show_tool.connect(shown.append)
    bus.files.connect(lambda target, paths: taken.append(target))
    bus.receiver = lambda target, paths: busy_note('Trim')
    assert bus.send('trim', ['/a.mp4']) == busy_note('Trim') and shown == [] and taken == []
    bus.receiver = lambda target, paths: None
    assert bus.send('trim', ['/a.mp4']) is None and shown == ['trim'] and taken == ['trim']


@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    win = MainWindow()
    qtbot.addWidget(win)
    return win


@pytest.fixture
def taken(window, monkeypatch):
    """[(page, paths)]: what each page was given. The pages do nothing with it."""
    given = []
    for name, page in window.tool_widgets.items():
        if hasattr(page, 'accept_files'):
            for way in ('accept_files', 'play_files'):
                if hasattr(page, way):
                    monkeypatch.setattr(page, way, lambda paths, name=name: given.append((name, paths)))
    return given


def data_of(*urls) -> QMimeData:
    data = QMimeData()
    data.setUrls(list(urls))
    return data


def drop(window, *paths):
    data = data_of(*(QUrl.fromLocalFile(str(path)) for path in paths))
    window.dropEvent(QDropEvent(QPointF(10, 10), Qt.DropAction.CopyAction, data, Qt.MouseButton.LeftButton,
                                Qt.KeyboardModifier.NoModifier))


def test_every_page_that_says_it_accepts_files_can_take_them(window):
    for spec in SPECS:
        assert bool(spec.accepts) == hasattr(window.tool_widgets[spec.id], 'accept_files'), spec.id


@pytest.mark.parametrize('spec', TAKERS, ids=lambda spec: spec.id)
def test_a_drop_goes_to_the_open_page_that_takes_videos(window, taken, spec, tmp_path):
    clip = tmp_path / 'beach.mp4'
    clip.write_bytes(b'x')
    window.show_tool(spec.id)
    drop(window, clip)
    assert [(name, [QUrl.fromLocalFile(path) for path in paths]) for name, paths in taken] == \
        [(spec.id, [QUrl.fromLocalFile(str(clip))])]
    assert window.current_id() == spec.id


@using('player')
@pytest.mark.parametrize('spec', TAKERS, ids=lambda spec: spec.id)
def test_opened_files_go_to_one_page_whichever_is_open(window, taken, spec, tmp_path):
    window.show_tool(spec.id)
    window.open_paths([str(tmp_path / 'beach.mp4')])
    assert [name for name, _paths in taken] == [OPENED_FILES_GO_TO] == [window.current_id()] == ['player']


@using('convert')
def test_opened_files_go_to_the_open_page_when_that_page_is_not_there(window, taken, monkeypatch, tmp_path):
    monkeypatch.setattr(window.bus, 'tools', [spec for spec in window.bus.tools if spec.id != OPENED_FILES_GO_TO])
    window.show_tool('convert')
    window.open_paths([str(tmp_path / 'beach.mp4')])
    assert [name for name, _paths in taken] == ['convert']


@using('player')
def test_the_rest_of_an_opened_selection_is_marked_as_such(window, monkeypatch, tmp_path):
    marks = []
    for way in ('accept_files', 'play_files'):
        monkeypatch.setattr(window.tool_widgets['player'], way, lambda paths: marks.append(window.bus.rest))
    window.open_paths([str(tmp_path / 'one.mp4')])
    window.open_paths([str(tmp_path / 'two.mp4')], True)
    assert marks == [False, True]


@using('trim')
def test_files_copied_in_explorer_are_pasted_into_the_open_page(window, taken, tmp_path):
    clip = tmp_path / 'beach.mp4'
    clip.write_bytes(b'x')
    paste = next(key for key in window.findChildren(QShortcut) if key.key() == QKeySequence(clipboard.PASTE) and key.parent() is window)
    window.show_tool('trim')
    clipboard.copy_files([clip])
    paste.activated.emit()
    assert [(name, [QUrl.fromLocalFile(path) for path in paths]) for name, paths in taken] == [('trim', [QUrl.fromLocalFile(str(clip))])]
    QGuiApplication.clipboard().setText('only words')
    paste.activated.emit()
    assert len(taken) == 1 and window.bottom_bar._message


def test_a_drop_on_settings_opens_the_first_page_that_takes_it(window, taken, tmp_path):
    window.show_tool('settings')
    drop(window, tmp_path)                                      # a folder: tried as videos
    assert [name for name, _paths in taken] == [TAKERS[0].id] and window.current_id() == TAKERS[0].id


def page_for(window, *paths):
    return window.taker([str(path) for path in paths])


@using('song_video', 'convert', 'adjust', 'private_info')
def test_music_goes_to_the_page_that_is_made_for_music(window, tmp_path):
    """It went to Remove private info, the first in the menu that takes music at all."""
    for page in ('convert', 'adjust'):
        window.show_tool(page)
        assert page_for(window, tmp_path / 'song.mp3') == 'song_video'
    window.show_tool('private_info')
    assert page_for(window, tmp_path / 'song.mp3') == 'private_info'


@using('images', 'song_video', 'convert', 'qr')
def test_a_folder_goes_to_the_open_page(window, tmp_path):
    for page in ('images', 'song_video', 'convert'):
        window.show_tool(page)
        assert page_for(window, tmp_path) == page
    window.show_tool('qr')                      # takes no files
    assert page_for(window, tmp_path) == TAKERS[0].id
    window.show_tool('images')
    assert page_for(window, tmp_path, tmp_path / 'a.mp4') == TAKERS[0].id


def test_a_drop_on_a_busy_page_is_reported_in_the_bottom_bar_and_goes_nowhere_else(window, taken, monkeypatch, tmp_path):
    busy = TAKERS[-1]
    window.show_tool(busy.id)
    monkeypatch.setattr(window.tool_widgets[busy.id], 'accept_files', lambda paths: busy_note(busy.title))
    drop(window, tmp_path / 'beach.mp4')
    assert window.bottom_bar.currentMessage() == busy_note(busy.title)
    assert window.bottom_bar.text.property('role') == 'error' and taken == []


def test_files_no_page_can_use_are_said(window, taken, monkeypatch, tmp_path):
    monkeypatch.setattr(window.bus, 'tools', [])
    drop(window, tmp_path / 'beach.mp4')
    assert window.bottom_bar.currentMessage() == window_texts.NO_PAGE_TAKES and taken == []


def test_a_page_that_breaks_while_taking_files_says_so_and_the_log_has_the_reason(window, monkeypatch, tmp_path):
    def breaks(_paths):
        raise RuntimeError('boom')
    window.show_tool('settings')
    monkeypatch.setattr(window.tool_widgets[TAKERS[0].id], 'accept_files', breaks)
    lines = []
    monkeypatch.setattr(window.sink, 'write', lines.append)
    drop(window, tmp_path / 'beach.mp4')
    assert window.bottom_bar.currentMessage() == window_texts.FILES_NOT_ADDED
    assert window.stack.currentWidget() is window.settings_page and any('boom' in line for line in lines)


def test_a_link_from_the_web_is_not_taken(window):
    """The mouse shows it at once: this app downloads nothing."""
    def enters(url) -> bool:
        data = data_of(url)
        event = QDragEnterEvent(QPoint(10, 10), Qt.DropAction.CopyAction, data, Qt.MouseButton.LeftButton,
                                Qt.KeyboardModifier.NoModifier)
        event.ignore()
        window.dragEnterEvent(event)
        return event.isAccepted()
    assert not enters(QUrl('https://example.com/beach.mp4'))
    assert enters(QUrl.fromLocalFile('/beach.mp4'))


@using('convert')
def test_adding_only_files_already_in_the_list_or_nothing_usable_says_which(qtbot, window, sources, tmp_path):
    convert = window.tool_widgets['convert']
    qtbot.waitUntil(lambda: window._programs_missing is not None, timeout=10000)        # the start-up check has said "Ready"

    def add(path) -> str:
        window.bottom_bar.show_message('')
        convert.accept_files([str(path)])
        qtbot.waitUntil(lambda: not window.jobs.active() and not convert._reading, timeout=20000)
        return window.bottom_bar.currentMessage()

    assert add(sources / 'clip.mp4') == '' and len(convert.rows) == 1       # the new row says it
    assert add(sources / 'clip.mp4') == intake_note(0, 1, 0)
    assert add(tmp_path / 'gone.mp4') == missing_note(['gone.mp4'])
    empty = tmp_path / 'Empty folder'
    empty.mkdir()
    assert add(empty) == page_texts.NONE_THERE.format(wanted='videos')
    assert len(convert.rows) == 1
