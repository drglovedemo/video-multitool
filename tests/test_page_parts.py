"""The parts all pages share: the line after saving, files copied and pasted, an empty page, Undo (core/result.py, core/clipboard.py,
core/emptypage.py, core/history.py). The clipboard is the hidden test window system's own, never the computer's."""
from __future__ import annotations

from dataclasses import dataclass, replace

import pytest
from PySide6.QtCore import QMimeData, Qt, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLineEdit, QMenu, QVBoxLayout, QWidget

from core import clipboard, page_texts as texts, result
from core.bus import Bus
from core.emptypage import EmptyPage
from core.history import History
from core.result import ResultRow
from core.toolkit import ToolSpec
from core.widgets import shortcut_text


@pytest.fixture
def bus(qapp):
    made = Bus()
    made.tools = [ToolSpec(id=name, title=title, order=10, widget='', accepts=accepts) for name, title, accepts in (
        ('trim', 'Trim', ('video',)), ('convert', 'Convert', ('video',)), ('player', 'Player', ('video', 'audio')), ('images', 'Images', ('image',)))]
    made.sent, made.said = [], []
    made.receiver = lambda target, paths, play=False: made.sent.append((target, paths, play))
    made.message.connect(made.said.append)
    return made


@pytest.fixture
def made(tmp_path):
    paths = [tmp_path / name for name in ('Clip 2.mp4', 'Clip 1.mp4', 'Clip.gif')]
    for path in paths:
        path.write_bytes(b'x')
    return paths


@pytest.fixture
def row(bus, qtbot):
    held = QWidget()
    qtbot.addWidget(held)
    inside = QVBoxLayout(held)
    inside.setContentsMargins(0, 0, 0, 0)
    it = ResultRow(bus, 'trim')
    inside.addWidget(it)
    inside.addStretch(1)
    held.resize(800, 300)
    held.show()
    it.held = held
    return it


def shown(row):
    return [key.text() for key in row.buttons if key.isVisible()]


@pytest.mark.gui
def test_with_a_file_come_the_next_steps_and_without_one_only_words(row, made, in_language):
    row.say('Mark a part first.', role='dim')
    assert not shown(row) and row.sign.isHidden() and row.words.property('role') == 'dim'
    row.say('It did not work.', sign='warning')
    assert not shown(row) and not row.sign.isHidden() and row.words.property('role') == 'warning'
    row.say('Saved.', made[:1])
    assert len(shown(row)) == 4 and [action.text() for action in row.send_button.menu.actions()] == ['Convert', 'Player']
    row.say()
    assert not shown(row) and row.words.isHidden() and row.sign.isHidden()


@pytest.mark.gui
def test_a_picture_is_not_played_and_goes_only_where_pictures_go(row, made, bus):
    row.say('Saved.', made[2:])
    assert shown(row) == [texts.SHOW_FILE, texts.COPY, texts.SEND_TO]
    assert [action.text() for action in row.send_button.menu.actions()] == ['Images']
    bus.offers = lambda target: False                           # no other page is there
    row.say('Saved.', made[:1])
    assert shown(row) == [texts.SHOW_FILE, texts.COPY]


@pytest.mark.gui
def test_play_and_send_hand_on_all_files_in_the_order_they_were_made(row, made, bus):
    row.say('Saved.', made[:2])
    assert shown(row)[0] == texts.OPEN_FOLDER
    paths = [str(path) for path in made[:2]]
    row.play_button.click()
    row.send_button.menu.actions()[0].trigger()
    assert bus.sent == [('player', paths, True), ('convert', paths, False)] and bus.said == ['Sent 2 files to Convert.']
    bus.receiver = lambda *a: 'Player is busy.'
    row.play_button.click()
    assert bus.said[-1] == 'Player is busy.'


@pytest.mark.gui
def test_show_file_marks_the_first_one(row, made, monkeypatch):
    seen = []
    monkeypatch.setattr(result, 'show_file', lambda path, parent: seen.append(path))
    row.say('Saved.', made[:2])
    row.show_button.click()
    assert seen == [made[0]]


