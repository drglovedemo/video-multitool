"""The order of the tabs at the top is the person's own: it is kept, what goes by it follows it, and Settings, Look puts the standard one back.
(The bar alone, the mouse and the menus: tests/test_tab_drag.py; the rules: tests/test_pageorder.py.)"""
from __future__ import annotations

import json

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app import bars, keys_window, registry, titlebar, window_texts
from app.settings.look import texts as look_texts
from app.window import MainWindow
from core import sendto, settings, theme
from core.settings import TAB_ORDER
from core.toolkit import EXTRAS
from core.widgets import shortcut_text
from tests.tab_hand import LEFT, PRESS, Hand

pytestmark = pytest.mark.gui
SPECS = [loaded.spec for loaded in registry.discover()]
BAR = [spec.id for spec in SPECS if spec.section != EXTRAS]
UNDER = [spec.id for spec in SPECS if spec.section == EXTRAS]


@pytest.fixture
def window(qtbot, app_look):
    return open_window(qtbot)


def open_window(qtbot, **how) -> MainWindow:
    win = MainWindow(**how)
    qtbot.addWidget(win)
    win.resize(1440, 700)
    win.show()
    qtbot.waitExposed(win)
    QApplication.processEvents()
    return win


def ids(window) -> list[str]:
    return [window._places[number].id for number in window.tabs.line]


def number(window, page: str) -> int:
    return [place.id for place in window._places].index(page)


def pull(window, page: str, x: int = 0):
    hand = Hand(window.tabs)
    hand.press(window.tabs.pages[number(window, page)].button)
    hand.to(x)
    hand.let_go()


LAST = BAR[-1]
MOVED = [LAST, *BAR[:-1]]


def test_the_order_is_saved_at_once_and_is_there_from_the_first_moment(qtbot, window):
    assert ids(window) == BAR and settings.current().get(TAB_ORDER) is None
    pull(window, LAST)
    assert ids(window) == MOVED
    assert settings.current().flush() and json.loads(settings.current().path.read_text('utf-8'))[TAB_ORDER] == {'bar': MOVED, 'extras': UNDER}
    settings.reset()
    again = MainWindow(lazy=True)
    qtbot.addWidget(again)
    assert ids(again) == MOVED, 'before it is shown'
    assert list(again.tool_widgets) == [LAST] == [again.current_id()], 'the first page is the first tab'


def test_what_goes_by_the_order_follows_it(qtbot, window):
    pull(window, LAST)
    tabs, title = window.tabs, {spec.id: spec.title for spec in SPECS}
    for place, page in enumerate(MOVED[:9], 1):
        assert tabs.pages[number(window, page)].button.toolTip().splitlines()[-1].endswith(shortcut_text(f'Ctrl+{place}'))
        window.activateWindow()
        QTest.keyClick(window, getattr(Qt.Key, f'Key_{place}'), Qt.KeyboardModifier.ControlModifier)
        assert window.current_id() == page
    assert all('\n' not in tabs.pages[number(window, page)].button.toolTip() for page in MOVED[9:])
    everywhere = {what: keys for keys, what in dict(keys_window.groups(window))[window_texts.SHORTCUTS_EVERYWHERE]}
    assert [everywhere[title[page]] for page in MOVED[:9]] == [shortcut_text(f'Ctrl+{place}') for place in range(1, len(MOVED[:9]) + 1)]
    listed = [name for name, _lines in keys_window.groups(window) if name in title.values()]
    assert listed == [title[page] for page in [spec.id for spec in window.bus.tools] if title[page] in listed]
    assert [spec.id for spec in window.bus.tools if spec.id in BAR] == MOVED
    sent = [spec.id for spec in sendto.targets(window.bus, 'nobody') if spec.id in BAR]
    assert sent == [page for page in MOVED if page in sent] and len(sent) > 2


