"""Restrained animation: one place for durations, the easing curves, the on/off check, the clock and small helpers.

Rules (DESIGN.md, "Motion"): only to remove a visible jump (something appearing, disappearing or moving);
100-250 ms; fast start, soft end, no overshoot or bounce; never looping or idle; no glow, pulse or shimmer; never what the person is
dragging; never at start-up. The person never waits for a movement: what is moved is a picture of the change, the change itself is
done at once. An animation that is interrupted (pressing a toggle quickly twice) starts again from where the first one had
got to and always ends in the right final state.

``enabled()`` is False when the user switched "Use animations" off in Settings, when the computer asks for reduced motion
(Qt's ``QAccessibilityHints.motionPreference``, macOS and Windows), or while tests run (``VIDEO_MULTITOOL_MOTION=off``, set
by the tests' conftest, so layout and timing tests stay exact; animation tests switch it on). When it is False every helper
jumps straight to the end state, so the code that uses them is the same either way.

**The clock.** Qt moves its own animations 60 times a second whatever the screen does. Here one timer moves everything as often as the
screen shows a new picture (``hertz``), and it stops when nothing moves. Changes on a page (rows, messages, pictures) are in
``core/moves.py``, the full screen in ``core/fullscreen.py``; both use these durations and this clock.
"""
from __future__ import annotations

import os
import time

import shiboken6
from PySide6.QtCore import QEasingCurve, QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QApplication, QGraphicsOpacityEffect, QWidget

from . import identity

QUICK = 150                     # ms: small things (a control fading in)
NORMAL = 200                    # ms: a panel or a picture
LONG = 250                      # ms: the largest movement (a drawer)
HOVER = 100                     # ms: a button's colours when the mouse comes or goes
MENU = 120                      # ms: a menu or drop-down list opening: fades in
PAGE = 160                      # ms: one page goes over into another
GROW = 230                      # ms: a window that grows to the full screen, or back
WHEEL = 130                     # ms: a page or list after one notch of the wheel
RISE = 6                        # px: how far something new rises into its place
EASING = QEasingCurve.Type.OutCubic     # fast start, gentle stop; never past the end
FAR = QEasingCurve.Type.OutQuart        # the same for what crosses a part of the screen: a longer, softer stop
SLOWEST, FASTEST = 30.0, 240.0          # pictures a second: what the clock follows a screen to
_HOLD = 0.034                   # s: no single picture brings a movement further than this, however late it comes,
_LATEST = 2                     # as long as it arrives after this many times its planned time: a slow computer takes larger steps
SETTING = 'animations'          # settings key (default on)
ENV = identity.ENV_MOTION  # 'off' or 'on': overrides the setting (tests)

_running: dict[tuple[int, str], Move] = {}


def system_reduces_motion() -> bool:
    app = QApplication.instance()
    if app is None:
        return False
    hints = app.styleHints()                     # kept in a name: PySide frees it otherwise
    try:
        return hints.accessibility().motionPreference() == Qt.MotionPreference.ReducedMotion
    except AttributeError:                       # an older Qt without the hint
        return False


def enabled() -> bool:
    """Should things move? (See the module text.)"""
    forced = os.environ.get(ENV, '').lower()
    if forced in ('off', 'on'):
        return forced == 'on'
    from . import settings
    return settings.current().get(SETTING) is not False and not system_reduces_motion()


def hertz(owner: QObject | None = None) -> float:
    """How many pictures a second the screen shows that ``owner`` (a widget) is on."""
    screen = owner.screen() if isinstance(owner, QWidget) else QApplication.primaryScreen()
    rate = screen.refreshRate() if screen is not None else 0
    return min(FASTEST, max(SLOWEST, rate if rate and rate > 1 else 60.0))


class Move:
    """One number on its way. Times are in ms, as in Qt's own animations."""

    def __init__(self, owner: QObject, start: float, end: float, duration: float, step, finished, easing):
        self.owner, self.step, self.finished = owner, step, finished
        self._start, self._end, self._duration = float(start), float(end), float(duration)
        self._curve = QEasingCurve(easing)
        self._time = 0.0
        self._seen: float | None = None         # when the last picture was made
        self._began = 0.0
        self.rate = hertz(owner)
        self.over = False

    def duration(self) -> float:
        return self._duration

    def currentTime(self) -> float:             # noqa: N802 (as Qt's animations call it)
        return self._time

    def startValue(self) -> float:              # noqa: N802
        return self._start

    def endValue(self) -> float:                # noqa: N802
        return self._end

    def setCurrentTime(self, ms: float):        # noqa: N802
        """Go to this moment; at the end it is over."""
        if self.over:
            return
        self._time = min(self._duration, max(0.0, ms))
        if self._time >= self._duration:
            self.over = True
            self.finished()                     # (it shows the end itself, exactly)
        else:
            part = self._curve.valueForProgress(self._time / self._duration)
            self.step(self._start + (self._end - self._start) * part)

    def advance(self, now: float):
        """The next picture. A late one does not swallow the movement: it goes on nearly where it was. Where all of them are late the
        steps are as large as it takes to arrive in time."""
        if self._seen is None:
            self._seen, self._began = now - 1 / self.rate, now
        passed, left = now - self._seen, self._began + _LATEST * self._duration / 1000 - self._seen
        self._seen = now
        way = self._duration - self._time
        self.setCurrentTime(self._time + (way if passed >= left else max(1000 * min(passed, _HOLD), way * passed / left)))


