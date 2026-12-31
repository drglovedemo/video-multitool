"""Keyboard shortcuts, screen-reader names, window size, texts that differ per system.

Hidden windows only; key presses are sent to the window by the test, never to the real keyboard. Tests that go page by page
take the pages from ``tools/``.
"""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QAbstractSlider, QAbstractSpinBox, QApplication, QComboBox,
                               QFileDialog, QHeaderView, QLineEdit, QScrollArea, QScrollBar, QWidget)

from app import registry
from app.settings.advanced import section as advanced
from app.setup import runner, sources
from app.setup import texts as setup_texts
from app.window import MINIMUM_SIZE, MainWindow, default_size
from core import system, theme
from core.errors import ToolNotFound
from core.toolkit import VIDEO
from core.widgets import header_width, shortcut_text

pytestmark = pytest.mark.gui
SPECS = [loaded.spec for loaded in registry.discover()]
PAGES = [spec.id for spec in SPECS]
CONTROLS = (QAbstractButton, QLineEdit, QComboBox, QAbstractSpinBox, QAbstractSlider, QAbstractItemView)


@pytest.fixture
def window(qtbot, monkeypatch):
    for name in ('getOpenFileName', 'getOpenFileNames'):
        monkeypatch.setattr(QFileDialog, name, lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    win.activateWindow()
    qtbot.waitExposed(win)
    return win


def press(qtbot, window, keys):
    """The key arrives where the focus is, as from a keyboard."""
    combo = QKeySequence(keys)[0]
    qtbot.keyClick(QApplication.focusWidget() or window, combo.key(), combo.keyboardModifiers())
    # Let go of Ctrl explicitly: otherwise Qt keeps thinking it is held, and later tests that select table
    # rows would toggle the selection instead.
    qtbot.keyRelease(window, Qt.Key.Key_Control)


def test_ctrl_numbers_open_the_pages_in_the_bar_and_ctrl_comma_settings(qtbot, window):
    pages = window.tabs.pages
    keys = {f'Ctrl+{place}': number for place, number in
            enumerate([number for number, page in enumerate(pages) if page.section == VIDEO][:9], 1)}
    keys['Ctrl+,'] = len(pages) - 1
    for combo, number in [*keys.items(), ('Ctrl+1', keys['Ctrl+1'])]:
        press(qtbot, window, combo)
        assert window.tabs.current() == number, combo
        assert shortcut_text(combo) in pages[number].button.toolTip()
    assert pages[keys['Ctrl+,']].title == 'Settings'
    if system.IS_MAC:
        assert shortcut_text('Ctrl+1') == '⌘1'          # Qt turns Ctrl into the Cmd key on a Mac


@pytest.mark.parametrize('name', PAGES)
def test_a_pages_keys_work_while_it_is_shown_and_only_then(qtbot, window, name):
    page = window.tool_widgets[name]
    fired = []
    for shortcut in page.findChildren(QShortcut):
        shortcut.activated.disconnect()                 # what the key does is the page's own tests' matter
        shortcut.activated.connect(lambda keys=shortcut.key().toString(): fired.append(keys))
    shortcuts = page.findChildren(QShortcut)
    every = sorted({shortcut.key().toString() for shortcut in shortcuts})
    window.show_tool('settings')
    for keys in every:
        press(qtbot, window, keys)
    assert fired == []
    button = window.tabs.pages[PAGES.index(name)].button
    if button is None:                      # a page in the Extras menu
        window.show_tool(name)
    else:
        qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    assert window.stack.currentWidget() is page
    for keys in every:
        press(qtbot, window, keys)
    # Keys of one part only (a list, a box) want the focus in it; those of a part that is not there yet, an empty list, do nothing.
    waiting = [shortcut for shortcut in shortcuts if shortcut.key().toString() not in fired]
    assert all(shortcut.context() in (Qt.ShortcutContext.WidgetShortcut, Qt.ShortcutContext.WidgetWithChildrenShortcut) for shortcut in waiting)
    there = [shortcut for shortcut in waiting if shortcut.parent().isVisible()]
    for shortcut in there:
        shortcut.parent().setFocus()
        press(qtbot, window, shortcut.key().toString())
    assert sorted(fired) == sorted(set(every) - {shortcut.key().toString() for shortcut in waiting if shortcut not in there})


def without_name(part: QWidget) -> list[str]:
    """The controls a screen reader would announce without saying what they are."""
    own = [control for control in part.findChildren(QWidget) if isinstance(control, CONTROLS)
           and control.window() is part.window()                    # not the lists inside drop-downs
           and not isinstance(control, (QScrollBar, QHeaderView)) and not isinstance(control.parent(), QAbstractSpinBox)
           and control.isVisibleTo(part)]
    assert own
    return [f'{type(control).__name__} in {type(control.parent()).__name__}' for control in own
            if not QAccessible.queryAccessibleInterface(control).text(QAccessible.Text.Name).strip()]


@pytest.mark.parametrize('name', [*PAGES, 'settings'])
def test_every_control_of_a_page_has_a_name_for_screen_readers(window, name):
    window.show_tool(name)
    assert without_name(window.stack.currentWidget()) == []


def test_every_control_around_the_pages_has_a_name_for_screen_readers(window):
    window.toggle_drawer()
    assert without_name(window.title_bar) + without_name(window.bottom_bar) + without_name(window.drawer) == []


def test_window_fits_a_small_screen():
    width, height = default_size()
    assert width <= 1440 and height <= 900
    assert MINIMUM_SIZE[0] <= 1366 - 16 and MINIMUM_SIZE[1] <= 768 - 40 - 40     # taskbar + title bar


def test_activitys_headers_are_not_cut_off(qtbot, window, app_look):
    window.resize(*MINIMUM_SIZE)
    window.toggle_drawer()
    qtbot.wait(30)
    tree = window.drawer.tree
    header = tree.header()
    named = [column for column in range(header.count()) if tree.headerItem().text(column)]
    assert len(named) == 3
    assert [column for column in named if tree.columnWidth(column) < header_width(header, column)] == []


def test_quiet_buttons_have_a_hover_shade():
    for mode, palette in theme.PALETTES.items():
        assert f'QPushButton:hover {{ background: {palette["hover"]}; }}' in theme.build_qss(palette)
        assert palette['hover'] not in (palette['ground'], palette['raised']), mode


def test_settings_page_scrolls_instead_of_squeezing(qtbot, window):
    window.resize(*MINIMUM_SIZE)
    window.show_tool('settings')
    page = window.settings_page
    page.overview.open('advanced')
    for row in (page.advanced.programs_row, page.advanced.tests_row):
        row.set_open(True)
    page.overview.box.setText('a')              # the longest there is: most settings of every section
    qtbot.wait(30)
    scroll = page.findChild(QScrollArea)
    content = scroll.widget()
    assert scroll.verticalScrollBar().maximum() > 0 and scroll.horizontalScrollBar().maximum() == 0
    assert content.height() >= content.minimumSizeHint().height()


@pytest.mark.parametrize('installable', [True, False])
def test_a_missing_program_says_what_can_be_done_on_this_computer(monkeypatch, installable):
    def gone(name):
        raise ToolNotFound(name)
    monkeypatch.setattr(advanced.proc, 'version', gone)
    monkeypatch.setattr(runner, 'can_install', lambda unit: installable)
    for found, text in advanced.program_report().values():
        assert not found and (setup_texts.BUTTON_INSTALL + ',' in text) == installable and 'Browse…' in text


def test_installing_by_hand_is_explained_for_this_system():
    assert ('brew install ffmpeg' in sources.manual('ffmpeg')) == system.IS_MAC
