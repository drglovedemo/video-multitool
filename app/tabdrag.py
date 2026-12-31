"""A tab that is pulled along the bar at the top, and tabs that glide to another place there.

The bar (``app/navigator.py``) says where each button belongs (``slots``); here is what is seen: a button on its way stands a little
beside its slot (``_beside``, px, which goes to 0), and the one in the hand is where the hand is. Everything else, the mark round the open
page's tab too, goes by where the buttons stand and so comes along by itself. At rest nothing of this is left.
"""
from __future__ import annotations

from contextlib import contextmanager

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtWidgets import QApplication

from core import motion

from . import bars

FAR = 80                # px above or below the bar: let go there, the tab goes back
FAR_BESIDE = 240        # px beside it: a tab that is thrown to the front may well go over the end


class TabDrag:
    def __init__(self, pages):
        self.pages = pages                          # the Navigator
        self.slots: dict = {}                       # button -> QRect: where it belongs
        self.carried = None                         # the button in the hand
        self.front = None                           # the one that lies over the others until all are in their places
        self._beside: dict = {}                     # button -> px beside its slot
        self._held: tuple | None = None             # (button, where in it, where in the bar) from the press on
        self._mouse = 0
        self._away: bool | None = None              # the hand is far outside the bar (None: it has only just begun)
        self._before: list[int] = []                # the order when the hand took it

    # ----- the mouse -----
    def press(self, button, event):
        self._held = button, event.position().toPoint(), self._spot(button, event)

    @staticmethod
    def _spot(button, event) -> QPoint:
        """Where the mouse is in the bar. Not by the place on the screen: in a window with its own title bar Qt's is up to 3 px beside it."""
        return button.mapToParent(event.position().toPoint())

    def move(self, event):
        """The mouse goes with its button down. Only from a small distance on is a tab pulled: a click with a shaky hand moves nothing."""
        if self._held is None:
            return
        if not event.buttons() & Qt.MouseButton.LeftButton:         # it was let go where nobody told us
            self.stop()
            return
        button, grip, start = self._held
        spot = self._spot(button, event)
        if self.carried is None:
            if not button.isVisible() or abs(spot.x() - start.x()) < QApplication.startDragDistance():
                return
            self._take(button)
        self._mouse = spot.x() - grip.x()
        self._follow(self._far(spot))

    def release(self):
        """Let go: it stays where it is, or goes back when that is far outside the bar."""
        carried, line = self.carried, list(self.pages.line)
        self._held = None
        self.pages.releaseKeyboard()
        if carried is None:
            return
        self._put_down(line)
        if line != self._before:
            self.pages.was_moved(carried)

    def cancel(self):
        """Esc: everything goes back, also while the mouse button stays down."""
        if self.carried is not None:
            self._held = None
            self._put_down(self._before)            # the keyboard stays here until the button is up: a held Esc means nothing else

    def stop(self):
        """The bar changes, or the window goes: whatever the hand was doing is over."""
        self.cancel()
        self._held = None
        self.pages.releaseKeyboard()

    def busy(self) -> bool:
        return self.carried is not None

    def _far(self, spot: QPoint) -> bool:
        return not self.pages.rect().adjusted(-FAR_BESIDE, -FAR, FAR_BESIDE, FAR).contains(spot)

    def _take(self, button):
        self._before, self._away = list(self.pages.line), None
        self._mouse = button.x()
        self.carried = self.front = button
        self.pages.grabKeyboard()                   # for Esc, whatever has the focus

    def _follow(self, away: bool):
        """The tab in the hand is where the mouse is, and the place that is nearest to it is free. ``away``: far outside the bar, everything
        is as it was before."""
        button, was, turned = self.carried, self.carried.x(), away != self._away
        self._away = away
        line = self._before if away else self._nearest()
        if line != self.pages.line:
            with self.gliding():
                self.pages.set_line(line)
        if turned:                                  # it catches up with the hand, or goes home
            self._glide(button, was - self._aim())
        self._show(button)

    def _put_down(self, line: list[int]):
        with self.gliding():
            self.carried = None
            self.pages.set_line(line)

    def _nearest(self) -> list[int]:
        """The order in which the slot of the tab in the hand is nearest to where the hand holds it."""
        seen = self.pages.seen_line()
        mine = self.pages.number_of(self.carried)
        others = [number for number in seen if number != mine]
        starts = [bars.BAR.left]
        for number in others:
            starts.append(starts[-1] + self.pages.pages[number].button.width() + bars.BAR.gap)
        aim = self._aim(False)
        place = min(range(len(starts)), key=lambda place: abs(starts[place] - aim))
        return [*others[:place], mine, *others[place:], *(number for number in self.pages.line if number not in seen)]

    def _aim(self, away: bool | None = None) -> int:
        """Where the tab in the hand should stand: under the mouse, but never beyond the first and the last tab."""
        if self._away if away is None else away:
            return self.slots[self.carried].x()
        row = [self.pages.pages[number].button for number in self.pages.seen_line()]
        last = bars.BAR.left + sum(button.width() + bars.BAR.gap for button in row if button is not self.carried)
        return max(bars.BAR.left, min(self._mouse, last))

    # ----- what is seen -----
    def put(self):
        """The bar has said where everything belongs (``slots``)."""
        for button in self.slots:
            self._show(button)

    @contextmanager
    def gliding(self, front=None):
        """What is changed inside is seen as a movement: a button glides from where it is seen now to its new place, a new one fades in."""
        if not self.pages.isVisible():
            yield
            return
        slots = dict(self.slots)
        seen = {button: button.x() for button in slots if button.isVisible()}
        carried = self.carried
        yield
        self.front = self.carried or carried or front
        for button, slot in self.slots.items():
            if button is self.carried:
                continue
            if button not in seen:
                self._appear(button)
            elif slot.x() != slots[button].x() or button is carried:
                self._glide(button, seen[button] - slot.x())
        self._rest_when_there()

    def settle(self):
        """Everything is where it belongs, at once."""
        for button in list(self._beside):
            motion.stop(button, 'place')
            del self._beside[button]
            self._show(button)
        self._rest_when_there()

    def forget(self, button):
        """This button is about to go."""
        motion.stop(button, 'place')
        self._beside.pop(button, None)
        self.slots.pop(button, None)
        if self.front is button:
            self.front = None

    def _glide(self, button, start: float):
        def step(value: float):
            self._beside[button] = value
            self._show(button)

        def done():
            self._beside.pop(button, None)
            self._rest_when_there()
        if start:
            motion.tween(button, 'place', start, 0.0, step, duration=motion.QUICK, done=done)
        else:
            motion.stop(button, 'place')
            self._beside.pop(button, None)

    @staticmethod
    def _appear(button):
        def step(value: float):
            button.strength = value
            button.update()
        motion.tween(button, 'appear', 0.0, 1.0, step, duration=motion.QUICK)

    def _show(self, button):
        slot = self.slots.get(button)
        if slot is None:
            return
        x = self._aim() if button is self.carried else slot.x()
        place = QRect(round(x + self._beside.get(button, 0)), slot.y(), slot.width(), slot.height())
        if place != button.geometry():
            button.setGeometry(place)
            self.pages.under().update()             # the line round the open page's tab

    def _rest_when_there(self):
        if self.carried is None and not self._beside and self.front is not None:
            self.front = None
            self.pages.under().update()