class _Clock(QObject):
    """Moves everything that moves, once for each picture of the screen."""

    def __init__(self):
        super().__init__()
        self._timer = QTimer(self, singleShot=True, timeout=self._tick)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._due = 0.0

    def wake(self):
        if not self._timer.isActive():
            self._due = time.perf_counter()
            self._timer.start(0)

    def asleep(self) -> bool:
        return not self._timer.isActive()

    def _tick(self):
        now, problem = time.perf_counter(), None
        for slot, move in list(_running.items()):
            if _running.get(slot) is not move:          # stopped by one before it
                continue
            if not shiboken6.isValid(move.owner):       # its window was closed meanwhile
                del _running[slot]
                continue
            try:
                move.advance(now)
            except Exception as error:                  # one that fails must not stop the others
                if _running.get(slot) is move:
                    del _running[slot]
                problem = problem or error
        if _running:
            pace = 1 / max(move.rate for move in _running.values())
            self._due += pace
            now = time.perf_counter()
            if self._due < now:                         # too much to do for this screen: leave room for the mouse and the keys
                self._due = now + 0.001
            self._timer.start(max(1, round(1000 * (self._due - now))))
        if problem is not None:
            raise problem


_clock: _Clock | None = None


def tween(owner: QObject, key: str, start: float, end: float, step, *, duration: float = NORMAL, done=None, easing=EASING):
    """Move a number from ``start`` to ``end`` over ``duration`` ms (fast start, soft end), calling ``step(value)`` for each picture of
    the screen and ``done()`` at the end. One per ``owner`` and ``key``: a new one stops the old one (its ``done`` is not called; the new
    one should start from where the old one got to). Without animation: ``step(end)`` and ``done()`` at once.
    Returns the running animation, or None."""
    global _clock
    stop(owner, key)
    if not enabled() or duration <= 0 or start == end:
        step(end)
        if done:
            done()
        return None
    slot = id(owner), key

    def finished():
        if _running.get(slot) is move:
            del _running[slot]
            step(float(end))
            if done:
                done()
    move = Move(owner, start, end, duration, step, finished, easing)
    _running[slot] = move
    step(float(start))
    if _clock is None:
        _clock = _Clock()
    _clock.wake()
    return move


def stop(owner: QObject, key: str) -> bool:
    """Stop the animation of ``owner``/``key`` where it is (its ``done`` is not called). True if one was running."""
    move = _running.pop((id(owner), key), None)
    if move is None:
        return False
    move.over = True
    return True


def arrive(around: QWidget, *keys: str):
    """What is on its way under one of these ``keys`` inside ``around`` is there at once."""
    for (_, key), move in list(_running.items()):
        if key in keys and shiboken6.isValid(move.owner) and around.isAncestorOf(move.owner):
            move.setCurrentTime(move.duration())


def running(owner: QObject, key: str) -> Move | None:
    return _running.get((id(owner), key))


_first = 0.0            # until then (time.perf_counter) the large movement comes first


def comes_first(ms: float):
    """A movement over the whole screen needs the computer: what is made in the background for later waits this long (``let_pass``)."""
    global _first
    _first = time.perf_counter() + ms / 1000


def let_pass():
    """For a thread of its own, before each piece of such work. It ends by itself: nobody has to say that the movement is over."""
    while (left := _first - time.perf_counter()) > 0:
        time.sleep(min(left, 0.05))


def at_rest() -> bool:
    """Nothing moves, and no timer waits."""
    return not _running and (_clock is None or _clock.asleep())


def fade_in(widget: QWidget, *, duration: int = QUICK, key: str = 'fade'):
    """Show ``widget`` fading from transparent to opaque. The opacity effect is removed at the end (it would otherwise
    keep the widget drawn through an extra picture forever)."""
    widget.setVisible(True)
    if not enabled():
        stop(widget, key)
        widget.setGraphicsEffect(None)
        return None
    effect = widget.graphicsEffect()
    if not isinstance(effect, QGraphicsOpacityEffect):
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(0.0)
        widget.setGraphicsEffect(effect)
    return tween(widget, key, effect.opacity(), 1.0, effect.setOpacity, duration=duration,
                 done=lambda: widget.setGraphicsEffect(None))


def popup_in(window: QWidget, *, duration: int = MENU):
    """A menu or drop-down list that is opening fades in, right in its place. (A window moves by whole pixels only: a few px on the way
    would be as many small jumps.) Call it when the window is shown."""
    stop(window, 'popup')
    if not enabled():
        window.setWindowOpacity(1.0)
        return None
    return tween(window, 'popup', 0.0, 1.0, window.setWindowOpacity, duration=duration)


_INPUT = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick, QEvent.Type.Wheel, QEvent.Type.KeyPress)
_MODIFIERS = (Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt, Qt.Key.Key_Meta)


def is_use(event: QEvent) -> bool:
    """Is this somebody using a widget: a click, the wheel, a key? (Not Ctrl alone, maybe the beginning of a shortcut, nor a key that is only
    held.)"""
    kind = event.type()
    return kind in _INPUT and (kind != QEvent.Type.KeyPress or event.key() not in _MODIFIERS and not event.isAutoRepeat())
