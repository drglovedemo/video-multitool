"""No words are cut off, in either language: every page, Settings and the bars, at the smallest window and a usual one.

Measured with the app's own fonts, sizes and colours (``app_look``). The pages are the ones in ``tools/``, each empty and in
every state it brings pictures of (``tools/<id>/tests/scenes.py``), so a new page is covered by adding its folder. The bar at
the top is measured with all the planned pages too.
"""
import importlib
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject, QPoint, Qt, Signal
from PySide6.QtGui import QFontMetrics, QTextDocument
from PySide6.QtWidgets import QAbstractButton, QApplication, QFileDialog, QLabel, QPushButton, QTreeWidget, QWidget

from app import registry, titlebar
from app.update import panel, runner
from app.window import MINIMUM_SIZE, MainWindow
from core import motion, settings, texts
from core.columns import Columns
from core.flow import FlowRow

pytestmark = pytest.mark.gui
ROOT = Path(__file__).resolve().parent.parent
PAGES = [loaded.name for loaded in registry.discover()]
SIZES = [(960, 600), (1280, 800)]


@pytest.fixture
def window(qtbot, app_look, monkeypatch):
    for name in ('getOpenFileName', 'getOpenFileNames'):
        monkeypatch.setattr(QFileDialog, name, lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(*MINIMUM_SIZE)
    win.show()
    qtbot.waitExposed(win)
    return win


# ---------- measuring ----------

def words_of(label: QLabel) -> str:
    """What a label says, without its markup."""
    if label.textFormat() == Qt.TextFormat.RichText or '<' in label.text() and Qt.mightBeRichText(label.text()):
        document = QTextDocument()
        document.setHtml(label.text())
        return document.toPlainText()
    return label.text()


def label_problem(label: QLabel) -> str:
    """Why a label does not show all its words, or ''."""
    if hasattr(label, 'is_cut'):                # shortens what it paints and shows the whole words when pointed at
        return ''
    room, needed = label.size(), label.sizeHint()
    if label.wordWrap():
        high = label.heightForWidth(room.width())
        longest = max(QFontMetrics(label.font()).horizontalAdvance(word) for word in words_of(label).split())
        if high > room.height():
            return f'{high} px high, has {room.height()}'
        return f'its longest word is {longest} px, has {room.width()}' if longest > label.contentsRect().width() else ''
    if needed.width() > room.width():
        return f'{needed.width()} px wide, has {room.width()}'
    high = QFontMetrics(label.font()).height() * (words_of(label).strip().count('\n') + 1)      # the lines themselves
    return f'{high} px high, has {room.height()}' if high > room.height() else ''


def cut_off(part: QWidget) -> list[str]:
    """The buttons and labels in ``part`` that do not show all their words, with the reason."""
    found, measured = [], 0
    for widget in part.findChildren(QWidget):
        if not isinstance(widget, (QAbstractButton, QLabel)) or not widget.isVisibleTo(part) or widget.window() is not part.window():
            continue
        words = words_of(widget) if isinstance(widget, QLabel) else widget.text()
        if not words.strip():
            continue
        measured += 1
        if isinstance(widget, QLabel):
            problem = label_problem(widget)
        else:
            has, needs = widget.width(), widget.sizeHint().width()
            problem = f'{needs} px wide, has {has}' if needs > has else ''
        around, place = widget.parentWidget().rect(), widget.geometry()
        if isinstance(widget, QAbstractButton):                 # its words are in the middle; a frame may touch the edge
            spare = max(0, place.height() - QFontMetrics(widget.font()).height()) // 2
            place.adjust(0, spare, 0, -spare)
        if not problem and not around.contains(place):
            problem = f'{place.getRect()} sticks out of {around.getRect()}'
        if problem:
            found.append(f'{type(widget).__name__} {words[:60]!r}: {problem}')
    assert measured, 'nothing was measured'
    return found


class _Ready(QObject):
    """Updates with a version that is ready, for the line over the bottom bar."""
    changed = Signal()
    state, finishing, prepared = runner.READY, False, SimpleNamespace(release=SimpleNamespace(version='99.5.0'))

    def restart_now(self):
        pass


def with_the_line(qtbot, window) -> list[str]:
    """What is cut off on the open page while "Version … is ready" stands over the bottom bar, in the smallest window."""
    panel.show_line(window.strip, _Ready(window))
    resize(qtbot, window, SIZES[0])
    found = cut_off(window.stack.currentWidget()) + cut_off(window.strip)
    if window.page_area.mapTo(window, QPoint(0, window.page_area.height())).y() > window.strip.mapTo(window, QPoint()).y():
        found.append('the page reaches under the line')
    window.strip.clear()
    return found


def settle(qtbot):
    """A control shown for the first time gets its look only then, and what changes its height in a new size is laid out once more: on a
    slow computer that takes longer."""
    def places():
        return [(widget.geometry().getRect(), widget.isVisible()) for top in QApplication.topLevelWidgets() for widget in top.findChildren(QWidget)]
    before = None
    for _ in range(40):
        qtbot.wait(30)
        if before == (before := places()):
            break


def resize(qtbot, window, size):
    window.resize(*size)
    settle(qtbot)
    assert window.size().toTuple() == size, f'the window needs {window.minimumSizeHint().toTuple()}'


def test_the_measuring_finds_words_that_are_cut_off(qtbot, app_look):
    holder = QWidget()
    qtbot.addWidget(holder)
    button, line, wrapped = QPushButton('Choose a folder', holder), QLabel('Save to Videos', holder), QLabel('one two three ' * 9, holder)
    wrapped.setWordWrap(True)
    holder.resize(600, 300)
    for number, widget in enumerate((button, line, wrapped)):
        widget.setGeometry(0, number * 90, 300, 80)
    holder.show()
    assert cut_off(holder) == []
    button.resize(40, 30)
    line.resize(40, 30)
    wrapped.resize(300, 14)
    assert len(cut_off(holder)) == 3
    button.setGeometry(500, 0, 300, 80)
    assert 'sticks out' in cut_off(holder)[0]


# ---------- every page, Settings, Activity ----------

@pytest.mark.parametrize('name', [*PAGES, 'settings'])
def test_no_words_are_cut_off_on_any_page(qtbot, in_language, window, name):
    window.show_tool(name)
    for size in SIZES:
        resize(qtbot, window, size)
        assert cut_off(window.stack.currentWidget()) == [], size
    assert with_the_line(qtbot, window) == []


def scenes_of(name: str) -> dict:
    if not (ROOT / 'tools' / name / 'tests' / 'scenes.py').is_file():
        return {}
    return importlib.import_module(f'tools.{name}.tests.scenes').SCENES


@pytest.mark.parametrize('name', PAGES)
def test_no_words_are_cut_off_in_any_state_a_page_has_pictures_of(qtbot, in_language, window, name, tmp_path, monkeypatch):
    from design import clips
    monkeypatch.setattr(clips, 'FOOTAGE', tmp_path / 'none')        # small clips made here, the same on every computer
    monkeypatch.setattr(window.tool_widgets[name], 'can_close', lambda: True, raising=False)      # no question about what is marked
    problems = {}
    for scene, show in scenes_of(name).items():
        window.resize(*SIZES[0])
        show(window, tmp_path)
        for size in SIZES:
            resize(qtbot, window, size)
            if found := cut_off(window.stack.currentWidget()):
                problems[scene, size] = found
        if found := with_the_line(qtbot, window):
            problems[scene, 'with the line'] = found
    for job in window.jobs.active():
        job.cancel()
    assert problems == {}


def test_settings_folded_out_and_with_missing_programs_cuts_nothing(qtbot, in_language, window):
    """The overview, every section with all there can be in it, and a search that shows most of them together."""
    window.show_tool('settings')
    page = window.settings_page
    advanced, view = page.advanced, page.overview
    advanced._check_number += 1                                     # the real check's answer comes too late to count
    advanced.show_programs(advanced._check_number, {name: (False, 'x' * 9 + ' not found ' * 9) for name in advanced.status})
    for row in (page.files.created_row, advanced.programs_row, advanced.tests_row):
        row.set_open(True)
    page.general.show_language_state('en' if in_language != 'en' else 'es-MX')          # with its Restart now
    page.files._say_output('A folder that cannot be used, and why. ' * 5, 'error')
    for show in (view.home, *(lambda key=key: view.open(key) for key in view.rows), lambda: view.box.setText('a')):
        show()
        for size in SIZES:
            resize(qtbot, window, size)
            assert cut_off(page) == [], (view.open_key, size)


def test_activity_cuts_nothing_while_a_job_runs(qtbot, in_language, window):
    job = window.jobs.submit('Convert beach.mp4', 'convert', lambda _job: None, start=False, ask_before_close=False)
    job.state = 'Running'
    job.changed.emit()
    window.toggle_drawer()
    for tab in range(window.drawer.tabs.count()):
        window.drawer.tabs.setCurrentIndex(tab)
        for size in SIZES:
            resize(qtbot, window, size)
            assert cut_off(window.drawer) == [], (tab, size)
    job.state = 'Done'
    job.changed.emit()


def test_activity_opens_smaller_on_a_small_window_and_can_be_dragged_taller(qtbot, window):
    drawer, split = window.drawer, window.split
    for name in PAGES:                                              # no page is squeezed below what it needs
        window.show_tool(name)
        window.toggle_drawer()
        settle(qtbot)
        page = window.stack.currentWidget()
        assert page.height() >= page.minimumSizeHint().height() and drawer.height() >= drawer.MIN_HEIGHT, name
        window.toggle_drawer()
    assert window._drawer_height < drawer.HEIGHT                    # 960×600: smaller than usual
    window.resize(1400, 1000)
    window.toggle_drawer()
    settle(qtbot)
    sizes = split.sizes()
    split.setSizes([sizes[0] - 100, sizes[1] + 100])                # what dragging the line does
    assert split.sizes()[1] == sizes[1] + 100


# ---------- the bar at the top ----------

@pytest.fixture
def all_planned_pages(monkeypatch, in_language):
    """Every planned page is in the menu; the ones that are not made yet as empty stand-ins."""
    from design import scenes
    for name in ('discover', 'widget_class'):                       # fake_pages replaces both: put back afterwards
        monkeypatch.setattr(registry, name, getattr(registry, name))
    scenes.fake_pages()
    return scenes.PLANNED


def bar_problems(window) -> list[str]:
    """Cut-off words, names over each other, and pages that cannot be reached."""
    bar = window.tabs
    shown = sorted((key for key in bar.findChildren(QPushButton) if key.isVisible()), key=lambda key: key.x())
    found = cut_off(window.title_bar)
    found += [f'{left.text()!r} lies over {right.text()!r}' for left, right in zip(shown, shown[1:])
              if left.geometry().intersects(right.geometry())]
    in_menus = [number for key in (bar.more, bar.extras) if key.isVisible() for number in bar.menu_pages(key)]
    reached = in_menus + [number for number, page in enumerate(bar.pages) if page.button is not None and page.button.isVisible()]
    if sorted(reached) != list(range(len(bar.pages))):
        found.append(f'reached {sorted(reached)} of {len(bar.pages)} pages')
    return found


def check_the_bar(qtbot, window):
    for size in SIZES:
        resize(qtbot, window, size)
        for number, page in enumerate(window.tabs.pages):
            window.tabs.open(number)
            assert bar_problems(window) == [], (size, page.title)
            lit = [key.accessibleName() for key in window.tabs.findChildren(QPushButton) if key.isVisible() and key.isChecked()]
            assert lit == [page.title], size                        # the bar always says where you are


def test_the_bar_at_the_top_cuts_nothing(qtbot, in_language, window):
    check_the_bar(qtbot, window)


def test_the_bar_at_the_top_has_room_for_all_the_planned_pages(qtbot, all_planned_pages, window):
    assert len(window.tabs.pages) == len(all_planned_pages) + 1 == 15
    check_the_bar(qtbot, window)
    window.resize(*MINIMUM_SIZE)
    settle(qtbot)
    bar = window.tabs
    menus = [key for key in (bar.more, bar.extras) if key.isVisible()]
    assert menus                                                    # not all of them have a place of their own
    for key in menus:
        names = [action.text().replace('&&', '&') for action in bar.open_menu(key).actions()]
        assert names == [bar.title(number) for number in bar.menu_pages(key)] != []


def test_nothing_is_left_of_the_stand_ins_afterwards():
    assert [loaded.name for loaded in registry.discover()] == PAGES and registry.discover.__module__ == registry.__name__


# ---------- the window's own buttons, fullscreen ----------

@pytest.mark.skipif(not titlebar.IS_WINDOWS, reason='Windows draws its own window buttons')
def test_window_buttons_fit_and_follow_the_window_state(qtbot, window):
    bar = window.title_bar
    minimize, maximize, close = bar.buttons.values()
    assert [button.accessibleName() for button in (minimize, maximize, close)] == ['Minimize', 'Maximize', 'Close']
    assert all(bar.rect().contains(button.geometry()) and not button.icon().isNull() for button in bar.buttons.values())
    assert close.geometry().right() == bar.rect().right()

    qtbot.mouseClick(maximize, Qt.MouseButton.LeftButton)
    assert window.isMaximized() and maximize.accessibleName() == maximize.toolTip() == 'Restore'
    qtbot.mouseClick(maximize, Qt.MouseButton.LeftButton)
    assert not window.isMaximized() and maximize.accessibleName() == 'Maximize'
    qtbot.mouseClick(minimize, Qt.MouseButton.LeftButton)
    assert window.isMinimized()
    window.showNormal()


@pytest.mark.skipif(not titlebar.IS_WINDOWS, reason='F11 is the Windows fullscreen shortcut')
@pytest.mark.parametrize('maximized', [False, True])
def test_f11_keeps_the_pages_in_the_bar_and_restores_the_previous_window_state(qtbot, window, maximized):
    normal_geometry = window.geometry()
    if maximized:
        window.showMaximized()
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow)

    qtbot.keyClick(window, Qt.Key.Key_F11)
    assert window.isFullScreen() and window.tabs.isVisible()
    assert not any(button.isVisible() for button in window.title_bar.buttons.values())
    assert window.centralWidget().graphicsEffect() is None

    qtbot.keyClick(window, Qt.Key.Key_F11)
    assert not window.isFullScreen() and all(button.isVisible() for button in window.title_bar.buttons.values())
    assert window.isMaximized() == maximized
    window.showNormal()
    assert window.geometry() == normal_geometry


