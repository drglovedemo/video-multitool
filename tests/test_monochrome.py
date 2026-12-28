"""The second look, Monochrome (DESIGN.md): it is chosen in Settings, saved, and put on at once; nothing of the other look stays
behind; every control shows where the keyboard is; and its values stand in one file."""
import json
import re
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QRegion
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QLineEdit, QMenu, QPushButton, QSlider, QSpinBox, QVBoxLayout, QWidget

from app import bars, look_cards, registry, texts, texts_es_mx
from app.window import MainWindow
from core import icons, looks, motion, settings, theme, widgets
from core.stepper import Stepper
from core.toolkit import VIDEO
from tests.pages import using

pytestmark = pytest.mark.gui
ROOT = Path(__file__).resolve().parent.parent
MODES = ['light', 'dark']


def contrast(a: str, b: str) -> float:
    def light(colour):
        parts = [int(colour[at:at + 2], 16) / 255 for at in (1, 3, 5)]
        red, green, blue = (part / 12.92 if part <= 0.03928 else ((part + 0.055) / 1.055) ** 2.4 for part in parts)
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue
    high, low = sorted((light(a), light(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.fixture
def window(qtbot, app_look):
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1280, 800)
    win.show()
    qtbot.waitExposed(win)
    return win


def choose(window, key: str):
    """As a person does: its card in Settings."""
    window.settings_page.look.cards[key].click()
    QApplication.processEvents()


# ---------- the choice ----------

def test_the_look_is_monitors_until_another_is_chosen(window):
    cards = window.settings_page.look.cards
    assert settings.DEFAULTS[looks.SETTING] == looks.DEFAULT == 'monitors' and cards['monitors'].isChecked()
    assert list(cards) == list(looks.KEYS) and sum(card.isChecked() for card in cards.values()) == 1
    assert set(texts.LOOK_CHOICES) == set(texts_es_mx.LOOK_CHOICES) == set(texts.LOOK_NOTES) == set(looks.KEYS) == set(theme.LOOKS)


def test_choosing_a_look_saves_it_and_puts_it_on_at_once(window):
    window.settings.set('appearance', 'dark')
    choose(window, 'monochrome')
    assert theme.look().key == 'monochrome' and theme.PALETTE == theme.LOOKS['monochrome'].dark
    assert QApplication.instance().styleSheet() == theme.current_qss() and '/* ---------- Monochrome' in theme.current_qss()
    assert window.settings.flush()
    assert json.loads(Path(window.settings.path).read_text('utf-8'))['look'] == 'monochrome'
    again = settings.Settings(window.settings.path)             # the next start
    again.load()
    assert again.get(looks.SETTING) == 'monochrome'


def test_light_and_dark_change_inside_the_look(window):
    choose(window, 'monochrome')
    window.settings_page.set_appearance('light')
    assert theme.look().key == 'monochrome' and theme.PALETTE == theme.LOOKS['monochrome'].light
    window.settings_page.set_appearance('dark')
    assert theme.look().key == 'monochrome' and theme.PALETTE == theme.LOOKS['monochrome'].dark


@pytest.mark.parametrize('saved', ['banana', None, 3, ['monochrome'], {'look': 1}])
def test_a_saved_look_that_does_not_exist_is_monitors(qapp, app_look, saved):
    assert looks.usable(saved) == 'monitors'


# ---------- there and back ----------

def pictures(window) -> dict[str, QImage]:
    """Every page as it opens, Settings too, without the keyboard's ring (where it stands is not the look's doing)."""
    found = {}
    for number in range(len(window.tabs.pages)):
        window.tabs.open(number)
        for _ in range(3):
            QTest.qWait(20)
        for _ in range(250):                                    # with motion on: until the page has come in
            if motion.at_rest():
                break
            QTest.qWait(20)
        assert motion.at_rest()
        if focused := QApplication.focusWidget():
            focused.clearFocus()
        found[window.tabs.title(number)] = window.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    return found


def colours(image: QImage) -> dict[int, int]:
    """How many points have each colour (every second line and column)."""
    count: dict[int, int] = {}
    small = image.scaled(image.width() // 2, image.height() // 2, mode=Qt.TransformationMode.FastTransformation)
    for value in memoryview(small.constBits()).cast('I'):
        count[value & 0xffffff] = count.get(value & 0xffffff, 0) + 1
    return count


@pytest.mark.parametrize('mode', MODES)
def test_no_page_keeps_anything_of_the_look_before(window, mode, monkeypatch):
    """Switched while every page is open: no area in a colour of the other look, on any page (a few points of
    that shade are the soft edges of letters); and back again every page is exactly as before. Without the small windows on
    the cards in Settings: one of them shows the other look on purpose."""
    monkeypatch.setattr(look_cards, 'paint_window', lambda *_: None)
    window.settings_page.set_appearance(mode)
    choose(window, 'monitors')
    pictures(window)                                                # every page has been open once: nothing is still loading
    before = pictures(window)
    old, new = theme.LOOKS['monitors'].palette(mode), theme.LOOKS['monochrome'].palette(mode)
    choose(window, 'monochrome')
    for title, image in pictures(window).items():
        seen = colours(image)
        for role in ('ground', 'raised', 'field', 'live'):
            if old[role] not in new.values():
                assert seen.get(int(old[role][1:], 16), 0) < 120, f'{title}: {role} of Monitors'
        assert seen.get(int(new['ground'][1:], 16), 0) > 1000, title
    choose(window, 'monitors')
    after = pictures(window)
    settings_page = window.tabs.title(len(window.tabs.pages) - 1)
    assert [title for title in before if before[title] != after[title] and title != settings_page] == []


@using('song_video')
def test_what_is_measured_or_drawn_once_is_done_again_for_another_look(window):
    """The number box in Settings, and the colour square of Song to video."""
    window.settings_page.set_appearance('dark')
    window.show_tool('song_video')
    page, box = window.tool_widgets['song_video'], window.settings_page.findChild(Stepper).box
    square = page.swatch.pixmap().toImage()
    in_monitors, corner = box.minimumWidth(), square.pixelColor(0, 0).alpha()
    choose(window, 'monochrome')
    assert box.minimumWidth() == max(52, box.sizeHint().width()) != in_monitors
    assert corner == 255 and page.swatch.pixmap().toImage().pixelColor(0, 0).alpha() < 128
    choose(window, 'monitors')
    assert box.minimumWidth() == in_monitors and page.swatch.pixmap().toImage() == square


def test_the_looks_values_stand_in_its_own_file():
    """No page and no part of the app asks which look is on: they take what they need from theme.PALETTE and theme.look(). (The choice of
    looks, app/look_cards.py, has to know.)"""
    asks = re.compile(r"""MONOCHROME|['"]monochrome['"]|look\(\)\.key""")
    own = {'core/looks.py', 'core/monochrome.py', 'core/theme.py', 'app/texts.py', 'app/texts_es_mx.py', 'app/bars.py',
           'app/look_cards.py'}
    found = [path.relative_to(ROOT).as_posix() for folder in ('core', 'app', 'tools') for path in (ROOT / folder).rglob('*.py')
             if 'tests' not in path.parts and asks.search(path.read_text('utf-8'))]
    assert set(found) <= own


@pytest.mark.parametrize('mode', MODES)
def test_nothing_is_red(mode):
    """Greys only; amber for problems is the one colour."""
    palette = theme.LOOKS['monochrome'].palette(mode)
    assert all(colour[1:3] == colour[3:5] == colour[5:7] for role, colour in palette.items() if role != 'warning')


# ---------- edges and the keyboard ----------

def picture(host, control) -> QImage:
    """The control on the window's own ground, as in the app."""
    image = QImage(control.size(), QImage.Format.Format_RGB32)
    image.fill(QColor(theme.PALETTE['ground']))
    host.render(image, QPoint(0, 0), QRegion(QRect(control.mapTo(host, QPoint(0, 0)), control.size())))
    return image


def _button(role):
    return lambda: widgets.button('Choose files', None, role)


def _filled(maker, add):
    def make():
        widget = maker()
        add(widget)
        return widget
    return make


CONTROLS = {
    'outlined': _button('outlined'), 'line': _button('line'), 'words': _button('words'), 'plain': _button(None),
    'icon': lambda: widgets.button('', None, 'icon', icon='close'), 'menu': lambda: widgets.MenuButton('MP4', 'menu'),
    'primary': _button('primary'), 'main': _button('main'), 'text box': QLineEdit, 'number': QSpinBox,
    'list': _filled(QComboBox, lambda box: box.addItems(['One', 'Two'])), 'check box': lambda: QCheckBox('Keep the date'),
    'choice': lambda: widgets.Segmented([('a', 'One'), ('b', 'Two')], 'a'), 'switch': widgets.Switch, 'slider': lambda: QSlider(Qt.Orientation.Horizontal),
}


@pytest.mark.parametrize('app_look', ['monochrome'], indirect=True)
@pytest.mark.parametrize('mode', MODES)
@pytest.mark.parametrize('kind', CONTROLS)
def test_every_control_shows_the_keyboard(qtbot, app_look, mode, kind):
    """With the focus from the Tab key a control looks different: a line of at least 60 points that stands out 3:1."""
    theme.apply(mode)
    host = QWidget()
    layout = QVBoxLayout(host)
    first, control = QPushButton('First'), CONTROLS[kind]()
    layout.addWidget(first)
    layout.addWidget(control)
    control = control.buttons['a'] if kind == 'choice' else control
    qtbot.addWidget(host)
    host.show()
    host.activateWindow()
    qtbot.waitExposed(host)
    qtbot.waitUntil(lambda: bool(host.windowHandle().property('_key_guard')), timeout=2000)
    control.setFocusPolicy(control.focusPolicy() | Qt.FocusPolicy.TabFocus)     # (a Mac leaves buttons out)
    first.setFocus()
    QApplication.processEvents()
    size, rest = control.size(), picture(host, control)
    QTest.keyClick(host.windowHandle(), Qt.Key.Key_Tab)
    QApplication.processEvents()
    assert QApplication.focusWidget() is control
    shown = picture(host, control)
    changed = [(x, y) for x in range(rest.width()) for y in range(rest.height()) if rest.pixel(x, y) != shown.pixel(x, y)]
    strong = [at for at in changed if contrast(rest.pixelColor(*at).name(), shown.pixelColor(*at).name()) >= 3]
    assert control.size() == size, 'it must not move'
    assert len(strong) >= 60, len(strong)


@pytest.mark.parametrize('app_look', ['monochrome'], indirect=True)
@pytest.mark.parametrize('mode', MODES)
@pytest.mark.parametrize('kind', ['outlined', 'line', 'menu', 'text box', 'number', 'list'])
def test_every_key_has_an_edge_that_can_be_seen(qtbot, app_look, mode, kind):
    theme.apply(mode)
    host = QWidget()
    QVBoxLayout(host).addWidget(control := CONTROLS[kind]())
    qtbot.addWidget(host)
    host.show()
    qtbot.waitExposed(host)
    control.clearFocus()
    QApplication.processEvents()
    image, place = host.grab().toImage(), control.geometry()
    ground = theme.PALETTE['ground']
    middle = place.center()
    edges = [image.pixelColor(place.left(), middle.y()), image.pixelColor(place.right(), middle.y()),
             image.pixelColor(middle.x(), place.top()), image.pixelColor(middle.x(), place.bottom())]
    assert all(contrast(edge.name(), ground) >= 3 for edge in edges), [edge.name() for edge in edges]


@pytest.mark.parametrize('app_look', ['monochrome'], indirect=True)
@pytest.mark.parametrize('mode', MODES)
@pytest.mark.parametrize('kind', ['outlined', 'line'])
def test_a_key_that_stays_in_looks_so(qtbot, app_look, mode, kind):
    """The Player's Equalizer key: open and closed must not look the same."""
    theme.apply(mode)
    host = QWidget()
    QVBoxLayout(host).addWidget(control := CONTROLS[kind]())
    control.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    qtbot.addWidget(host)
    host.show()
    qtbot.waitExposed(host)
    control.setCheckable(True)

    def edge_and_face():
        QApplication.processEvents()
        image, place = host.grab().toImage(), control.geometry()
        return [image.pixelColor(place.left() + inside, place.center().y()).name() for inside in (0, 4)]
    out = edge_and_face()
    control.setChecked(True)
    assert edge_and_face() == [theme.PALETTE['text'], theme.PALETTE['pressed']] and out[0] != theme.PALETTE['text']


# ---------- the bar at the top ----------

@pytest.mark.parametrize('wide', [960, 1280, 1900])
def test_the_tabs_hold_every_page(qtbot, window, wide):
    """Nothing overlaps or is cut, the open page is lit also when it stands in a menu, and nothing else moves when a page of
    Extras opens."""
    choose(window, 'monochrome')
    window.resize(wide, 700)
    first = None
    for number, page in enumerate(window.tabs.pages):
        window.tabs.open(number)
        QApplication.processEvents()
        pages, ends = window.tabs.groups()
        buttons = pages + ends
        places = [button.geometry() for button in buttons]
        assert all(a.right() < b.left() for a, b in zip(places, places[1:])), page.title
        assert window.tabs.rect().contains(places[0]) and window.tabs.rect().contains(places[-1]), page.title
        assert all(button.width() >= bars.now().width(button, button.with_icon) for button in buttons)
        lit = window.tabs.lit()
        assert lit is not None and lit.words() == page.title and sum(button.isChecked() for button in buttons) == 1
        first = first or (pages[0].with_icon, places[0], places[-1])
        assert (pages[0].with_icon, places[0], places[-1]) == first, 'the bar must not jump'


def test_every_page_has_its_own_picture():
    """In the bar or in the Extras menu. A wrong name would show a stand-in without a word."""
    names = [page.spec.icon for page in registry.discover() if page.spec is not None]
    assert len(set(names)) == len(names) and all(names)
    for name in [*names, 'gear', 'toolbox', 'warning-circle']:
        assert icons.line_icon(name, '#000000') is not None and icons.line_icon(name, '#000000', filled=True) is not None, name


def drawn_in(icon, mode=QIcon.Mode.Normal) -> tuple[set, int]:
    """The colours of a menu's picture where it is solid, and how many points are drawn."""
    image = icon.pixmap(QSize(16, 16), 2.0, mode).toImage()
    points = [image.pixelColor(x, y) for x in range(image.width()) for y in range(image.height())]
    return {point.name() for point in points if point.alpha() == 255}, sum(point.alpha() > 0 for point in points)


@using('size_calc')
@pytest.mark.parametrize('mode', MODES)
def test_the_menus_at_the_top_show_each_pages_picture(window, monkeypatch, mode):
    """Extras, and More in a narrow window; in the colour of the line's words, filled for the open page. Monitors has none."""
    monkeypatch.setattr(QMenu, 'popup', lambda *_: None)
    window.settings_page.set_appearance(mode)
    window.resize(960, 700)
    choose(window, 'monochrome')
    QApplication.processEvents()
    tabs, seen = window.tabs, 0
    in_the_bar = next(number for number, page in enumerate(tabs.pages) if page.section == VIDEO)
    for button in (tabs.extras, tabs.more):
        tabs.open(in_the_bar)
        numbers = tabs.menu_pages(button)
        rest = [action.icon() for action in tabs.open_menu(button).actions()]
        assert len(rest) == len(numbers) and not any(icon.isNull() for icon in rest)
        assert len({icon.pixmap(16, 16).toImage().bits().tobytes() for icon in rest}) == len(rest), 'each its own'
        for icon in rest:
            assert drawn_in(icon)[0] == {theme.PALETTE['text']}
            assert drawn_in(icon, QIcon.Mode.Active)[0] == {theme.PALETTE['on_inverse']}
        if button is tabs.extras:
            assert button.icon_key == 'toolbox'
            tabs.open(numbers[-1])
            assert button.icon_key == tabs.pages[numbers[-1]].icon == 'calculator', 'its name in the bar comes with its picture'
            again = [action.icon() for action in tabs.open_menu(button).actions()]
            assert drawn_in(again[-1])[1] != drawn_in(rest[-1])[1] and drawn_in(again[0]) == drawn_in(rest[0])
        seen += len(rest)
    if len(tabs.pages) > 10:                    # fewer all fit into the bar
        assert tabs.menu_pages(tabs.more) and seen >= 5, 'both menus had some'
    choose(window, 'monitors')
    assert all(action.icon().isNull() for action in tabs.open_menu(tabs.extras).actions())


def test_a_page_that_is_only_a_picture_says_its_name(window):
    choose(window, 'monochrome')
    gear = window.tabs.pages[-1].button
    assert bars.now().settings_icon and gear.toolTip().startswith(gear.words()) and gear.accessibleName() == gear.words()
    choose(window, 'monitors')
    assert not gear.toolTip().startswith(gear.words())


@pytest.mark.parametrize('app_look', looks.KEYS, indirect=True)
def test_nothing_square_shows_behind_an_open_list(qtbot, app_look):
    """An open drop-down list is a see-through window: round in Monochrome, its corner a corner of the frame in Monitors."""
    from core.style import round_popup
    box = QComboBox()
    qtbot.addWidget(box)
    box.addItems(['One', 'Two'])
    box.show()
    round_popup(box)
    box.showPopup()
    opened = box.view().window()
    image = QImage(opened.size(), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    opened.render(image, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren)
    box.hidePopup()
    assert (image.pixelColor(0, 0).alpha() == 0) == (app_look.key == 'monochrome')
    assert image.pixelColor(image.width() // 2, 0).alpha() == 255


# ---------- the page's one action ----------

@using('convert')
@pytest.mark.parametrize('app_look', looks.KEYS, indirect=True)
def test_stop_keeps_its_letters_when_the_look_changes_meanwhile(window, app_look):
    """"Stop" stands in the place of the main action, in the same letters, also after light/dark or the look changes during a job."""
    window.show_tool('convert')
    options = window.tool_widgets['convert'].command
    options.show_working(True)

    def letters():
        QApplication.processEvents()
        font = options.main.font()
        return options.main.property('role'), font.pixelSize(), int(font.weight()), font.families()
    before = letters()
    assert before[:2] == ('line', theme.STRONG)
    other = next(key for key in looks.KEYS if key != app_look.key)
    for mode, look in (('light', app_look.key), ('dark', app_look.key), ('dark', other), ('light', app_look.key)):
        theme.apply(mode, look=look)
        assert letters()[1] == theme.STRONG and (look == other or letters() == before), (mode, look)
    options.show_working(False)
    assert letters()[:3] == ('main', theme.STRONG, 600)


def test_no_page_gives_a_control_a_font_by_hand():
    """Such a font is lost at the next change of the look: the style sheet's roles say how letters are."""
    found = [f'{path.relative_to(ROOT).as_posix()}: {line.strip()}' for path in (ROOT / 'tools').rglob('*.py') if 'tests' not in path.parts
             for line in path.read_text('utf-8').splitlines() if re.search(r'\bself\.\w+\.setFont\(', line)]
    assert found == []


@pytest.mark.parametrize('app_look', looks.KEYS, indirect=True)
def test_a_list_too_long_for_the_screen_has_a_ground_under_its_arrows(qtbot, app_look):
    """Such a list gets a strip at its top and its bottom to scroll with: nothing behind the window may show through there."""
    from core.style import round_popup
    box = QComboBox()
    qtbot.addWidget(box)
    box.addItems([f'Entry {number}' for number in range(200)])
    box.setCurrentIndex(100)
    box.show()
    round_popup(box)
    box.showPopup()
    opened = box.view().window()
    strips = [part.geometry() for part in opened.children() if part.inherits('QComboBoxPrivateScroller') and part.isVisible()]
    image = QImage(opened.size(), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    opened.render(image, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren)
    box.hidePopup()
    assert strips
    for strip in strips:
        at = strip.center() - QPoint(strip.width() // 4, 0)             # beside the arrow
        assert image.pixelColor(at).name() == theme.PALETTE['raised'] and image.pixelColor(at).alpha() == 255


@pytest.mark.parametrize('app_look', looks.KEYS, indirect=True)
@pytest.mark.parametrize('mode', MODES)
def test_the_arrow_of_a_switched_off_list_is_as_quiet_as_its_words(qtbot, app_look, mode):
    theme.apply(mode)
    host, box = QWidget(), QComboBox()
    QVBoxLayout(host).addWidget(box)
    qtbot.addWidget(host)
    box.addItem('')                                                     # so the arrow is all there is to see
    host.show()

    def strongest() -> float:
        QApplication.processEvents()
        image = picture(host, box)
        return max(contrast(image.pixelColor(x, y).name(), theme.PALETTE['ground']) for x in range(image.width() - 24, image.width() - 4)
                   for y in range(6, image.height() - 6))
    bright = strongest()
    box.setEnabled(False)
    quiet = contrast(theme.PALETTE['muted'], theme.PALETTE['ground'])
    assert strongest() <= quiet + 0.1 < bright


@pytest.mark.parametrize('app_look', ['monochrome'], indirect=True)
def test_the_ring_of_a_button_of_words_does_not_touch_its_letters(qtbot, app_look):
    host, control = QWidget(), widgets.button('Hello another HH', None, 'words')
    layout = QVBoxLayout(host)
    layout.addWidget(QPushButton('First'))
    layout.addWidget(control, 0, Qt.AlignmentFlag.AlignLeft)
    qtbot.addWidget(host)
    host.show()
    qtbot.waitExposed(host)
    control.clearFocus()
    QApplication.processEvents()
    rest = picture(host, control)
    control.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    host.activateWindow()
    control.setFocus(Qt.FocusReason.TabFocusReason)
    QApplication.processEvents()
    shown = picture(host, control)
    inside = QRect(1, 4, rest.width() - 2, rest.height() - 8)           # (without the ring's round corners)
    assert control.hasFocus() and shown != rest and shown.copy(inside) == rest.copy(inside), 'the line is on the edge alone; no letter moves'


@pytest.mark.parametrize('app_look', looks.KEYS, indirect=True)
def test_the_bar_stays_as_it_is_when_a_page_of_extras_opens(window, app_look):
    """At every width: no page goes into More, and the app's name does not go, because the Extras button now shows a longer name."""
    tabs = window.tabs
    inside = tabs.menu_pages(tabs.extras)
    for wide in range(960, 1300, 10):
        window.resize(wide, 700)
        seen = []
        for number in [0, *inside]:
            tabs.open(number)
            seen.append(([button.geometry() for button in tabs.groups()[0][:-1]], len(tabs.groups()[0]), tabs.brand.isVisible()))
        assert inside and all(one == seen[0] for one in seen), wide