def test_tab_and_the_arrows_go_as_the_bar_is_read(qtbot, window):
    pull(window, LAST)
    tabs = window.tabs
    window.activateWindow()
    row = [button for group in tabs.groups() for button in group]
    row[0].setFocus(Qt.FocusReason.TabFocusReason)
    for button in row[1:]:
        QTest.keyClick(QApplication.focusWidget(), Qt.Key.Key_Tab)
        assert button.hasFocus()
    for button in reversed(row[:-1]):
        QTest.keyClick(QApplication.focusWidget(), Qt.Key.Key_Left)
        assert button.hasFocus()


def test_the_last_tabs_go_into_more(window):
    pull(window, LAST)
    window.resize(960, 700)
    QApplication.processEvents()
    inside = [window._places[number].id for number in window.tabs.menu_pages(window.tabs.more)]
    assert inside and inside == MOVED[-len(inside):]


def test_pages_are_built_in_the_new_order(qtbot):
    order = list(reversed(BAR))
    settings.current().set(TAB_ORDER, {'bar': order, 'extras': UNDER})
    window = MainWindow(lazy=True)
    qtbot.addWidget(window)
    window.build_rest()
    qtbot.waitUntil(lambda: window._settings_page is not None, timeout=10000)
    assert list(window.tool_widgets) == order
    window.build_all()


def test_a_page_moved_into_the_bar_is_built_and_numbered_like_the_others(qtbot):
    moved = UNDER[0]
    settings.current().set(TAB_ORDER, {'bar': [BAR[0], moved], 'extras': [*BAR[1:], *UNDER[1:]]})
    window = MainWindow(lazy=True)
    qtbot.addWidget(window)
    window.build_rest()
    qtbot.waitUntil(lambda: window._settings_page is not None, timeout=10000)
    assert list(window.tool_widgets) == [BAR[0], moved] and len(window._page_keys) == 2
    window.show()
    window.tabs.show_in_bar(number(window, BAR[1]))
    assert ids(window) == [BAR[0], moved, BAR[1]] and len(window._page_keys) == 3
    window.tabs.put_under_extras(number(window, moved))
    assert [key.whatsThis() for key in window._page_keys] == [window.tabs.title(number(window, page)) for page in (BAR[0], BAR[1])]


def test_a_new_page_and_one_that_is_gone(qtbot, app_look, monkeypatch):
    real = registry.discover()
    new = BAR[2]
    settings.current().set(TAB_ORDER, {'bar': [LAST, 'karaoke', *[page for page in BAR[:-1] if page != new]], 'extras': [*UNDER, 'tarot']})
    window = open_window(qtbot)
    assert ids(window) == [LAST, *BAR[:-1]], 'behind the page that stands before it as standard'
    monkeypatch.setattr(registry, 'discover', lambda: [loaded for loaded in real if loaded.name != BAR[1]])
    settings.current().set(TAB_ORDER, {'bar': MOVED, 'extras': UNDER})
    window = open_window(qtbot)
    assert ids(window) == [page for page in MOVED if page != BAR[1]] and settings.current().problem is None


def test_a_page_that_does_not_load_keeps_its_place(qtbot, app_look, monkeypatch):
    real = registry.discover()
    broken = [loaded for loaded in real if loaded.name != LAST] + [registry.LoadedTool(LAST, None, 'Traceback: boom')]
    monkeypatch.setattr(registry, 'discover', lambda: broken)
    settings.current().set(TAB_ORDER, {'bar': [BAR[0], LAST, *BAR[1:-1]], 'extras': UNDER})
    assert ids(open_window(qtbot)) == [BAR[0], LAST, *BAR[1:-1]]


@pytest.mark.parametrize('broken', [7, ['player'], {'bar': ['player', 'player'], 'extras': []}, {'bar': ['karaoke'], 'extras': []}])
def test_a_damaged_setting_gives_the_standard_order_without_a_word(qtbot, app_look, broken):
    settings.current().set(TAB_ORDER, broken)
    assert settings.current().flush()
    settings.reset()
    window = open_window(qtbot)
    assert ids(window) == BAR and settings.current().problem is None
    assert settings.current().get(TAB_ORDER) is None and not window.settings_page.look.standard_order.isEnabled()