@pytest.mark.gui
def test_under_a_list_it_says_how_many_go_and_opens_the_newest_ones_folder(row, made, bus, monkeypatch):
    seen = []
    monkeypatch.setattr(result, 'show_file', lambda path, parent: seen.append(path))
    row.say('2 done', made[:2], newest=made[1], means='all')
    assert row.send_button.text() == row.send_button.accessibleName() == texts.SEND_ALL.format(count=2)
    row.show_button.click()
    row.say('2 done', made[:2], means='chosen')
    assert row.send_button.text() == texts.SEND_CHOSEN.format(count=2) and len(row.send_button.menu.actions()) == 2
    row.show_button.click()
    assert seen == [made[1], made[0]]
    row.say('1 done', made[:1], means='all')
    assert row.send_button.text() == texts.SEND_TO              # a single file: as on every page
    row.say('Saved.', made[:2])
    assert row.send_button.text() == texts.SEND_TO
    menu = QMenu(row)
    result.add_result_actions(menu, bus, 'trim', made[:2], row, newest=made[1])
    menu.actions()[0].trigger()
    assert seen[-1] == made[1]


@pytest.mark.gui
def test_a_file_is_copied_as_a_file(row, made, bus, qtbot, monkeypatch):
    row.say('Saved.', made[:1])
    row.copy_button.click()
    data = QGuiApplication.clipboard().mimeData()
    assert [url.toLocalFile() for url in data.urls()] == [made[0].as_posix()] and clipboard.files() == [made[0].as_posix()]
    assert row.copy_button.text() == texts.COPIED and bus.said[-1] == texts.COPIED_SAID.format(count=1, keys=shortcut_text('Ctrl+V'))
    row._again.timeout.emit()
    assert row.copy_button.text() == texts.COPY
    made[0].unlink()
    row.copy_button.click()
    assert bus.said[-1] == 'Clip 2.mp4 could not be found (moved or deleted).' and row.copy_button.text() == texts.COPY
    assert clipboard.files() == [made[0].as_posix()]            # what was there stays


@pytest.mark.gui
@pytest.mark.parametrize('width', (190, 264, 480, 900))
def test_nothing_is_cut_at_any_width(row, made, width, in_language):
    row.held.resize(width, 400)
    row.say('Saved a rather long name of a video, part 2 of 3.mp4, 812 MB, 1:23.', made[:1])
    QTest.qWait(30)
    places = [key.geometry() for key in row.buttons if key.isVisible()]
    assert all(row.keys.rect().contains(place) for place in places) and row.rect().contains(row.keys.geometry())
    assert not any(one.intersects(other) for one in places for other in places if one is not other)
    assert row.words.height() >= row.words.heightForWidth(row.words.width())
    assert (row.keys.x() > row.words.x()) == (width == 900)     # beside the words, or under them
    lines = len({place.y() for place in places})
    assert lines == row.flow.lines(row.width())
    assert row.show_button.accessibleName() == texts.SHOW_FILE
    if row.show_button.text() == texts.SHOW_SHORT:              # one line less that way
        assert lines < row.flow.lines(row.width(), row._longer()) and row.show_button.toolTip() == texts.SHOW_FILE
        row.held.resize(1200, 400)
        QTest.qWait(30)
        assert row.show_button.text() == texts.SHOW_FILE and not row.show_button.toolTip()


@pytest.mark.gui
def test_a_long_name_is_shortened_and_stands_whole_in_the_tooltip(row, made):
    row.held.resize(190, 400)
    said = f'Saved as {"a_very_long_name" * 4}.mp4.'
    row.say(said, made[:1])
    QTest.qWait(30)
    assert row.text() == said == row.words.toolTip() and '…' in row.words.text()
    assert row.words.minimumSizeHint().width() <= row.words.width()


