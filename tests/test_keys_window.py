"""F1 and Settings open a list of every keyboard shortcut, read from the window's own shortcuts (app/keys_window.py).
Off-screen windows only."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QPushButton, QWidget

from app import keys_window, registry, window_texts
from app.window import MainWindow
from core import texts as core_texts
from core.toolkit import VIDEO
from core.widgets import CELL_PAD, add_shortcut, shortcut_text
from tests.pages import need, using

pytestmark = pytest.mark.gui
SPECS = [loaded.spec for loaded in registry.discover()]


@pytest.fixture
def window(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    return win


def listed(window) -> dict[str, dict[str, str]]:
    return {name: {what: keys for keys, what in lines} for name, lines in keys_window.groups(window)}


def test_every_shortcut_of_the_window_has_words(window):
    """A new shortcut needs ``what=`` or ``shown_on=`` (core.widgets.add_shortcut), or F1's list would miss it."""
    without = [f'{type(key.parent()).__name__}: {key.key().toString()}'
               for key in window.findChildren(QShortcut) if not key.whatsThis()]
    assert without == []


def test_the_list_goes_page_by_page(window):
    found = listed(window)
    with_keys = []
    for spec in SPECS:
        page = window.tool_widgets[spec.id]
        with_keys += [spec.title] * bool(page.findChildren(QShortcut)) + [name for name, _keys in getattr(page, 'other_keys', list)()]
    assert list(found) == [window_texts.SHORTCUTS_EVERYWHERE, *with_keys, window_texts.SETTINGS, window_texts.ACTIVITY]
    everywhere = found[window_texts.SHORTCUTS_EVERYWHERE]
    videos = [spec.title for spec in SPECS if spec.section == VIDEO][:9]
    assert [everywhere[title] for title in videos] == [shortcut_text(f'Ctrl+{n}') for n in range(1, len(videos) + 1)]
    assert everywhere['Settings'] == shortcut_text('Ctrl+,') and everywhere['Activity'] == shortcut_text('Ctrl+J')
    assert everywhere[window_texts.SHORTCUTS] == 'F1'
    assert found[window_texts.SETTINGS] == {'Find a setting': shortcut_text('Ctrl+F')}
    # keys that do the same share one row
    assert found[window_texts.ACTIVITY][core_texts.DETAILS_KEY] == \
        ' / '.join(shortcut_text(keys) for keys in ('Return', 'Enter', 'Ctrl+I'))


def test_a_new_shortcut_is_in_the_list_by_itself(window):
    page = window.tool_widgets[SPECS[0].id]
    add_shortcut(page, 'Ctrl+K', lambda: None, what='Karaoke')
    shown = QPushButton('Fish && chips', page)
    add_shortcut(page, 'Ctrl+L', lambda: None, shown_on=shown)
    found = listed(window)[SPECS[0].title]
    assert found['Karaoke'] == shortcut_text('Ctrl+K') and found['Fish & chips'] == shortcut_text('Ctrl+L')


def test_f1_opens_it_and_esc_closes_it(qtbot, window):
    window.activateWindow()
    qtbot.keyClick(window, Qt.Key.Key_F1)
    dialog = window.findChild(keys_window.ShortcutsDialog)
    tree = dialog.tree
    assert dialog.isVisible() and [tree.topLevelItem(n).text(0) for n in range(tree.topLevelItemCount())] == list(listed(window))
    assert dialog.width() <= 960 and dialog.height() <= 600
    qtbot.keyClick(dialog, Qt.Key.Key_Escape)
    qtbot.waitUntil(lambda: window.findChild(keys_window.ShortcutsDialog) is None)


def test_the_settings_row_opens_it(qtbot, window):
    window.show_tool('settings')
    qtbot.mouseClick(window.settings_page.general.shortcuts_button, Qt.MouseButton.LeftButton)
    dialog = window.findChild(keys_window.ShortcutsDialog)
    assert dialog is not None
    dialog.reject()


@pytest.mark.parametrize('in_language', ['es-MX'], indirect=True)
def test_the_list_is_in_spanish_too(in_language, window):
    found = listed(window)
    assert list(found)[-1] == 'Actividad' and found[window_texts.SHORTCUTS_EVERYWHERE]['Configuración'] == shortcut_text('Ctrl+,')
    dialog = keys_window.ShortcutsDialog(window, keys_window.groups(window))
    assert dialog.windowTitle() == 'Atajos de teclado'


def test_shortcuts_without_words_are_left_out(qtbot):
    holder = QWidget()
    qtbot.addWidget(holder)
    assert keys_window.rows([add_shortcut(holder, 'Ctrl+K', lambda: None)]) == []


@pytest.mark.parametrize('keys', ['Space', 'Return / Enter / Ctrl+I'])
def test_the_longest_key_name_is_not_cut(qtbot, app_look, keys):
    """The column is as wide as its words with the empty room beside them."""
    dialog = keys_window.ShortcutsDialog(None, [('Player', [(keys, 'Play or pause')])])
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.waitExposed(dialog)
    tree = dialog.tree
    room = tree.header().sectionSize(1) - 2 * (CELL_PAD + 3)            # 3: Qt's own
    assert room >= tree.fontMetrics().horizontalAdvance(keys)


@using('player')
def test_the_keys_of_the_players_other_windows_are_listed_too(window):
    """They are only there while the full screen or the small window is open, so they are told by the page."""
    texts, windows = need('player.texts'), need('player.windows')
    found = listed(window)[texts.OTHER_WINDOWS]
    assert found[texts.LEAVE_FULL_SCREEN] == ' / '.join(map(shortcut_text, ('Esc', 'F')))
    assert found[texts.LEAVE_SMALL] == ' / '.join(map(shortcut_text, ('Esc', 'I'))) and found[texts.KEY_LOUDER] == shortcut_text('Up')
    page = window.tool_widgets['player']
    for made in (windows.BigView(page.session), windows.SmallWindow(page.session, None)):
        real = {key.whatsThis() for key in made.findChildren(QShortcut)}
        assert real <= set(found)
        made.deleteLater()


@using('convert', 'images', 'library', 'player', 'subtitles', 'song_video', 'join')
@pytest.mark.parametrize('pages, keys', [(('convert', 'images', 'library', 'player', 'subtitles', 'song_video', 'join'), ('Ctrl+Z', 'Ctrl+Y')),
                                         (('convert', 'images', 'library', 'player'), ('Ctrl+A',))])
def test_the_same_key_does_the_same_on_every_page_and_is_listed(window, pages, keys):
    found = {name: set(' / '.join(lines.values()).split(' / ')) for name, lines in listed(window).items()}
    for page in pages:
        title = window.tool_widgets[page] and next(spec.title for spec in SPECS if spec.id == page)
        assert {shortcut_text(key) for key in keys} <= found[title], page


@using('player')
def test_ctrl_a_selects_the_whole_queue_wherever_the_keyboard_is(qtbot, window, tmp_path):
    window.show_tool('player')
    page = window.tool_widgets['player']
    page.session.queue.add([tmp_path / f'{number}.mp4' for number in range(5)])
    page.session._new_queue()
    page._refresh()
    window.activateWindow()
    page.keys.play.setFocus()
    qtbot.keyClick(page.keys.play, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    assert len(page.queue.list.chosen()) == 5
    page.queue.open_find()
    page.queue.find.setText('mp4')
    page.queue.list.clearSelection()
    qtbot.keyClick(page.queue.find, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    assert page.queue.find.selectedText() == 'mp4' and page.queue.list.chosen() == []