@pytest.mark.parametrize('in_language', ['en', 'es-MX'], indirect=True)
def test_settings_puts_the_standard_order_back(qtbot, app_look, in_language):
    window = open_window(qtbot)
    look = window.settings_page.look
    assert not look.standard_order.isEnabled() and look.standard_order.toolTip() == look_texts.TABS_IS_STANDARD
    pull(window, LAST)
    assert look.standard_order.isEnabled() and look.standard_order.toolTip() == ''
    window.show_tool('settings')
    window.settings_page.overview.open('look')
    look.standard_order.click()
    assert ids(window) == BAR and not look.standard_order.isEnabled() and settings.current().get(TAB_ORDER) is None
    assert window.tabs.pages[number(window, LAST)].button.toolTip().splitlines()[-1].endswith(shortcut_text(f'Ctrl+{len(BAR)}'))


@pytest.mark.parametrize('typed', ['order', 'tabs', 'move', 'pestañas', 'orden', 'mover'])
@pytest.mark.parametrize('in_language', ['en', 'es-MX'], indirect=True)
def test_the_search_finds_the_row_in_both_languages(window_in, typed):
    view = window_in.settings_page.overview
    view.box.setText(typed)
    row = window_in.settings_page.look.standard_order.parentWidget()
    while not hasattr(row, 'title'):
        row = row.parentWidget()
    assert row.isVisible() and row.title.text() == look_texts.TABS


@pytest.fixture
def window_in(qtbot, app_look, in_language):
    window = open_window(qtbot)
    window.settings_page.advanced.check_programs = lambda **_: None
    window.show_tool('settings')
    return window


def test_a_screen_reader_hears_the_new_place(window, monkeypatch):
    from app import window as module
    said = []
    monkeypatch.setattr(module, 'tell_reader', lambda _widget, words: said.append(words))
    pull(window, LAST)
    window.tabs.put_under_extras(number(window, LAST))
    title = window.tabs.title(number(window, LAST))
    assert said == [f'{title}: 1 of {len(BAR)}', f'{title}: under Extras']


def test_a_tab_never_moves_the_window_and_the_free_room_still_does(window, monkeypatch):
    """What Windows is told about each place of the bar (the real thing: tests/test_tab_drag_windows.py); a Mac's own way beside it."""
    mover, asked = titlebar._Mover(window), []
    monkeypatch.setattr(type(window.windowHandle()), 'startSystemMove', lambda *_: asked.append(1) or True, raising=False)
    window.title_bar.installEventFilter(mover)
    pull(window, LAST)
    assert asked == [] and ids(window) == MOVED
    hand = Hand(window.tabs)
    free = window.tabs.pages[window.tabs.line[-1]].button.geometry().right() + 40
    hand.send(PRESS, QPoint(free, 20), LEFT, LEFT)
    assert asked == [1]
    hand.let_go()


@pytest.mark.parametrize('mode', ['light', 'dark'])
@pytest.mark.parametrize('system', ['Windows', 'Mac'])
def test_the_bar_looks_as_ever_in_another_order(qtbot, app_look, monkeypatch, mode, system):
    """On a Mac the window's own buttons stand at the left. Two bars with the same pages in the same order look the same, however it came."""
    monkeypatch.setattr(titlebar, 'IS_WINDOWS', system == 'Windows')
    monkeypatch.setattr(titlebar, 'IS_MAC', system == 'Mac')
    theme.apply(mode)
    seen = []
    for pulled in (True, False):
        window = MainWindow()
        qtbot.addWidget(window)
        window.resize(1280, 700)
        window.show()
        qtbot.waitExposed(window)
        bar, last = window.tabs, number(window, BAR[4])
        assert bar.mapTo(window, QPoint(0, 0)).x() == (titlebar.MAC_BUTTONS if system == 'Mac' else 0)
        if pulled:
            hand = Hand(bar)
            hand.press(bar.pages[last].button)
            hand.to(0)
            assert bar.pages[last].button.x() == bars.BAR.left
            hand.let_go()
        else:
            assert bar.line[0] == last, 'the second window has the order of the first'
            bar.open(last)
        window.setFocus()
        QApplication.processEvents()
        seen.append(window.title_bar.grab().toImage())
        window.hide()
    assert seen[0] == seen[1]