@pytest.mark.gui
def test_a_finished_row_offers_the_same_in_its_menu(bus, made, qtbot):
    parent = QWidget()
    qtbot.addWidget(parent)
    menu = QMenu(parent)
    result.add_result_actions(menu, bus, 'trim', made[:1], parent)
    assert [action.text() for action in menu.actions()] == [texts.SHOW_FILE, texts.PLAY, texts.COPY, texts.SEND_TO]
    menu.actions()[1].trigger()
    menu.actions()[2].trigger()
    assert bus.sent == [('player', [str(made[0])], True)] and clipboard.files() == [made[0].as_posix()]


# ---------- pasting ----------

@pytest.mark.gui
def test_files_copied_elsewhere_are_pasted_like_a_drop(qtbot, made):
    window, box, taken, said = QWidget(), QLineEdit(), [], []
    qtbot.addWidget(window)
    inside = QVBoxLayout(window)
    inside.addWidget(box)
    clipboard.paste_key(window, taken.append, said.append)
    window.show()
    window.activateWindow()
    window.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    qtbot.waitUntil(window.isActiveWindow, timeout=5000)
    window.setFocus()
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(made[0])), QUrl('https://example.com/film.mp4')])
    QGuiApplication.clipboard().setMimeData(data)
    QTest.keyClick(window, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert taken == [[made[0].as_posix()]] and not said
    QGuiApplication.clipboard().setText('only words')
    QTest.keyClick(window, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert len(taken) == 1 and len(said) == 1
    box.setFocus()
    QTest.keyClick(box, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert box.text() == 'only words' and len(said) == 1        # a box one writes in keeps its own


# ---------- the empty page ----------

@pytest.mark.gui
def test_an_empty_page_says_what_it_is_for(qtbot):
    pressed = []
    page = EmptyPage('Drop a video here', 'Save one or more parts of a video', [('Choose file…', lambda: pressed.append(1))])
    qtbot.addWidget(page)
    page.show()
    assert page.area.does.text() == 'Save one or more parts of a video.' and page.area.more.isHidden() and page.trouble.isHidden()
    page.buttons[0].click()
    page.say('Opening…')
    page.problem('It is damaged.')
    assert pressed == [1] and page.words.text() == 'Opening…' and page.trouble.isVisible()
    page.say()
    page.problem()
    assert page.words.text() == 'Drop a video here' and page.trouble.isHidden()


# ---------- undo ----------

@dataclass(frozen=True)
class State:
    turn: int = 0
    crop: tuple = ()


def test_undo_and_redo_step_by_step():
    history = History(State())
    assert not history.can_undo and not history.can_redo and history.undo() is None and history.redo() is None
    assert history.change(State(90)) and history.change(State(90, (1, 2)))
    assert not history.change(State(90, (1, 2)))                            # nothing is different
    assert history.undo() == State(90) and history.undo() == State() and history.undo() is None
    assert history.redo() == State(90) and history.can_redo
    history.change(State(180))
    assert not history.can_redo and history.undo() == State(90)             # another way was taken
    history.start(State(1))
    assert history.now == State(1) and not history.can_undo and not history.can_redo


def test_a_drag_is_one_step():
    history, state = History(State()), State()
    for x in range(5):
        history.change(state := replace(state, crop=(x,)), joins='crop')
    history.settle()
    for x in range(5, 9):
        history.change(state := replace(state, crop=(x,)), joins='crop')
    history.change(replace(state, turn=90), joins='turn')
    assert [history.undo().crop, history.undo().crop, history.undo()] == [(8,), (4,), State()]
    history.change(State(1), joins='turn')
    history.change(State(0), joins='turn')                                  # dragged back to where it was
    assert not history.can_undo and history.now == State()


def test_only_the_last_steps_are_kept():
    history = History(0, most=3)
    for number in range(1, 8):
        history.change(number)
    assert [history.undo(), history.undo(), history.undo(), history.undo()] == [6, 5, 4, None]
