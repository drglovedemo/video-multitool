"""Words in the middle of a box that gets lower or higher go along with it (core/middle.py)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtTest import QTest

from core import middle, motion, moves
from core.emptypage import EmptyArea
from tests.pages import each, using

pytestmark = pytest.mark.gui
GROUND, WORDS, HEAD = QColor(20, 20, 20), QColor(240, 240, 240), QColor(90, 90, 90)


def box(height: int, *, words=True, at: int | None = None, ratio: float = 1.0) -> QImage:
    """300 wide, a line 20 px below the top, and a block of "words", 12 px high, in the middle of what is below that."""
    image = QImage(round(300 * ratio), round(height * ratio), QImage.Format.Format_RGB32)
    image.setDevicePixelRatio(ratio)
    image.fill(GROUND)
    painter = QPainter(image)
    painter.fillRect(QRect(0, 20, 300, 1), HEAD)
    if words:
        painter.fillRect(QRect(110, (21 + (height - 21 - 12) // 2) if at is None else at, 80, 12), WORDS)
    painter.end()
    return image


def bright(image: QImage) -> list[int]:
    """The rows that hold the words."""
    return [y for y in range(image.height()) if image.pixelColor(image.width() // 2, y) == WORDS]


@pytest.mark.parametrize('old, new', [(301, 181), (181, 301), (300, 181), (181, 300)])
def test_the_words_go_from_the_one_middle_to_the_other(qapp, old, new):
    found = middle.of(box(old), box(new))
    assert found is not None
    tops = []
    for part in (0, 0.25, 0.5, 0.75, 1):
        height = round(old + (new - old) * part)
        image = QImage(300, height, QImage.Format.Format_RGB32)
        painter = QPainter(image)
        found.paint(painter, QRectF(image.rect()), part)
        painter.end()
        rows = bright(image)
        assert len(rows) == 12 == rows[-1] - rows[0] + 1            # once, and whole
        assert abs(rows[0] - (21 + (height - 21 - 12) / 2)) <= 1.5
        assert image.pixelColor(5, 20) == HEAD                      # the line above stays where it is
        tops.append(rows[0])
        if part in (0, 1):
            assert image == box(old if part == 0 else new)
    assert tops == sorted(tops, reverse=old > new)


def test_what_hangs_at_the_upper_edge_or_is_something_else_is_left_alone(qapp):
    assert middle.of(box(300, at=40), box(180, at=40)) is None
    assert middle.of(box(300, words=False), box(180, words=False)) is None
    assert middle.of(box(300), box(180, words=False)) is None
    assert middle.of(box(300), box(300)) is None
    other = box(180)
    other.setPixelColor(3, 100, WORDS)                              # beside the middle: the proof sees it
    assert middle.of(box(300), other) is None


def square_box(width: int, height: int, *, left: int | None = None) -> QImage:
    """A box with a frame, and a block of "words", 60 x 12, in its middle."""
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(GROUND)
    painter = QPainter(image)
    painter.setPen(HEAD)
    painter.drawRect(0, 0, width - 1, height - 1)
    painter.fillRect(QRect((width - 60) // 2 if left is None else left, (height - 12) // 2, 60, 12), WORDS)
    painter.end()
    return image


@pytest.mark.parametrize('old, new', [(400, 240), (240, 400)])
def test_a_box_that_changes_its_width_too_keeps_its_words_whole_and_in_the_middle(qapp, old, new):
    old, new = square_box(old, old), square_box(new, new)
    found = middle.square(old, new)
    assert found is not None
    for part in (0, 0.3, 0.7, 1):
        side = round(old.width() + (new.width() - old.width()) * part)
        image = QImage(side, side, QImage.Format.Format_RGB32)
        painter = QPainter(image)
        found.paint(painter, QRectF(image.rect()))
        painter.end()
        assert image == square_box(side, side)


def test_a_box_with_other_words_or_words_at_its_side_is_left_alone(qapp):
    assert middle.square(square_box(400, 400), square_box(240, 240, left=30)) is None
    assert middle.square(square_box(400, 400, left=30), square_box(240, 240, left=30)) is None
    other = square_box(240, 240)
    other.setPixelColor(120, 120, HEAD)
    assert middle.square(square_box(400, 400), other) is None


@pytest.mark.parametrize('ratio', [1.25, 1.5, 2.0])
def test_on_a_screen_that_enlarges(qapp, ratio):
    found = middle.of(box(320, ratio=ratio), box(200, ratio=ratio))
    assert found is not None and found.ratio == ratio


@pytest.fixture
def empty_page(qtbot, monkeypatch):
    """The window with an empty page, at rest."""
    from app.window import MainWindow
    monkeypatch.setenv(motion.ENV, 'on')

    def build(key):
        window = MainWindow()
        window.resize(1100, 760)
        qtbot.addWidget(window)
        window.show()
        window.show_tool(key)
        QTest.qWait(50)
        rest(qtbot)
        window.setFocus(Qt.FocusReason.OtherFocusReason)
        return window
    return build


def rest(qtbot):
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)


@using('images')
def test_activity_takes_the_words_of_an_empty_page_along(qtbot, empty_page):
    window = empty_page('images')
    for _ in range(2):                          # open, and closed again
        window.toggle_drawer()
        sheet = moves._sheets[id(window.middle)]
        sheet.go()
        assert len(sheet._middles) == 1
        rest(qtbot)
    window.close()


@pytest.mark.parametrize('key', each('private_info', 'palette'))
def test_words_at_the_top_of_an_empty_page_stay_while_activity_moves(qtbot, empty_page, key):
    window = empty_page(key)
    words = next(area for area in window.tool_widgets[key].findChildren(EmptyArea) if area.isVisible()).words
    place = QRect(words.mapTo(window, QPoint(0, 0)), words.size())
    still = window.grab(place).toImage()
    for _ in range(2):                          # open, and closed again
        window.toggle_drawer()
        sheet = moves._sheets[id(window.middle)]
        sheet.go()
        for part in (0.2, 0.5, 0.8):
            motion.running(sheet, 'change').setCurrentTime(motion.running(sheet, 'change').duration() * part)
            assert window.grab(place).toImage() == still
        rest(qtbot)
        assert window.grab(place).toImage() == still
    window.close()
