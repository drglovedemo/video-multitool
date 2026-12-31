"""The mouse on the bar at the top, for the tests of its tabs."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QGuiApplication, QKeyEvent, QMouseEvent

LEFT, NONE = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
PRESS, MOVE, RELEASE = QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease


class Hand:
    """The mouse, as the window gets it: its events go to the window, and Qt finds the button."""

    def __init__(self, bar):
        self.bar, self.at = bar, QPoint()

    def send(self, kind, spot: QPoint, button, buttons):
        self.at, window = spot, self.bar.window()
        place = QPointF(self.bar.mapTo(window, spot))
        QGuiApplication.sendEvent(window.windowHandle(), QMouseEvent(kind, place, place, QPointF(self.bar.mapToGlobal(spot)), button, buttons,
                                                                     Qt.KeyboardModifier.NoModifier))

    def press(self, button, grip: int = 20):
        self.send(PRESS, button.pos() + QPoint(grip, 10), LEFT, LEFT)

    def to(self, x: int, y: int | None = None):
        self.send(MOVE, QPoint(x, self.at.y() if y is None else y), NONE, LEFT)

    def by(self, x: int, y: int = 0):
        self.to(self.at.x() + x, self.at.y() + y)

    def let_go(self):
        self.send(RELEASE, self.at, LEFT, NONE)

    def key(self, kind=QEvent.Type.KeyPress, key=Qt.Key.Key_Escape, again=False):
        QGuiApplication.sendEvent(self.bar.window().windowHandle(), QKeyEvent(kind, key, Qt.KeyboardModifier.NoModifier, '', again))
