"""Where Tab goes in the main window: as the window is read. The names at the top from left to right, the open page,
Activity, the bar at the bottom. Qt's own order is the order things were made in, which put the bottom bar before the
page and the page between two of the names."""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QScrollArea, QWidget


def _chain(window: QWidget):
    widget = window.nextInFocusChain()
    while widget is not None and widget is not window:
        yield widget
        widget = widget.nextInFocusChain()


def _stops(window: QWidget, widget: QWidget) -> bool:
    """Does Tab stop at this control now? (The box inside a number box hands the focus to its box.) Not at a plain
    scrolling area: nothing shows that it has the focus, and Tab scrolls to each control inside it anyway."""
    return (bool(widget.focusPolicy() & Qt.FocusPolicy.TabFocus) and widget.focusProxy() is None and widget.isEnabled()
            and widget.isVisibleTo(window) and widget.window() is window and not isinstance(widget, QScrollArea))


def move(window: QWidget, forward: bool, top: QWidget, areas: tuple) -> bool:
    """Give the keyboard focus to the control after (or before) the one that has it. ``top``: the bar whose controls are
    read from left to right; ``areas``: the other parts of the window, in their order (within one, the order its
    controls were made in). False: leave it to Qt (a Mac without "Keyboard navigation" tabs through text boxes only)."""
    if QGuiApplication.styleHints().tabFocusBehavior() != Qt.TabFocusBehavior.TabFocusAllControls:
        return False

    def place(number: int, widget: QWidget) -> tuple:
        if top.isAncestorOf(widget):
            return 0, widget.mapTo(window, QPoint(0, 0)).x(), number
        inside = (at for at, area in enumerate(areas, 1) if widget is area or area.isAncestorOf(widget))
        return next(inside, len(areas) + 1), 0, number

    chain = list(_chain(window))
    stops = sorted((place(number, widget), widget) for number, widget in enumerate(chain) if _stops(window, widget))
    if not stops:
        return False
    now = QApplication.focusWidget()
    if now is None or now is window or now not in chain:
        target = stops[0 if forward else -1][1]
    else:
        here = place(chain.index(now), now)
        after = [widget for key, widget in stops if (key > here if forward else key < here)]
        target = (after[0] if forward else after[-1]) if after else stops[0 if forward else -1][1]
    target.setFocus(Qt.FocusReason.TabFocusReason if forward else Qt.FocusReason.BacktabFocusReason)
    return True