@pytest.mark.skipif(not titlebar.IS_WINDOWS, reason='F11 is the Windows fullscreen shortcut')
@pytest.mark.parametrize('maximized', [False, True])
def test_f11_moves_there_and_back(qtbot, window, monkeypatch, maximized):
    if maximized:
        window.showMaximized()
        qtbot.wait(20)
    was, flight = window.geometry(), window.title_bar.flight
    monkeypatch.setenv(motion.ENV, 'on')
    for full in (True, False):
        window.title_bar.toggle_fullscreen()
        assert window.isFullScreen() == full and flight.under_way            # done at once; what moves is a picture of it
        qtbot.waitUntil(lambda: not flight.under_way and motion.at_rest(), timeout=5000)
        assert window.centralWidget().graphicsEffect() is None
    assert window.geometry() == was and window.isMaximized() == maximized


@pytest.mark.skipif(not titlebar.IS_WINDOWS, reason='F11 is the Windows fullscreen shortcut')
def test_the_way_to_the_full_screen_ends_when_motion_is_turned_off_midway(qtbot, window, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    window.title_bar.toggle_fullscreen()
    assert window.isFullScreen() and window.title_bar.flight.under_way
    monkeypatch.setenv(motion.ENV, 'off')
    window.title_bar.toggle_fullscreen()
    assert not window.isFullScreen() and not window.title_bar.flight.under_way
    qtbot.waitUntil(motion.at_rest, timeout=1000)


# ---------- rows that wrap ----------

def test_a_flow_row_wraps_instead_of_cutting_buttons(qtbot, app_look):
    holder = QWidget()
    qtbot.addWidget(holder)
    row = FlowRow(holder)
    buttons = [QPushButton(f'Button number {n}') for n in range(5)]
    for widget in buttons:
        row.addWidget(widget)
    holder.resize(900, 200)
    holder.show()
    qtbot.waitExposed(holder)
    one_line = row.heightForWidth(2000)
    assert row.heightForWidth(300) > one_line * 2            # narrow: several lines
    holder.resize(300, row.heightForWidth(300))
    settle(qtbot)
    assert cut_off(holder) == [] and len({b.y() for b in buttons}) > 1


def test_a_flow_row_keeps_the_items_after_its_stretch_on_the_right(qtbot, app_look):
    holder = QWidget()
    qtbot.addWidget(holder)
    row = FlowRow(holder)
    left, right = QPushButton('Left'), QPushButton('Convert')
    row.addWidget(left)
    row.add_stretch()
    row.addWidget(right)
    holder.resize(600, row.heightForWidth(600))
    holder.show()
    qtbot.waitExposed(holder)
    assert left.x() == 0 and right.geometry().right() == 599 and left.y() == right.y()      # one line, both edges
    narrow = max(left.sizeHint().width(), right.sizeHint().width()) + 20        # too narrow for both
    holder.resize(narrow, row.heightForWidth(narrow))
    settle(qtbot)
    assert right.y() > left.y() and right.geometry().right() == narrow - 1                 # wrapped, still right


# ---------- lists: which columns are shown (their widths: tests/test_look_shared.py) ----------

def columns_of(qtbot, names, **options) -> Columns:
    view = QTreeWidget()
    qtbot.addWidget(view)
    view.setHeaderLabels(names)
    return Columns(view, names, key=('some_list', 'hidden_columns'), **options)


def test_hidden_columns_come_back_from_the_menu_and_the_choice_is_remembered(qtbot):
    names = ['File', 'Size', 'Codec', 'Notes']
    columns = columns_of(qtbot, names, hidden=(3,))

    def entry(name):
        return next((action for action in columns.menu().actions() if action.text() == name), None)

    def hidden(which=columns) -> list[str]:
        return [name for column, name in enumerate(names) if which.view.isColumnHidden(column)]

    assert hidden() == ['Notes'] and entry('File') is None              # the column that names the row is never hidden
    entry('Size').trigger()
    assert hidden() == ['Size', 'Notes'] and not entry('Size').isChecked()
    assert hidden(columns_of(qtbot, names, hidden=(3,))) == ['Size', 'Notes']       # the next start
    entry('Size').trigger()
    entry('Notes').trigger()
    assert hidden() == []
    entry(texts.RESET_COLUMNS).trigger()
    assert hidden() == ['Notes']


def test_a_column_added_later_stays_hidden_for_someone_who_chose_columns_before(qtbot):
    """The remembered choice does not name it: it must not turn up by surprise."""
    settings.current().update_section('some_list', hidden_columns=['Size'])
    names = ['File', 'Size', 'Codec', 'Notes']
    columns = columns_of(qtbot, names, hidden=(2, 3), added=(2,))
    assert columns.hidden() == {1, 2}                                   # "Notes" was there before, and wanted
    columns.set_shown(2, True)                                          # asked for: remembered from now on
    assert columns_of(qtbot, names, hidden=(2, 3), added=(2,)).hidden() == {1}
