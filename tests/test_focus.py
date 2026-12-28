"""The keyboard: a filled button (a page's one action, a dialog's button, the open page, the chosen part of a choice)
shows a ring 2 px inside its edge while the person is on the keyboard, and Tab goes through the window as it is read.
Keys and clicks are sent to hidden windows, never to the real keyboard or mouse."""
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QFileDialog, QLineEdit, QPushButton, QScrollArea, QStackedWidget, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from app import registry
from app.window import MainWindow
from core import looks, theme, widgets
from tests.pages import using

pytestmark = pytest.mark.gui

FILLED = ('main', 'primary', 'page', 'segment', 'big segment')
WORDS = 'Ágjpy ready'                           # an accent above and tails below: what a smaller room would cut first


def contrast(a: str, b: str) -> float:
    def light(colour):
        def channel(value):
            value /= 255
            return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4
        c = QColor(colour)
        return 0.2126 * channel(c.red()) + 0.7152 * channel(c.green()) + 0.0722 * channel(c.blue())
    high, low = sorted((light(a), light(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.fixture(params=['dark', 'light'])
def mode(request, app_look):
    theme.apply(request.param)
    yield request.param


def filled(kind: str):
    """A window with a text box and one filled button of this kind: (window, text box, button)."""
    host = QWidget()
    layout = QVBoxLayout(host)
    line = QLineEdit()
    layout.addWidget(line)
    if kind.endswith('segment'):
        choice = widgets.Segmented([('a', WORDS), ('b', 'Other')], 'a', big=kind == 'big segment')
        layout.addWidget(choice)
        return host, line, choice.buttons['a']
    button = widgets.button(WORDS, None, kind)
    if kind == 'page':
        button.setCheckable(True)
        button.setChecked(True)
    layout.addWidget(button)
    return host, line, button


def shown(qtbot, host):
    qtbot.addWidget(host)
    host.show()
    host.activateWindow()
    qtbot.waitExposed(host)
    qtbot.waitUntil(lambda: bool(host.windowHandle().property('_key_guard')), timeout=2000)


def press_tab(window, back=False):
    """Tab as the computer sends it: to the window, which hands it to the control that has the focus."""
    QTest.keyClick(window.windowHandle(), Qt.Key.Key_Backtab if back else Qt.Key.Key_Tab,
                   Qt.KeyboardModifier.ShiftModifier if back else Qt.KeyboardModifier.NoModifier)
    QApplication.processEvents()


def click(window, on):
    QTest.mouseClick(window.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     on.mapTo(window, on.rect().center()))
    QApplication.processEvents()


def picture(widget):
    QApplication.processEvents()
    return widget.grab().toImage()


def near(colour: QColor, expected: str) -> bool:
    other = QColor(expected)
    return max(abs(colour.red() - other.red()), abs(colour.green() - other.green()), abs(colour.blue() - other.blue())) <= 8


def ring_at(kind: str) -> tuple:
    """(the ring's two pixels, pixels of fill beside it), counted from the button's edge. A small choice has less room."""
    return ((3, 4), (2, 5, 6)) if kind == 'segment' else ((4, 5), (2, 3, 6, 7))


def ringed(image, kind: str) -> bool:
    """Is there a ring inside the left edge, with the fill before and after it?"""
    p, y = theme.PALETTE, image.height() // 2
    ring, fill = ring_at(kind)
    return (all(near(image.pixelColor(x, y), p['on_inverse']) for x in ring)
            and all(near(image.pixelColor(x, y), p['inverse']) for x in fill))


@pytest.mark.parametrize('kind', FILLED)
def test_a_filled_button_gets_a_ring_inside_its_edge_from_the_keyboard(qtbot, mode, kind):
    host, line, button = filled(kind)
    shown(qtbot, host)
    line.setFocus()
    size, at_rest = button.size(), picture(button)
    assert not ringed(at_rest, kind)
    press_tab(host)
    assert QApplication.focusWidget() is button
    image, p = picture(button), theme.PALETTE
    width, height = image.width(), image.height()
    assert button.size() == size and button.sizeHint().height() == size.height()
    ring, fill = ring_at(kind)
    for inside, colour in [(at, 'on_inverse') for at in ring] + [(at, 'inverse') for at in fill]:      # on all four sides
        for x, y in ((inside, height // 2), (width - 1 - inside, height // 2), (8, inside), (8, height - 1 - inside)):
            assert near(image.pixelColor(x, y), p[colour]), (x, y, image.pixelColor(x, y).name())
    # the words are where they were, and whole
    inner = (max(ring) + 1, max(ring) + 1, width - 2 * max(ring) - 2, height - 2 * max(ring) - 2)
    assert image.copy(*inner) == at_rest.copy(*inner)


def test_the_ring_can_be_seen_on_the_fill_as_it_is_under_the_mouse_too(mode):
    p = theme.PALETTE
    for fill in (p['inverse'], theme.mix(p['inverse'], p['ground'], 0.18), p['muted']):      # at rest, hover, pressed
        assert contrast(p['on_inverse'], fill) >= 3.0, fill


@pytest.mark.parametrize('kind', FILLED)
def test_a_click_takes_the_ring_away(qtbot, app_look, kind):
    host, line, button = filled(kind)
    shown(qtbot, host)
    line.setFocus()
    press_tab(host)
    assert ringed(picture(button), kind)
    click(host, line)
    assert not ringed(picture(button), kind)


@pytest.mark.parametrize('kind', ('main', 'primary', 'page'))
def test_no_ring_when_the_focus_moves_there_by_itself_after_a_click(qtbot, app_look, kind):
    """A box that had the focus goes away (another page, a switched-off field): Qt hands the focus on, as if by Tab."""
    host, line, button = filled(kind)
    shown(qtbot, host)
    click(host, line)
    assert QApplication.focusWidget() is line
    line.hide()
    QApplication.processEvents()
    assert QApplication.focusWidget() is button
    assert not ringed(picture(button), kind)


@pytest.mark.parametrize('app_look', looks.KEYS, indirect=True)
def test_no_ring_on_the_next_page_after_a_text_box_was_left_with_the_mouse(qtbot, app_look):
    """Nor on a button that is not filled, whose ring the style sheet draws. The first key shows where the focus is."""
    host, stack, button = QWidget(), QStackedWidget(), widgets.button('Choose file', None, 'line')
    line, second = QLineEdit(), QWidget()
    QVBoxLayout(host).addWidget(stack)
    layout = QVBoxLayout(second)
    layout.addWidget(button)
    layout.addWidget(widgets.button('Another', None, 'line'))
    stack.addWidget(line)
    stack.addWidget(second)
    shown(qtbot, host)
    click(host, line)
    assert QApplication.focusWidget() is line
    stack.setCurrentIndex(1)
    QApplication.processEvents()
    assert QApplication.focusWidget() is button

    def edge():
        image = picture(button)
        return image.pixelColor(image.width() // 2, 0).name()
    assert edge() == theme.PALETTE['edge']
    press_tab(host)
    press_tab(host, back=True)
    assert QApplication.focusWidget() is button and edge() == theme.PALETTE['text']


def test_the_arrows_take_the_ring_along_a_choice(qtbot, app_look):
    host = QWidget()
    layout = QVBoxLayout(host)
    line = QLineEdit()
    choice = widgets.Segmented([('a', 'Exact'), ('b', 'Lossless')], 'a')
    layout.addWidget(line)
    layout.addWidget(choice)
    shown(qtbot, host)
    line.setFocus()
    press_tab(host)
    QTest.keyClick(host.windowHandle(), Qt.Key.Key_Right)
    QApplication.processEvents()
    assert choice.value() == 'b' and QApplication.focusWidget() is choice.buttons['b']
    assert ringed(picture(choice.buttons['b']), 'segment') and not ringed(picture(choice.buttons['a']), 'segment')


# ---------- where Tab goes ----------

@pytest.fixture
def window(qtbot, app_look, monkeypatch):
    if QGuiApplication.styleHints().tabFocusBehavior() != Qt.TabFocusBehavior.TabFocusAllControls:
        pytest.skip('this computer is set to Tab through text boxes only')
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    made = MainWindow()
    made.resize(1280, 800)
    shown(qtbot, made)
    return made


@using('qr')
@pytest.mark.parametrize('app_look', looks.KEYS, indirect=True)
def test_no_ring_in_the_app_after_a_click_on_another_page(window, qtbot):
    """From the text box of a page to every other page, with the mouse alone."""
    def rings():
        control = QApplication.focusWidget()
        if not isinstance(control, QPushButton) or not control.isVisible():
            return None
        image = picture(control)
        return image.pixelColor(image.width() // 2, 0).name() == theme.PALETTE['text']

    def open_qr():
        for number in window.tabs.menu_pages(window.tabs.extras):
            window.tabs.open(number)
            QApplication.processEvents()
            if 'qr' in window.tool_widgets and window.tool_widgets['qr'].isVisible():
                return window.tool_widgets['qr']

    looked = 0
    for number, button in enumerate(window.tabs.groups()[0][:-1]):
        line = next(line for line in open_qr().findChildren(QLineEdit) if line.isVisible())
        click(window, line)
        assert QApplication.focusWidget() is line
        click(window, button)
        QApplication.processEvents()
        assert QApplication.focusWidget() is not line and not rings(), number
        looked += rings() is False
    assert looked


def round_trip(window, back=False) -> list:
    """The controls Tab stops at, from the window itself until it is back at the first."""
    window.setFocus()
    stops = []
    for _ in range(300):
        press_tab(window, back)
        now = QApplication.focusWidget()
        if stops and now is stops[0]:
            return stops
        assert now is not None and now not in stops, f'Tab is caught going round: {now}'
        stops.append(now)
    raise AssertionError('Tab never comes back to where it began')


def part_of(window, widget) -> int:
    for number, area in enumerate((window.title_bar, window.page_area, window.drawer, window.bottom_bar)):
        if area.isAncestorOf(widget):
            return number
    raise AssertionError(f'{widget} is in no part of the window')


def test_tab_goes_through_every_page_as_it_is_read(qtbot, window):
    ids = [tool_id for tool_id in window.tool_widgets]
    assert ids and sorted(ids) == sorted(page.spec.id for page in registry.discover())
    for tool_id in [*ids, 'settings']:
        window.show_tool(tool_id)
        QApplication.processEvents()
        stops = round_trip(window)
        parts = [part_of(window, widget) for widget in stops]
        assert parts == sorted(parts), tool_id
        names = [widget for widget in stops if part_of(window, widget) == 0]
        places = [widget.mapTo(window, QPoint(0, 0)).x() for widget in names]
        assert places == sorted(places) and 1 in parts and 3 in parts, tool_id
        assert [button for button in (page.button for page in window.tabs.pages) if button and button.isVisible()
                and button not in names] == [], tool_id
        assert not any(isinstance(widget, QScrollArea) for widget in stops), tool_id
        backwards = round_trip(window, back=True)
        assert backwards == stops[::-1], tool_id


def test_activity_stands_between_the_page_and_the_bottom_bar(qtbot, window):
    window.toggle_drawer()
    QApplication.processEvents()
    parts = [part_of(window, widget) for widget in round_trip(window)]
    assert parts == sorted(parts) and 2 in parts


def test_tab_leaves_a_table_instead_of_going_through_its_cells(qtbot, app_look):
    host = QWidget()
    layout = QVBoxLayout(host)
    table, line = QTableWidget(20, 3), QLineEdit()
    widgets.style_table(table)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    for row in range(20):
        table.setItem(row, 0, QTableWidgetItem(str(row)))
    layout.addWidget(table)
    layout.addWidget(line)
    shown(qtbot, host)
    table.setFocus(Qt.FocusReason.TabFocusReason)
    press_tab(host)
    assert QApplication.focusWidget() is line
    press_tab(host, back=True)
    assert QApplication.focusWidget() is table
