"""To the full screen and back as a movement (core/fullscreen.py), on the platform without a screen: what the system itself draws is not
seen here. The window is in its new place at once; what flies is a picture; and afterwards nothing is left."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow

from core import fullscreen, motion

pytestmark = pytest.mark.gui


@pytest.fixture
def moving(monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    monkeypatch.setattr(fullscreen, 'IS_MAC', False)


@pytest.fixture
def window(qtbot):
    window = QMainWindow()
    window.setCentralWidget(QLabel('A page'))
    window.setGeometry(60, 50, 400, 300)
    qtbot.addWidget(window)
    window.show()
    QTest.qWait(20)
    window.seen = []                    # every opacity it was given (this platform does not keep them)
    window.setWindowOpacity = window.seen.append
    return window


def flying():
    return [widget for widget in QApplication.topLevelWidgets() if isinstance(widget, fullscreen._Sheet) and widget.isVisible()]


def over(qtbot, flight):
    qtbot.waitUntil(lambda: not flight.under_way and motion.at_rest(), timeout=5000)


def test_there_and_back(window, qtbot, moving):
    flight, was = fullscreen.Flight(), window.geometry()
    flight.window(window, window.showFullScreen)
    assert window.isFullScreen() and flight.under_way and window.seen == [fullscreen._UNSEEN]        # done at once, seen at the end
    assert flight.place() == QRectF(was) and len(flying()) == 1
    sheet = flying()[0]
    assert sheet.windowFlags() & Qt.WindowType.WindowTransparentForInput and sheet.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
    over(qtbot, flight)
    assert window.seen[-1] == 1.0 and flying() == []
    flight.window(window, window.showNormal)
    over(qtbot, flight)
    assert window.geometry() == was and window.seen[-1] == 1.0 and flying() == []


def test_from_a_maximized_window(window, qtbot, moving):
    window.showMaximized()
    QTest.qWait(20)
    flight, was = fullscreen.Flight(), window.geometry()
    flight.window(window, window.showFullScreen)
    over(qtbot, flight)
    flight.window(window, window.showMaximized)
    over(qtbot, flight)
    assert window.isMaximized() and window.geometry() == was


def test_turned_round_half_way_it_goes_on_from_where_it_is_seen(window, qtbot, moving):
    flight, was = fullscreen.Flight(), window.geometry()
    flight.window(window, window.showFullScreen)
    qtbot.waitUntil(lambda: flight._part > 0.3, timeout=2000)
    seen = flight.place()
    flight.window(window, window.showNormal)
    assert flight._from == seen and len(flying()) == 1
    over(qtbot, flight)
    assert window.geometry() == was and not window.isFullScreen() and window.seen[-1] == 1.0


def test_pressed_again_and_again(window, qtbot, moving):
    flight, was = fullscreen.Flight(), window.geometry()
    for _ in range(10):
        flight.window(window, window.showNormal if window.isFullScreen() else window.showFullScreen)
        QTest.qWait(7)
        assert len(flying()) == 1
    over(qtbot, flight)
    assert window.geometry() == was and window.seen[-1] == 1.0 and flying() == []


@pytest.mark.parametrize('why', ['off', 'mac'])
def test_without_animation_and_on_a_mac_it_is_the_bare_change(window, moving, monkeypatch, why):
    monkeypatch.setenv(motion.ENV, 'off') if why == 'off' else monkeypatch.setattr(fullscreen, 'IS_MAC', True)
    flight = fullscreen.Flight()
    flight.window(window, window.showFullScreen)
    assert window.isFullScreen() and not flight.under_way and window.seen == [] and flying() == []


def test_the_window_is_seen_even_when_the_movement_gets_stuck(window, qtbot, moving, monkeypatch):
    monkeypatch.setattr(fullscreen, '_AT_MOST', 50)
    monkeypatch.setattr(motion, 'tween', lambda *_args, **_named: None)
    flight = fullscreen.Flight()
    flight.window(window, window.showFullScreen)
    qtbot.waitUntil(lambda: not flight.under_way, timeout=2000)
    assert window.seen[-1] == 1.0


def test_a_window_that_is_closed_on_the_way(window, qtbot, moving):
    flight = fullscreen.Flight()
    flight.window(window, window.showFullScreen)
    window.close()
    over(qtbot, flight)
    assert flying() == []


def test_both_looks_are_seen_on_the_way_and_only_inside_the_frame(window, qtbot, moving):
    flight = fullscreen.Flight()
    old, new = QImage(100, 80, QImage.Format.Format_RGB32), QImage(200, 160, QImage.Format.Format_RGB32)
    old.fill(Qt.GlobalColor.red)
    new.fill(Qt.GlobalColor.blue)
    flight._from, flight._to = QRectF(20, 20, 100, 80), QRectF(0, 0, 200, 160)

    def seen(part):
        flight._part, image = part, QImage(200, 160, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        painter = QPainter(image)
        flight._draw_window(painter, old, new)
        painter.end()
        return image
    start, middle, end = seen(0.0), seen(0.45), seen(1.0)
    assert start.pixelColor(50, 50) == Qt.GlobalColor.red and start.pixelColor(5, 5).alpha() == 0
    assert middle.pixelColor(50, 50).red() > 60 and middle.pixelColor(50, 50).blue() > 60
    assert end.pixelColor(50, 50) == Qt.GlobalColor.blue and end.pixelColor(5, 5) == Qt.GlobalColor.blue


def test_between_two_places():
    small, large = QRectF(10, 20, 100, 50), QRectF(QRect(0, 0, 1920, 1080))
    assert fullscreen.between(small, large, 0) == small and fullscreen.between(small, large, 1) == large
    assert small.width() < fullscreen.between(small, large, 0.5).width() < large.width()


@pytest.mark.parametrize('how', ['click', 'key', 'wheel'])
def test_whoever_uses_the_window_has_it_at_once(window, qtbot, moving, how):
    flight = fullscreen.Flight()
    flight.window(window, window.showFullScreen)
    sheet, real = flight._sheet, window.windowHandle()          # where Windows sends them, before any widget has them
    QTest.keyClick(real, Qt.Key.Key_Control)                    # maybe the beginning of a shortcut
    assert motion.running(sheet, 'flies') is not None and window.seen[-1] < 0.01
    if how == 'click':
        QTest.mousePress(real, Qt.MouseButton.LeftButton)
        QTest.mouseRelease(real, Qt.MouseButton.LeftButton)
    elif how == 'key':
        QTest.keyClick(real, Qt.Key.Key_A)
    else:
        QApplication.sendEvent(real, QWheelEvent(QPointF(9, 9), QPointF(9, 9), QPoint(), QPoint(0, -120), Qt.MouseButton.NoButton,
                                                 Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
    assert motion.running(sheet, 'flies') is None and window.seen[-1] == 1.0 and window.updatesEnabled() and window.isFullScreen()
    over(qtbot, flight)
    assert flying() == [] and flight._watch is None


def test_it_starts_and_ends_where_the_window_really_is(window, qtbot, moving):
    """Windows knows the place better than Qt, and gives the window its last few pixels only a moment later."""
    flight, places = fullscreen.Flight(), [QRectF(61, 51, 398, 299), QRectF(0, 0, 790, 790), QRectF(0, 0, 800, 800)]
    flight.window(window, window.showFullScreen, lambda _window: places.pop(0) if len(places) > 1 else places[0])
    assert flight._from == QRectF(61, 51, 398, 299)
    qtbot.waitUntil(lambda: flight._to == QRectF(0, 0, 800, 800), timeout=1000)
    over(qtbot, flight)
    assert window.updatesEnabled() and window.seen[-1] == 1.0
