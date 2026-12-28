"""Settings, Look: a card per look with a small drawing of the app in it."""
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QAccessible, QColor, QEnterEvent, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from app import look_cards, texts, texts_es_mx
from app.window import MainWindow
from core import icons, looks, theme

pytestmark = pytest.mark.gui
MODES = ['light', 'dark']


@pytest.fixture
def window(qtbot, app_look):
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1280, 800)
    win.show()
    qtbot.waitExposed(win)
    win.show_tool('settings')
    win.activateWindow()
    QApplication.processEvents()
    win.settings_page.scroll.ensureWidgetVisible(win.settings_page.look)
    return win


def drawn(look: looks.Look, mode: str) -> QImage:
    image = QImage(280, 176, QImage.Format.Format_RGB32)
    painter = QPainter(image)
    look_cards.paint_window(painter, QRectF(0, 0, 280, 176), look, mode)
    painter.end()
    return image


def colours(image: QImage) -> dict[str, int]:
    count: dict[str, int] = {}
    for x in range(image.width()):
        for y in range(image.height()):
            name = image.pixelColor(x, y).name()
            count[name] = count.get(name, 0) + 1
    return count


def ringed(card) -> bool:
    """Is there a line outside the card's edge?"""
    image = card.grab().toImage()
    at = image.pixelColor(1, image.height() // 2)
    return at.alpha() == 255 and at.name() == theme.PALETTE['text']


@pytest.mark.parametrize('key', looks.KEYS)
@pytest.mark.parametrize('mode', MODES)
def test_the_small_window_is_drawn_in_the_looks_own_colours(qapp, key, mode):
    look = theme.LOOKS[key]
    p, seen = look.palette(mode), colours(drawn(look, mode))
    for role in ('ground', 'raised', 'inverse', 'hover', 'edge', 'live', 'text'):
        assert seen.get(p[role], 0) >= 20, role
    for sample in theme.SAMPLES[0]:
        assert seen.get(sample, 0) > 100, 'a finished video is in colour'


def test_a_changed_colour_shows_in_the_small_window(qapp):
    from dataclasses import replace
    look = theme.LOOKS['monitors']
    other = replace(look, dark={**look.dark, 'ground': '#123456'})
    assert colours(drawn(other, 'dark')).get('#123456', 0) > 1000


def test_every_picture_of_the_small_window_is_there():
    for _, name in look_cards.PAGES:
        assert icons.line_icon(name, '#000000') is not None and icons.line_icon(name, '#000000', filled=True) is not None, name


@pytest.mark.parametrize('ratio', [1, 1.25, 1.5, 2])
@pytest.mark.parametrize('wide', [240, 292])
def test_the_smallest_pictures_lose_nothing(qapp, wide, ratio):
    """Drawn a few px high they fell apart into dots: as much of them must be there as in a large picture, wherever they stand."""
    def ink(image) -> float:
        return sum(255 - image.pixelColor(x, y).lightness() for x in range(image.width()) for y in range(image.height())) / 255

    for _, name in (*look_cards.PAGES, (0, 'gear')):
        large = QImage(256, 256, QImage.Format.Format_RGB32)
        large.fill(QColor('white'))
        painter = QPainter(large)
        painter.drawPixmap(QRectF(0, 0, 256, 256), icons.line_icon(name, '#000000', 128, filled=True), QRectF(0, 0, 256, 256))
        painter.end()
        for x in (20, 41, 63):
            image = QImage(round(60 * ratio), round(30 * ratio), QImage.Format.Format_RGB32)
            image.setDevicePixelRatio(ratio)
            image.fill(QColor('white'))
            painter = QPainter(image)
            small = look_cards._Window(painter, QRectF(0, 0, wide, wide * 440 / 700), theme.LOOKS['monochrome'], 'light')
            small.picture(name, '#000000', x, 30)
            painter.end()
            dots = round(look_cards.PICTURE * small.scale * ratio)
            assert ink(image) / dots ** 2 == pytest.approx(ink(large) / 256 ** 2, rel=0.12), (name, x)


def test_the_small_windows_are_light_or_dark_like_the_app(window):
    page = window.settings_page
    for mode in MODES:
        page.set_appearance(mode)
        QApplication.processEvents()
        for key, card in page.look.cards.items():
            assert colours(card.grab().toImage()).get(theme.LOOKS[key].palette(mode)['ground'], 0) > 1000, (key, mode)


def test_a_click_anywhere_on_a_card_chooses_it(window):
    cards = window.settings_page.look
    chosen = []
    cards.picked.connect(chosen.append)
    card = cards.cards['monochrome']
    QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=QPoint(card.width() // 2, 60))
    assert theme.look().key == 'monochrome' == window.settings.get(looks.SETTING) and card.isChecked()
    QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=QPoint(card.width() - 20, card.height() - 20))
    assert chosen == ['monochrome'], 'the chosen one again changes nothing'
    assert not card.hasFocus() and not ringed(card)


@pytest.mark.parametrize('app_look', looks.KEYS, indirect=True)
def test_a_card_fades_its_look_under_the_mouse(window, monkeypatch):
    """There and back, with steps between when movements are on."""
    from core import motion
    card = next(card for card in window.settings_page.look.cards.values() if not card.isChecked())
    steps, rest = [], card.grab().toImage()
    monkeypatch.setattr(motion, 'enabled', lambda: True)
    update = card.update
    monkeypatch.setattr(card, 'update', lambda: (steps.append(card._hover), update()))
    for target, turn in ((1.0, card.enterEvent), (0.0, card.leaveEvent)):
        steps.clear()
        turn(QEnterEvent(QPointF(9, 9), QPointF(9, 9), QPointF(9, 9)) if target else QEvent(QEvent.Type.Leave))
        for _ in range(100):
            if motion.at_rest():
                break
            QTest.qWait(10)
        assert steps[-1] == target and any(0 < step < 1 for step in steps)
        assert (card.grab().toImage() == rest) == (target == 0)


@pytest.mark.parametrize('app_look', looks.KEYS, indirect=True)
def test_the_keyboard_reaches_the_chosen_card_and_the_arrows_choose(window, app_look):
    """Tab goes to the chosen card only, and on to the next setting; Left and Right choose at once, and the ring goes along."""
    page = window.settings_page
    page.look.cards[app_look.key].click()
    other = next(key for key in looks.KEYS if key != app_look.key)
    page.appearance.setFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(page.appearance, Qt.Key.Key_Tab)
    chosen, beside = page.look.cards[app_look.key], page.look.cards[other]
    assert QApplication.focusWidget() is chosen and ringed(chosen) and not ringed(beside)
    QTest.keyClick(chosen, Qt.Key.Key_Right if app_look.key == looks.KEYS[0] else Qt.Key.Key_Left)
    QApplication.processEvents()
    assert QApplication.focusWidget() is beside and beside.isChecked() and theme.look().key == other
    assert ringed(beside) and not ringed(chosen)
    QTest.keyClick(beside, Qt.Key.Key_Tab)
    assert QApplication.focusWidget() is page.animations
    QTest.keyClick(page.animations, Qt.Key.Key_Backtab)
    assert QApplication.focusWidget() is beside


def test_a_screen_reader_hears_what_each_card_is(window):
    cards = window.settings_page.look
    assert cards.accessibleName() == texts.LOOK
    for key, card in cards.cards.items():
        heard = QAccessible.queryAccessibleInterface(card)
        assert heard.role() == QAccessible.Role.RadioButton
        assert heard.text(QAccessible.Text.Name) == texts.LOOK_CHOICES[key]
        assert heard.text(QAccessible.Text.Description) == texts.LOOK_NOTES[key]
        assert bool(heard.state().checked) == (key == 'monitors')


@pytest.mark.parametrize('width, lines', [(828, 1), (2 * look_cards.SMALLEST + look_cards.BETWEEN, 1),
                                          (2 * look_cards.SMALLEST + look_cards.BETWEEN - 1, 2), (look_cards.SMALLEST, 2)])
@pytest.mark.parametrize('words', [texts, texts_es_mx])
def test_the_cards_wrap_and_their_words_fit(qtbot, app_look, monkeypatch, words, width, lines):
    for name in ('LOOK', 'LOOK_CHOICES', 'LOOK_NOTES'):
        monkeypatch.setattr(texts, name, getattr(words, name))
    cards = look_cards.LookCards('monitors')
    qtbot.addWidget(cards)
    places = cards.places(width)
    assert len({place.top() for place in places}) == lines
    assert all(QRect(0, 0, width, cards.heightForWidth(width)).contains(place) for place in places)
    assert not places[0].intersects(places[1])
    assert all(place.height() >= card.heightForWidth(place.width()) for place, card in zip(places, cards.cards.values()))


def test_both_cards_fit_beside_each_other_in_a_small_window(qtbot, app_look):
    """In a window 560 px wide with the usual margins."""
    host = QWidget()
    column = QVBoxLayout(host)
    column.setContentsMargins(theme.SIDE, theme.SIDE, theme.SIDE, theme.SIDE)
    column.addWidget(cards := look_cards.LookCards('monochrome'))
    column.addStretch()
    qtbot.addWidget(host)
    host.resize(560, 500)
    host.show()
    qtbot.waitExposed(host)
    first, second = (card.geometry() for card in cards.cards.values())
    assert host.width() == 560 and first.top() == second.top() and first.right() < second.left()
    assert cards.rect().contains(first) and cards.rect().contains(second)


def test_monochrome_comes_first(qtbot, app_look):
    cards = look_cards.LookCards('monitors')
    qtbot.addWidget(cards)
    assert list(cards.cards) == ['monochrome', 'monitors'] and cards.value() == 'monitors'


def test_the_choice_can_be_set_and_only_a_person_is_reported(qtbot, app_look):
    cards, told = look_cards.LookCards('monitors'), []
    qtbot.addWidget(cards)
    cards.picked.connect(told.append)
    cards.set_value('monochrome')
    assert cards.value() == 'monochrome' and cards.cards['monochrome'].isChecked() and told == []
    assert theme.look().key == 'monitors', 'the cards put nothing on by themselves'
    theme.apply('light')                                    # light and dark leave the choice alone
    assert cards.value() == 'monochrome'
    cards.cards['monitors'].click()
    assert told == ['monitors'] == [cards.value()]


def test_the_cards_follow_a_look_that_is_put_on_elsewhere(qtbot, app_look):
    cards, told = look_cards.LookCards('monitors'), []
    qtbot.addWidget(cards)
    cards.picked.connect(told.append)
    theme.apply('dark', look='monochrome')
    assert cards.value() == 'monochrome' and cards.cards['monochrome'].isChecked() and told == []


def test_the_cards_change_their_language_while_they_are_open(qtbot, app_look):
    from core import language
    cards = look_cards.LookCards('monitors')
    qtbot.addWidget(cards)
    cards.resize(520, 400)
    cards.show()
    try:
        language.use(language.SPANISH)
        cards.retranslate()
        card = cards.cards['monochrome']
        assert cards.accessibleName() == texts_es_mx.LOOK
        assert (card.text(), card.accessibleName(), card.note) == (*2 * (texts_es_mx.LOOK_CHOICES['monochrome'],), texts_es_mx.LOOK_NOTES['monochrome'])
    finally:
        language.use(language.ENGLISH)
    cards.retranslate()
    assert card.text() == 'Monochrome'


@pytest.mark.parametrize('wide', [960, 1280])
def test_the_row_is_as_high_as_its_cards(window, wide):
    window.resize(wide, 700)
    QApplication.processEvents()
    cards = window.settings_page.look
    assert cards.height() == cards.heightForWidth(cards.width())
    for card in cards.cards.values():
        assert cards.rect().contains(card.geometry())


@pytest.mark.parametrize('ratio', [1.0, 1.5, 2.0])         # (at 1.25 a small picture can stand one dot further: half a dot is rounded)
@pytest.mark.parametrize('key', looks.KEYS)
def test_the_kept_small_window_looks_like_one_drawn_on_the_spot(qtbot, key, ratio):
    card = look_cards.LookCard(key)
    qtbot.addWidget(card)
    place = QRectF(look_cards.MARGIN, look_cards.MARGIN, 280, card.picture_height(288))

    def on_paper(draw) -> QImage:
        paper = QImage(round(288 * ratio), round((place.height() + 8) * ratio), QImage.Format.Format_ARGB32_Premultiplied)
        paper.setDevicePixelRatio(ratio)
        paper.fill(QColor(theme.PALETTE['ground']))
        painter = QPainter(paper)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setClipRect(place)                              # as the card does
        draw(painter)
        painter.end()
        return paper
    kept = on_paper(lambda painter: painter.drawImage(place.topLeft(), card.small_window(place.width(), place.height(), ratio)))
    direct = on_paper(lambda painter: look_cards.paint_window(painter, place, theme.LOOKS[key], theme.current()))
    differ = max(max(abs(a - b) for a, b in zip(kept.pixelColor(x, y).getRgb(), direct.pixelColor(x, y).getRgb()))
                 for x in range(kept.width()) for y in range(kept.height()))
    assert differ <= 8


def test_the_small_window_is_drawn_once_for_each_size_and_mode(qtbot, app_look, monkeypatch):
    card, own, drawn_now = look_cards.LookCard(looks.KEYS[0]), look_cards.paint_window, []
    qtbot.addWidget(card)
    card.resize(288, card.heightForWidth(288))
    monkeypatch.setattr(look_cards, 'paint_window', lambda *what: drawn_now.append(what[-1]) or own(*what))
    first = card.grab().toImage()
    assert card.grab().toImage() == first and len(drawn_now) == 1
    theme.apply('light' if theme.current() == 'dark' else 'dark', look=theme.look().key)
    assert card.grab().toImage() != first and drawn_now[1:] == [theme.current()]
    card.resize(240, card.heightForWidth(240))
    card.grab()
    assert len(drawn_now) == 3
