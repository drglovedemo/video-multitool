"""Words in the middle of a box that gets lower or higher go along with it (core/middle.py)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtTest import QTest

from core import middle, motion, moves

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


@pytest.mark.parametrize('ratio', [1.25, 1.5, 2.0])
def test_on_a_screen_that_enlarges(qapp, ratio):
    found = middle.of(box(320, ratio=ratio), box(200, ratio=ratio))
    assert found is not None and found.ratio == ratio


@pytest.mark.parametrize('key', ['images', 'private_info', 'palette'])
def test_activity_takes_the_words_of_an_empty_page_along(qtbot, monkeypatch, key):
    from app.window import MainWindow
    monkeypatch.setenv(motion.ENV, 'on')
    window = MainWindow()
    window.resize(1100, 760)
    qtbot.addWidget(window)
    window.show()
    window.show_tool(key)
    QTest.qWait(50)
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)
    window.setFocus(Qt.FocusReason.OtherFocusReason)
    for _ in range(2):                          # open, and closed again
        window.toggle_drawer()
        sheet = moves._sheets[id(window.middle)]
        sheet.go()
        assert len(sheet._middles) == 1
        qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=5000)
    window.close()
