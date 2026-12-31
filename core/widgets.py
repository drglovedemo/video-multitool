"""Small shared UI helpers so every tab looks and behaves the same."""
from __future__ import annotations

import os
import time
from functools import lru_cache
from pathlib import Path

import shiboken6
from PySide6.QtCore import QEvent, QModelIndex, QObject, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPen, QShortcut, QWindow
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QAbstractScrollArea, QAbstractSlider, QAbstractSpinBox, QApplication,
                               QComboBox, QFrame, QHeaderView, QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea, QSizePolicy,
                               QStyledItemDelegate, QTabBar, QTreeView, QWidget)

from . import hidden, system, texts


def label(text: str = '', role: str | None = None, wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    if role:
        widget.setProperty('role', role)
    widget.setWordWrap(wrap)
    widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return widget


def heading(text: str) -> QLabel:
    return label(text, 'heading')          # sentence case: no all-caps labels


def button(text: str, slot=None, role: str | None = None, tip: str = '', icon: str | None = None) -> QPushButton:
    """A button. ``role`` (the kinds: core/theme.py, "buttons"): None = quiet, words only; 'outlined'; 'line' = outlined in
    a page's command line; 'main' = the page's one action; 'primary' = the same in a dialog or in Settings.
    ``icon`` is a ``core.icons`` key drawn before the words in the kind's own colour."""
    widget = QPushButton(text)
    if role:
        widget.setProperty('role', role)
    if icon:
        set_icon(widget, icon)
    if slot:
        widget.clicked.connect(slot)
    if tip:
        widget.setToolTip(tip)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    tab_focus(widget)
    return widget


def key_button(icon: str, name: str, slot, *, role: str = 'icon', width: int = 34) -> QPushButton:
    """A button with an icon alone."""
    from . import theme
    made = button('', slot, role, name)
    made.setAccessibleName(name)
    set_icon(made, icon, theme.ICON)
    made.setIconSize(QSize(theme.ICON, theme.ICON))
    made.setFixedWidth(width)
    return made


def theme_palette() -> dict:
    from . import theme
    return theme.PALETTE


ICON_GAP = 4         # px added between a button's icon and its words: with Qt's own 2 it is 6 (spacing scale 4/6/8)


def set_icon(widget, key: str, size: int = 16):
    """Put a Phosphor icon (``core.icons``) on a button, in the colour its kind's words have; ``ICON_GAP`` px before the
    words, if it has any (``set_words`` for a button that gets or loses them later). Calling it again on the
    same button replaces the icon and its theme hook: before, each call added one more hook, so a button
    whose icon changes often (the update panel, per download step) redrew every icon it ever had at each theme switch."""
    from . import icons, theme
    def build():
        p = theme.PALETTE
        role = widget.property('role')
        colour = p['on_inverse' if role in ('primary', 'main') else 'text']
        gap = ICON_GAP if widget.text() else 0
        widget.setIcon(icons.icon(key, colour, size, gap=gap))
        widget.setIconSize(QSize(size + gap, size))
    first = getattr(widget, '_icon_build', None) is None
    widget._icon_build = build
    if first:
        theme.bind(widget, lambda: widget._icon_build())
    else:
        build()


def set_words(widget, words: str):
    """New words for a button that has an icon: with none, the icon stands alone, without the space before the words."""
    changed = bool(words) != bool(widget.text())
    widget.setText(words)
    if changed and getattr(widget, '_icon_build', None) is not None:
        widget._icon_build()


def tab_focus(widget: QWidget):
    """Make a button reachable with the Tab key but not by a mouse click, so its keyboard focus ring (see
    ``core.theme``) appears only for people using the keyboard, never as a leftover after a click."""
    widget.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    _key_guard()                                    # it puts the ring on a filled button (``_KeyGuard``)


def opens_menu(widget: QAbstractButton, show):
    """A button that opens a menu does so as the mouse button goes down, like Windows' own. A press while its menu is open closes the menu,
    and only that."""
    closed = [-1.0]

    def press():
        if time.monotonic() - closed[0] < 0.1:      # this very press closed it: Qt hands it on to the button
            return
        show()
        menu = QApplication.activePopupWidget()
        if menu is not None and hasattr(menu, 'aboutToHide'):
            menu.aboutToHide.connect(lambda: closed.__setitem__(0, time.monotonic()), Qt.ConnectionType.SingleShotConnection)
            widget.setDown(False)                   # the menu gets the release, not the button
    on_press(widget, press)


def on_press(widget: QAbstractButton, does):
    """Do it as the button is pressed (mouse, Space, a screen reader), not as it is let go."""
    _key_guard()
    widget.setProperty('on_press', True)            # a release beside it is no click of its own (``_KeyGuard``)
    widget.pressed.connect(does)


def drop_menu(menu, button: QWidget, *, up: bool = False, right: bool = False, gap: int = 4):
    """Open ``menu`` out of ``button``: under it, or over it (``up``, or when there is no room below), never on it. ``right``:
    their right edges meet. ``gap``: px between the two."""
    from PySide6.QtCore import QPoint
    corner, screen = button.mapToGlobal(QPoint(0, 0)), button.screen().availableGeometry()

    def spot(size: QSize) -> QPoint:
        under, over = corner.y() + button.height() + gap, corner.y() - size.height() - gap
        goes_over = over >= screen.top() and (up or under + size.height() > screen.bottom() + 1)
        return QPoint(corner.x() + (button.width() - size.width() if right else 0), over if goes_over else under)
    before = menu.sizeHint()
    menu.popup(spot(before))
    if menu.isVisible() and menu.size() != before:          # it got its lines only as it opened
        place = spot(menu.size())
        menu.move(max(screen.left(), min(place.x(), screen.right() + 1 - menu.width())), place.y())


def on_keyboard() -> bool:
    """Is the person getting about with the keyboard now (not with the mouse)?"""
    return _guard is not None and _guard.by_key()


def shortcut_text(keys: str | QKeySequence) -> str:
    """How a shortcut is written on this computer: "Ctrl+O" on Windows, "⌘O" on a Mac."""
    return QKeySequence(keys).toString(QKeySequence.SequenceFormat.NativeText)


def add_shortcut(parent: QWidget, keys: str, slot, shown_on: QWidget | None = None, what: str = '') -> QShortcut:
    """A keyboard shortcut written as "Ctrl+…" (Qt makes Ctrl the Cmd key on a Mac). It only works while
    ``parent`` is visible, so each page can have its own. ``shown_on`` gets the shortcut in its tooltip.
    ``what`` says what it does in the list of shortcuts (F1, app/keys_window.py); without it the name of
    ``shown_on`` does. One of the two is needed: a test fails for a shortcut without words."""
    shortcut = QShortcut(QKeySequence(keys), parent)
    shortcut.activated.connect(slot)
    if not what and shown_on is not None:
        what = shown_on.accessibleName() or shown_on.text().strip().replace('&&', '&')
    shortcut.setWhatsThis(what)
    if QKeySequence(keys)[0].keyboardModifiers() == Qt.KeyboardModifier.NoModifier:
        _key_guard()                        # a plain key (Space, Left…) must not take over a control that uses it
    if shown_on is not None:
        shown_on.setToolTip(shortcut_tip(shown_on.toolTip(), keys))
    return shortcut


def shortcut_tip(tip: str, keys: str | QKeySequence) -> str:
    """A tooltip with its shortcut in a line of its own."""
    text = texts.SHORTCUT.format(keys=shortcut_text(keys))
    return f'{tip}\n{text}' if tip else text


def add_undo_keys(parent: QWidget, undo, redo, undo_shown_on: QWidget | None = None, redo_shown_on: QWidget | None = None):
    """Ctrl+Z, and for Redo both keys people know: Ctrl+Y and Ctrl+Shift+Z."""
    from . import page_texts
    add_shortcut(parent, 'Ctrl+Z', undo, undo_shown_on, page_texts.UNDO)
    add_shortcut(parent, 'Ctrl+Y', redo, redo_shown_on, page_texts.REDO)
    add_shortcut(parent, 'Ctrl+Shift+Z', redo, what=page_texts.REDO)


# ---------- plain-key shortcuts and the control that has the focus ----------

_ARROWS = (Qt.Key.Key_Left, Qt.Key.Key_Right)
_UP_DOWN = (Qt.Key.Key_Up, Qt.Key.Key_Down)


def add_select_all_key(parent: QWidget, view: QWidget):
    """Ctrl+A for the list of a page: everything in it is selected and it gets the keyboard, wherever that was. In a box one writes in it
    keeps meaning the words."""
    from . import page_texts

    def select():
        if view.isVisible() and view.model().rowCount():
            view.setFocus(Qt.FocusReason.ShortcutFocusReason)
            view.selectAll()
    add_shortcut(parent, 'Ctrl+A', select, what=page_texts.SELECT_ALL)


def keeps_key(widget, key) -> bool:
    """True when the focused ``widget`` uses this plain key itself, so a window shortcut must leave it alone:
    Space presses a button or opens a drop-down; Left/Right move a slider or a tab bar, move the focus from one
    button to the next, or open and close a folder row of a tree; Up/Down move through a list, a drop-down or a number box.
    A button or drop-down only counts when the person got there with the keyboard (Tab): a button that has the
    focus from a mouse click or from the window opening does not keep the keys, so Space still plays and pauses."""
    keyboard = widget.window().testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)
    if key == Qt.Key.Key_Space:
        return keyboard and isinstance(widget, (QAbstractButton, QComboBox))
    if key in _ARROWS:
        if isinstance(widget, (QAbstractSlider, QTabBar)):
            return True
        if isinstance(widget, QAbstractButton):
            return keyboard
        if isinstance(widget, QTreeView):
            current = widget.currentIndex()
            return current.isValid() and widget.model().hasChildren(current)
    if key in _UP_DOWN:
        return (isinstance(widget, (QAbstractItemView, QAbstractSlider, QAbstractSpinBox))
                or keyboard and isinstance(widget, (QAbstractButton, QComboBox)))
    return False


class DoubleClickFilter:
    """Drops a mouse press or release that Windows/Qt delivers twice for one click. On some computers every
    click reached the window as two presses about 2 ms apart (and two releases), so a folder row opened and shut again
    at once. A real click always goes press, release, so a press while the button is still down, or a release while it
    is up, that follows the previous one within ``WINDOW`` seconds is an echo. Only that short time counts, so a
    release that was lost never blocks the next click."""

    WINDOW = 0.05

    def __init__(self):
        self._down: set = set()
        self._last: dict = {}                       # (press or release, button) -> when it was last let through

    def is_echo(self, pressed: bool, button, now: float) -> bool:
        key = (pressed, button)
        recent = now - self._last.get(key, -1.0) < self.WINDOW
        if pressed and button in self._down and recent:
            return True
        if not pressed and button not in self._down and recent:
            return True
        self._last[key] = now
        (self._down.add if pressed else self._down.discard)(button)
        return False


# The keys that move about the window: after one of these the person is on the keyboard (a lone Ctrl or Shift is not).
_MOVING = (Qt.Key.Key_Tab, Qt.Key.Key_Backtab) + _ARROWS + _UP_DOWN


def _is_filled(widget) -> bool:
    """A button filled with the inverse colour now: the main action, a dialog's button, a chosen part."""
    if not isinstance(widget, QPushButton):
        return False
    role = widget.property('role')
    return role in ('main', 'primary') or role == 'segment' and widget.isChecked()       # (the bar at the top paints its own: app/bars.py)


def _paint_ring(button: QPushButton):
    """The keyboard focus of a filled button: 2 px in the colour of its words, inside its edge. (The style sheet's line
    on the edge has, in dark, the window's colour.) A low button has its ring 1 px further out, clear of its words."""
    from . import theme
    inset = theme.RING if button.height() >= theme.SMALL_KEY else theme.RING_LOW
    colour = QColor(theme.PALETTE['on_inverse'])
    outer = button.rect().adjusted(inset, inset, -inset, -inset)
    painter = QPainter(button)
    painter.setPen(QPen(colour, 2))
    theme.box(painter, QRectF(outer).adjusted(1, 1, -1, -1), theme.RING_CORNER)
    painter.end()


class _KeyGuard(QObject):
    """A filter that does five things.
    1. Qt offers a key to the window's shortcuts *before* the focused control sees it; here the control is asked first
       (``keeps_key``) by answering the "shortcut override" question for it.
    2. A mouse press ends "keyboard mode" (Qt sets ``WA_KeyboardFocusChange`` when Tab moves the focus, but never
       clears it when the mouse is used instead of moving the focus), so a button that is still focused from earlier
       does not keep Space once the person is back on the mouse.
    3. A click that reaches the window twice is let through once (``DoubleClickFilter``).
    5. A quick click that is let go just beside its button counts (``_quick_click``).
    4. A filled button that has the focus gets a ring painted inside its edge (``_paint_ring``) while the person is on
       the keyboard, and not when the focus got there by itself after a click. The style sheet's line on the edge of the other
       buttons is left out in that case too.
    It never watches the whole application (every paint, layout and mouse move of every widget would go through
    Python: ~17,500 events while the window is built, ~170 ms on Windows). It watches only what it needs
    (``watch``): each window's own events (mouse presses and releases arrive there first) and the control that has
    the keyboard focus (Qt asks only that control about a shortcut key); it moves along as the focus moves."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.clicks = DoubleClickFilter()
        self._last_press = None                     # (when, where, button) of the last press let through
        self._echo_seen = -100.0                    # when an echo was last dropped (this computer sends them)
        self._made = None
        self._held = None                           # (button, when) of the press that has no release yet
        self._focus = None                          # the focused control this filter is on
        self._had = None                            # the last control that had the focus
        self._stray = False                         # the focus came to its control by itself
        self._wanders = False                       # ... and may be handed on at once
        self._by_key = False                        # the last thing used to get about was the keyboard

    def watch(self, app):
        """Start watching: every window there is now, the control that has the focus, and from now on each window
        and control that gets the focus (a window that opens gets it; a drop-down list's popup gives the focus to
        its list)."""
        app.focusChanged.connect(self._focus_moved)
        app.focusWindowChanged.connect(self._window_focused)
        self._focus_moved(None, QApplication.focusWidget())

    def _window_focused(self, _window):
        self._watch_windows()

    def _watch_windows(self):
        for widget in QApplication.topLevelWidgets():
            handle = widget.windowHandle()
            if handle is not None and not handle.property('_key_guard'):
                handle.setProperty('_key_guard', True)
                handle.installEventFilter(self)

    def _came_by_itself(self, was, new) -> bool:
        """The control that had the focus is gone (another page opened, a text box was hidden), and Qt gives the focus to the next one
        it finds. (On the way there nothing may have it for a moment.)"""
        gone, self._had = was or self._had, new or was or self._had
        return (isinstance(gone, QWidget) and isinstance(new, QWidget) and shiboken6.isValid(gone) and not gone.isVisible()
                and gone.window() is new.window())

    def _focus_moved(self, was, new):
        came = self._came_by_itself(was, new)
        # Qt gives it to any control of the window first, and the stack of pages then hands it on to one of the new page
        self._stray = came or (self._wanders and isinstance(new, QWidget))
        if came and not self._wanders:
            self._wanders = True
            QTimer.singleShot(0, self, self._arrived)
        old, self._focus = self._focus, None
        if old is not None and old is not new:
            try:
                old.removeEventFilter(self)
            except RuntimeError:                    # that control was deleted
                pass
        if new is not None:
            new.installEventFilter(self)            # installing twice is harmless: Qt keeps one
            self._focus = new
        self._watch_windows()

    def _arrived(self):
        self._wanders = False

    def by_key(self) -> bool:
        return self._by_key

    def _use_keys(self, keys: bool):
        changed, self._by_key = keys != self._by_key, keys
        if changed and isinstance(self._focus, QPushButton):
            try:
                self._focus.update()                # the ring comes or goes
            except RuntimeError:                    # that control was deleted
                self._focus = None

    @staticmethod
    def _window_of(handle: QWindow) -> QWidget | None:
        for widget in QApplication.topLevelWidgets():
            if widget.windowHandle() is handle:
                return widget
        return None

    @classmethod
    def _takes_double(cls, handle: QWindow, where) -> bool:
        """Does a double-click mean something at this place of the window: a list, a text, a part of the app's own that listens to it? For
        buttons, sliders and the like every press is a click of its own."""
        widget = window = cls._window_of(handle)
        if window is not None:
            widget = window.childAt(where) or window
        while widget is not None:
            if isinstance(widget, (QAbstractButton, QAbstractSlider, QComboBox)):
                return False
            if isinstance(widget, (QLineEdit, QAbstractScrollArea)) and not isinstance(widget, QScrollArea) or _listens(widget):
                return True
            if isinstance(widget, QLabel) and widget.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByMouse:
                return True
            widget = None if widget is window else widget.parentWidget()
        return False

    def _clicks(self, window, event, kind) -> bool:
        """True when this mouse event must not go on as it is. The echo of a click is dropped (``DoubleClickFilter``).
        Qt cannot see that two clicks make a double-click when the echoes carry times from two different clocks, so on
        a computer where echoes were seen, a press near the last one within the system's double-click time is sent on
        as a double-click press instead (without this, a double-click in a list did nothing). Only where a double-click means something:
        Qt does not pass on the release after a double-click press made here, so every second quick click on a button would be lost."""
        now = time.monotonic()
        if kind == QEvent.Type.MouseButtonDblClick:
            self._last_press = None
            return False
        pressed = kind == QEvent.Type.MouseButtonPress
        if self.clicks.is_echo(pressed, event.button(), now):
            self._echo_seen = now
            return True
        if not pressed:
            return False
        where, last = event.globalPosition().toPoint(), self._last_press
        self._last_press = (now, where, event.button())
        if (last is not None and last[2] == event.button() and now - last[0] < QApplication.doubleClickInterval() / 1000
                and (where - last[1]).manhattanLength() <= QApplication.startDragDistance()
                and now - self._echo_seen < 10.0 and self._takes_double(window, event.position().toPoint())):
            self._last_press = None
            from PySide6.QtGui import QGuiApplication, QMouseEvent
            self._made = QMouseEvent(QEvent.Type.MouseButtonDblClick, event.position(), event.scenePosition(),
                                     event.globalPosition(), event.button(), event.buttons(), event.modifiers())
            QGuiApplication.sendEvent(window, self._made)
            return True
        return False

    NEAR, QUICK = 12, 0.35                          # px beside the button, seconds: still a click

    def _quick_click(self, handle: QWindow, event, kind):
        """A quick click whose release came a little beside the button, because the mouse was already moving on, counts. Pressing, moving
        away slowly and letting go still does nothing."""
        if event.button() != Qt.MouseButton.LeftButton:
            return
        window, where = self._window_of(handle), event.position().toPoint()
        held, self._held = self._held, None
        if window is None or QApplication.activePopupWidget() is not None:
            return
        if kind != QEvent.Type.MouseButtonRelease:
            widget = window.childAt(where)
            while widget is not None and not isinstance(widget, QAbstractButton):
                widget = None if widget.isWindow() else widget.parentWidget()
            if widget is not None and widget.isEnabled() and not widget.property('on_press'):
                self._held = (widget, time.monotonic())
        elif held is not None and time.monotonic() - held[1] < self.QUICK and shiboken6.isValid(held[0]) and held[0].isVisible():
            area, place = held[0].rect(), held[0].mapFrom(window, where)
            if not area.contains(place) and area.adjusted(-self.NEAR, -self.NEAR, self.NEAR, self.NEAR).contains(place):
                QTimer.singleShot(0, held[0], held[0].click)        # after Qt is done with the release

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease,
                    QEvent.Type.MouseButtonDblClick) and isinstance(obj, QWindow):
            if self._clicks(obj, event, kind):
                return True                         # an echo, or a press turned into a double-click
            self._quick_click(obj, event, kind)
        if kind == QEvent.Type.Paint and obj == self._focus and self._by_key and _is_filled(obj):
            obj.event(event)                        # the button as it is, then the ring over it
            _paint_ring(obj)
            return True
        if (kind == QEvent.Type.Paint and self._stray and obj == self._focus and not self._by_key
                and isinstance(obj, QPushButton) and type(obj).paintEvent is QPushButton.paintEvent):
            from .style import paint_button
            paint_button(obj, focus=False)          # a person on the mouse sees no ring that came from nowhere
            return True
        if kind == QEvent.Type.KeyPress and event.key() in _MOVING:
            self._use_keys(True)                    # (before Qt moves the focus)
        if kind == QEvent.Type.ShortcutOverride:
            if isinstance(obj, QWidget) and event.modifiers() == Qt.KeyboardModifier.NoModifier:
                # Qt asks the focused control, then its parents up to the window, until one takes the key.
                widget = obj
                while widget is not None:
                    if keeps_key(widget, event.key()):
                        event.accept()
                        return True
                    if widget.isWindow():
                        break
                    widget = widget.parentWidget()
        elif kind == QEvent.Type.MouseButtonPress:
            self._use_keys(False)
            window = obj.window() if isinstance(obj, QWidget) else \
                self._window_of(obj) if isinstance(obj, QWindow) else None
            if window is not None and window.testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange):
                window.setAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange, False)
        return False


def _listens(widget: QWidget) -> bool:
    """Does one of the app's own kinds of widget do something with a double-click?"""
    return any('mouseDoubleClickEvent' in vars(kind) for kind in type(widget).__mro__ if not kind.__module__.startswith('PySide6'))


_guard: _KeyGuard | None = None


def _key_guard():
    global _guard
    app = QApplication.instance()
    if _guard is None and app is not None:
        _guard = _KeyGuard(app)
        _guard.watch(app)
    return _guard


def panel() -> QFrame:
    frame = QFrame()
    frame.setProperty('role', 'panel')
    return frame


def page(widget: QWidget):
    """Mark a tab's top-level widget so it gets the window background."""
    widget.setObjectName('Page')
    widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)


_STYLED_BY = 'role', 'kind', 'strong', 'error', 'low', 'big'                  # what the style sheet asks a widget for


def set_role(widget: QWidget, role: str | None):
    """Change a widget's style role at runtime and refresh its look, also for another of these properties that was set just before. When
    all is as it was the last time, nothing is done: styling a widget again is slow, and a list calls this for each of its rows.
    (Light and dark restyle every widget by themselves.)"""
    widget.setProperty('role', role)
    now = tuple(widget.property(name) for name in _STYLED_BY)
    if getattr(widget, '_styled', None) != now:
        widget._styled = now
        widget.style().unpolish(widget)
        widget.style().polish(widget)


def set_action(widget: QPushButton, working: bool):
    """The page's one action, or "Stop" in its place while it works: outlined, with letters as large as before."""
    widget.setProperty('strong', True)
    set_role(widget, 'line' if working else 'main')


# ---------- showing a file or folder in Explorer (Windows) or Finder (Mac) ----------
# These never create anything: a file or folder that was moved or deleted gets a plain message instead
# . A tool that wants one of the
# output's standard folders opened even before it holds anything asks the guard for it (``guard.folder``).

def _launch(args: list[str]):
    hidden.popen(args)


def _file_manager(path: Path, select: bool):
    """Explorer or Finder: ``select`` shows the file selected in its folder, otherwise the folder is opened."""
    if system.IS_MAC:
        _launch(['open', '-R', str(path)] if select else ['open', str(path)])
    elif system.IS_WINDOWS:
        if select:
            _launch(['explorer', '/select,', str(path)])
        else:
            os.startfile(str(path))


def missing_text(path: Path, folder: bool = False) -> str:
    """What to say about a file or folder that is not there any more, and whether its own folder still is."""
    what = (texts.MISSING_FOLDER if folder else texts.MISSING_FILE).format(name=path.name)
    text = texts.MISSING.format(what=what, manager=file_manager_name())
    if path.parent.is_dir():
        return f'{text}\n\n{texts.FOLDER_STILL_THERE.format(folder=path.parent)}'
    return f'{text}\n\n{texts.FOLDER_GONE_TOO.format(folder=path.parent)}'


def file_manager_name() -> str:
    """Explorer or Finder, in the language in use (``system.FILE_MANAGER`` is the English name)."""
    return texts.FINDER if system.IS_MAC else texts.EXPLORER


_kept: set = set()     # windows opened without a parent: Python would delete them as soon as the call returns


def keep_until_closed(window: QWidget) -> QWidget:
    """Keep a window that does not wait (``open``) alive until it is closed, also when it has no parent."""
    _kept.add(window)
    window.destroyed.connect(lambda *_: _kept.discard(window))
    if hasattr(window, 'finished'):
        window.finished.connect(lambda *_: _kept.discard(window))
    return window


def _say_missing(parent, path: Path, folder: bool) -> QMessageBox:
    """A plain message (it does not wait: the window keeps working), with "Open containing folder" only when that
    folder still exists."""
    box = QMessageBox(QMessageBox.Icon.Information, texts.NOT_FOUND_TITLE, missing_text(path, folder),
                      QMessageBox.StandardButton.Close, parent)
    box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse
                                | Qt.TextInteractionFlag.TextSelectableByKeyboard)
    if path.parent.is_dir():
        containing = box.addButton(texts.OPEN_CONTAINING_FOLDER, QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(containing)

        def clicked(which):
            if which is containing:
                _file_manager(path.parent, select=False)
        box.buttonClicked.connect(clicked)
    keep_until_closed(box).open()
    return box


def open_folder(path, parent: QWidget | None = None) -> bool:
    """Open an existing folder in Explorer or Finder. A folder that is gone is not made again: a message says so.
    Returns True when the file manager was asked to open it."""
    path = Path(path)
    if path.is_dir():
        _file_manager(path, select=False)
        return True
    _say_missing(parent, path, folder=True)
    return False


def show_file(path, parent: QWidget | None = None) -> bool:
    """Show a file selected in Explorer or Finder (a folder is simply opened). A file that was moved or deleted is
    never made again: a message says so and offers to open the folder it was in, if that folder still exists.
    Returns True when the file manager was asked to show it."""
    path = Path(path)
    if path.is_file():
        _file_manager(path, select=True)
        return True
    if path.is_dir():
        _file_manager(path, select=False)
        return True
    _say_missing(parent, path, folder=False)
    return False


BOX_ICON = 28               # px: a question's sign
# Qt's four kinds of message box -> (icon, palette colour): core.style hands these out as the standard signs, so every
# QMessageBox of the app has them, whoever opens it (before, Qt's own glossy ones)
BOX_SIGNS = {'question': ('question', 'text'), 'information': ('info', 'text'), 'warning': ('warning', 'warning'),
             'critical': ('error', 'warning')}


def box_icon(box: QMessageBox, key: str, colour: str = 'text'):
    """Another Phosphor icon on a message box than its kind's own (``BOX_SIGNS``)."""
    from . import icons
    pixmap = icons.line_icon(key, theme_palette()[colour], BOX_ICON)
    if pixmap is not None:
        box.setIconPixmap(pixmap)


def confirm(parent, title: str, text: str, default_no: bool = True, *, yes: str = '', no: str = '') -> bool:
    """A question answered with Yes or No, or with a key named after what it does (``yes='Change 2 files'``; then the
    other one says ``no``, or Cancel)."""
    if yes:
        box = QMessageBox(QMessageBox.Icon.Question, title, text, parent=parent)
        do = box.addButton(yes, QMessageBox.ButtonRole.AcceptRole)
        leave = (box.addButton(no, QMessageBox.ButtonRole.RejectRole) if no else
                 box.addButton(QMessageBox.StandardButton.Cancel))
        box.setDefaultButton(leave if default_no else do)
        box.setEscapeButton(leave)
        box.exec()
        return box.clickedButton() is do
    buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    default = QMessageBox.StandardButton.No if default_no else QMessageBox.StandardButton.Yes
    return QMessageBox.question(parent, title, text, buttons, default) == QMessageBox.StandardButton.Yes


def info(parent, title: str, text: str):
    QMessageBox.information(parent, title, text)


def error(parent, title: str, text: str):
    QMessageBox.warning(parent, title, text)


# ---------- newer helpers (tables, empty states, segmented switches, icons) ----------

HEADER_ROOM = 24     # px around a header's text: the section padding (8 + 8) and a little air


def header_width(header, column: int) -> int:
    """The width a table header section needs to show its whole text and the sort arrow."""
    text = header.model().headerData(column, Qt.Orientation.Horizontal) if header.model() else ''
    width = header.fontMetrics().horizontalAdvance(str(text or '')) + HEADER_ROOM
    # Qt's own measure knows the header's letters; asked without the sort arrow, or every
    # column of a sortable list would keep 20 px free for it
    arrow = header.isSortIndicatorShown()
    header.setSortIndicatorShown(False)
    try:
        return max(width, header.sectionSizeHint(column))
    finally:
        header.setSortIndicatorShown(arrow)


class RowDelegate(QStyledItemDelegate):
    """Gives the rows of a tree the same height as the rows of a table, and counts the room beside a cell's words (``CELL_PAD``),
    so that a column as wide as its contents does not cut them."""

    def __init__(self, parent=None, row_height: int = 30):
        super().__init__(parent)
        self.row_height = row_height

    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        return QSize(size.width() + 2 * CELL_PAD, max(size.height(), self.row_height))


CELL_PAD = 5         # px added on both sides of a list cell: with Qt's own 3 its words start 8 px in, like the header's
ALIGN_RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


class ListHeader(QHeaderView):
    """A list's header whose words stand over the column's cells: on the right above numbers that line up on
    the right. ``right``: those columns; one whose cells are right-aligned is also noticed once there are rows."""

    def __init__(self, view):
        super().__init__(Qt.Orientation.Horizontal, view)
        self.right: set[int] = set()

    def setModel(self, model):     # noqa: N802 (Qt's name)
        super().setModel(model)
        if model is not None:
            model.rowsInserted.connect(self._look)
            model.modelReset.connect(self._look)

    def _look(self, _parent=None, first: int = 0, _last=None):
        """Read the alignment of the first row's cells (a folder row is one title, so the first row in it counts)."""
        if first:
            return                      # more of the same rows
        model = self.model()
        parent = row = QModelIndex()
        while model.rowCount(row):
            parent, row = row, model.index(0, 0, row)
        found = {column for column in range(model.columnCount()) if row.isValid() and
                 int(model.index(0, column, parent).data(Qt.ItemDataRole.TextAlignmentRole) or 0)
                 & Qt.AlignmentFlag.AlignRight.value}
        if found - self.right:
            self.right |= found
            self.viewport().update()

    def initStyleOptionForIndex(self, option, section):     # noqa: N802 (Qt's name)
        super().initStyleOptionForIndex(option, section)
        if section in self.right:
            option.textAlignment = ALIGN_RIGHT
            option.sortIndicator = option.SortIndicator.None_       # drawn by paintSection: Qt's lies over the words

    def paintSection(self, painter, rect, section):     # noqa: N802 (Qt's name)
        painter.save()
        super().paintSection(painter, rect, section)
        painter.restore()
        if section not in self.right or not self.isSortIndicatorShown() or self.sortIndicatorSection() != section:
            return
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QColor, QPolygonF
        up = 1 if self.sortIndicatorOrder() == Qt.SortOrder.AscendingOrder else -1
        x, y = rect.left() + 6, rect.top() + rect.height() / 2
        painter.save()
        painter.setRenderHint(painter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme_palette()['text']))
        painter.drawPolygon(QPolygonF([QPointF(x - 3.5, y + 2 * up), QPointF(x + 3.5, y + 2 * up), QPointF(x, y - 2 * up)]))
        painter.restore()


def style_table(view, row_height: int = 30):
    """Consistent table look: no grid or row numbers, headers over their cells (``ListHeader``), whole-row selection.
    Also used for tree lists (folders that open), which have no row numbers or grid to hide. Call it before setting up
    the columns: the list gets a new header here."""
    from PySide6.QtWidgets import QAbstractItemView, QTableView
    if isinstance(view, QTableView):
        view.verticalHeader().setVisible(False)
        view.verticalHeader().setMinimumSectionSize(row_height)
        view.verticalHeader().setDefaultSectionSize(row_height)
        view.setItemDelegate(RowDelegate(view, row_height))
        view.setShowGrid(False)
        view.setTabKeyNavigation(False)         # Tab leaves the list (else it goes through every cell); arrows move in it
        header = ListHeader(view)
        header.setSectionsClickable(True)
        view.setHorizontalHeader(header)
    else:
        view.setUniformRowHeights(True)
        view.setItemDelegate(RowDelegate(view, row_height))
        header = ListHeader(view)
        header.setSectionsClickable(view.header().sectionsClickable())
        view.setHeader(header)
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    header.setHighlightSections(False)
    header.setMinimumHeight(32)
    view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    view.setWordWrap(False)


class EmptyHint(QLabel):
    """A quiet message in the middle of an empty table; hides itself when rows appear. ``does``: under it, what the page is for."""

    def __init__(self, view, text: str, does: str = ''):
        super().__init__('\n'.join(filter(None, (text, does and does.rstrip('.') + '.'))), view.viewport())
        from PySide6.QtCore import QEvent
        self._resize_event = QEvent.Type.Resize
        self.view = view
        self.setProperty('role', 'empty')
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWordWrap(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        model = view.model()
        for signal in (model.rowsInserted, model.rowsRemoved, model.modelReset, model.layoutChanged):
            signal.connect(self.refresh)
        view.viewport().installEventFilter(self)
        self.refresh()

    def eventFilter(self, obj, event):
        if event.type() == self._resize_event:
            self.setGeometry(obj.rect().adjusted(40, 0, -40, 0))
        return False

    def refresh(self, *_):
        self.setGeometry(self.view.viewport().rect().adjusted(40, 0, -40, 0))
        self.setVisible(self.view.model().rowCount() == 0)


# ---------- new rows fade in ----------



class SteadyButton(QPushButton):
    """A checkable button that keeps its width: a page's name, one part of a ``Segmented``. The chosen one's text is bolder (theme.QSS), which Qt does not count when it
    sizes the button: the room for the bolder text is added here, so a long word (Español (México)) is never cut."""

    def sizeHint(self):     # noqa: N802 (Qt's name)
        from PySide6.QtGui import QFont, QFontMetrics
        hint = super().sizeHint()
        bold = QFont(self.font())
        bold.setWeight(QFont.Weight.Medium)
        extra = QFontMetrics(bold).horizontalAdvance(self.text()) - self.fontMetrics().horizontalAdvance(self.text())
        return QSize(hint.width() + max(0, extra), hint.height())


class Segmented(QFrame):
    """Two or more words in one outlined box, exactly one chosen (Exact | Lossless). ``big``: the size of a page's command
    line, else of an ordinary button."""

    def __init__(self, options: list[tuple[str, str]], value: str | None = None, parent=None, *, big: bool = False):
        from PySide6.QtWidgets import QButtonGroup, QHBoxLayout
        super().__init__(parent)
        self.setProperty('role', 'choice')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)
        self.group = QButtonGroup(self)
        self.buttons: dict[str, QPushButton] = {}
        for key, text in options:
            item = SteadyButton(text.replace('&', '&&'))
            item.setCheckable(True)
            item.setProperty('role', 'segment')
            item.setProperty('big', big)
            item.setCursor(Qt.CursorShape.PointingHandCursor)
            tab_focus(item)
            self.group.addButton(item)
            self.buttons[key] = item
            layout.addWidget(item)
        self.set_value(value or options[0][0])

    def value(self) -> str:
        return next(key for key, item in self.buttons.items() if item.isChecked())

    def set_value(self, key: str):
        self.buttons.get(key, next(iter(self.buttons.values()))).setChecked(True)

    def on_change(self, slot):
        self.group.buttonToggled.connect(lambda _button, checked: checked and slot(self.value()))


# ---------- on/off switch ----------

class Switch(QAbstractButton):
    """An on/off switch for a setting that applies at once (a check box is for picking items, or when a Save button
    confirms). A painted track with a thumb that slides in 150 ms, ease-out (``core.motion``; it jumps with Reduce
    Motion, with the Animations setting off, and while hidden). Optional text to its right, which is also its name for
    screen readers. Space toggles it once it has the keyboard focus (Tab), which shows a ring around the track."""

    TRACK_W, TRACK_H = 34, 18       # px
    THUMB = 12
    MARGIN = 4                      # room for the focus ring
    GAP = 9                         # between the track and the text

    def __init__(self, text: str = '', checked: bool = False, parent: QWidget | None = None, tip: str = ''):
        super().__init__(parent)
        self._position = 1.0 if checked else 0.0       # 0 = off (left), 1 = on (right); between while sliding
        self._hover = 0.0                               # 0 = resting colours, 1 = hover colours; between while fading
        self.setCheckable(True)
        self.setText(text)
        self.setChecked(checked)
        if text:
            self.setAccessibleName(text)
        if tip:
            self.setToolTip(tip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        tab_focus(self)
        self.toggled.connect(self._slide)                # a click or Space (Qt skips checkStateSet for those)

    def checkStateSet(self):
        """Qt calls this when ``setChecked`` changes the state, also while signals are blocked (a page showing a
        remembered setting, or the Limiter staying on until the user says yes), so the thumb always follows."""
        super().checkStateSet()
        self._slide(self.isChecked())

    def sizeHint(self) -> QSize:
        width = self.MARGIN * 2 + self.TRACK_W
        if self.text():
            width += self.GAP + self.fontMetrics().horizontalAdvance(self.text())
        return QSize(width, max(self.TRACK_H + self.MARGIN * 2, self.fontMetrics().height()))

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def thumb_position(self) -> float:
        return self._position

    def _slide(self, on: bool):
        from . import motion
        target = 1.0 if on else 0.0
        if not self.isVisible():
            motion.stop(self, 'thumb')
            self._move(target)
            return
        motion.tween(self, 'thumb', self._position, target, self._move, duration=motion.QUICK)

    def _move(self, value: float):
        self._position = value
        self.update()

    def hover_amount(self) -> float:
        return self._hover

    def enterEvent(self, event):     # noqa: N802 (Qt's name)
        super().enterEvent(event)
        self._fade_hover(1.0)

    def leaveEvent(self, event):     # noqa: N802 (Qt's name)
        super().leaveEvent(event)
        self._fade_hover(0.0)

    def _fade_hover(self, target: float):
        """The hover colours fade in and out over 100 ms like every button's; they jump without motion."""
        from . import motion

        def step(value):
            self._hover = value
            self.update()
        motion.tween(self, 'hover', self._hover, target, step, duration=motion.HOVER)

    def track_rect(self):
        from PySide6.QtCore import QRectF
        return QRectF(self.MARGIN, (self.height() - self.TRACK_H) / 2, self.TRACK_W, self.TRACK_H)

    def paintEvent(self, event):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QPainter, QPen
        from . import theme
        p = theme.PALETTE
        amount = self._position
        if not self.isEnabled():
            track, edge, thumb, words = (p['ground'], p['line'], p['line'], p['muted'])
        else:
            rest = theme.mix(p['edge'], p['text'], self._hover)     # darker while the mouse is on it
            on = theme.mix(p['inverse'], p['muted'], self._hover * 0.3)
            track = theme.mix(p['field'], on, amount)
            edge = theme.mix(rest, on, amount)
            thumb = theme.mix(rest, p['on_inverse'], amount)
            words = p['text']
        painter = QPainter(self)
        rect, corner = self.track_rect(), theme.SWITCH_CORNER
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.hasFocus():
            painter.setPen(QPen(QColor(p['text']), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            theme.box(painter, rect.adjusted(-3.5, -3.5, 3.5, 3.5), corner + 3)
        painter.setPen(QPen(QColor(edge), 1))
        painter.setBrush(QColor(track))
        theme.box(painter, rect.adjusted(0.5, 0.5, -0.5, -0.5), corner)
        inset = (self.TRACK_H - self.THUMB) / 2
        travel = self.TRACK_W - 2 * inset - self.THUMB
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(thumb))
        theme.box(painter, QRectF(rect.left() + inset + travel * amount, rect.top() + inset, self.THUMB, self.THUMB),
                  min(corner, self.THUMB / 2))
        if self.text():
            painter.setPen(QColor(words))
            left = int(rect.right()) + self.GAP
            painter.drawText(left, 0, self.width() - left, self.height(),
                             int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self.text())
        painter.end()


class FoldButton(QPushButton):
    """A quiet button that opens and closes a fold-out ("Adjust bands ›"): the › on its right turns 90° (pointing
    down) while open, over ``motion.NORMAL`` (it jumps with Reduce Motion or the Animations setting off). The user
    calls ``set_open`` when the fold-out opens or closes; the text stays the same, screen readers hear the state from
    the accessible description."""

    SIZE = 12                       # px, the chevron's square

    def __init__(self, text: str, slot=None, tip: str = ''):
        super().__init__(text)
        self.setAccessibleName(text)
        if slot:
            self.clicked.connect(slot)
        if tip:
            self.setToolTip(tip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)      # the icon (the ›) after the words
        self.setIconSize(QSize(self.SIZE, self.SIZE))
        tab_focus(self)
        self._open = False
        self._angle = 0.0
        self.retheme = self._draw       # a theme switch redraws the chevron
        self._draw()

    def is_open(self) -> bool:
        return self._open

    def angle(self) -> float:
        return self._angle

    def set_open(self, open_: bool):
        from . import motion
        self._open = bool(open_)
        self.setAccessibleDescription(texts.OPEN if self._open else texts.CLOSED)
        target = 90.0 if self._open else 0.0
        if not self.isVisible():
            motion.stop(self, 'chevron')
            self._turn(target)
            return
        motion.tween(self, 'chevron', self._angle, target, self._turn, duration=motion.NORMAL)

    def _turn(self, angle: float):
        self._angle = angle
        self._draw()

    def _draw(self):
        from . import theme
        self.setIcon(chevron_icon(self._angle, theme.PALETTE['muted'], self.SIZE))


def chevron_icon(angle: float, colour: str, size: int = 14, gap: int = 0):
    """The small arrow of a fold-out or a menu, pointing right and turned by ``angle`` degrees (90 points down).
    Switched off, it takes the muted colour like the button's words. ``gap``: that many px stay free left of it."""
    from . import theme
    return _chevron(angle, colour, theme.PALETTE['muted'], size, gap)


@lru_cache(maxsize=256)             # every row of a list asks for the same ones; the colours of the look are part of the question
def _chevron(angle: float, colour: str, muted: str, size: int, gap: int):
    from PySide6.QtGui import QIcon, QPainter, QPixmap, QTransform
    from . import icons

    def draw(shade: str):
        turned = icons.line_icon('caret-right', shade, size * 2).transformed(
            QTransform().rotate(angle), Qt.TransformationMode.SmoothTransformation)
        ratio = turned.devicePixelRatio()
        side = round(size * 2 * ratio)          # turned half-way it is wider: keep the middle
        middle = turned.copy((turned.width() - side) // 2, (turned.height() - side) // 2, side, side)
        middle.setDevicePixelRatio(ratio * 2)
        if not gap:
            return middle
        whole = QPixmap(side + round(gap * 2 * ratio), side)
        whole.setDevicePixelRatio(ratio * 2)
        whole.fill(Qt.GlobalColor.transparent)
        painter = QPainter(whole)
        painter.drawPixmap(gap, 0, middle)
        painter.end()
        return whole
    icon = QIcon(draw(colour))
    icon.addPixmap(draw(muted), QIcon.Mode.Disabled)
    return icon


class MenuButton(QPushButton):
    """A button that opens a small menu (``self.menu``): "MP4 ▾". The ▾ is drawn
    after the words (alone when there are none). The menu opens under the button, or over it with ``up=True`` (rows at
    the bottom of a page), lined up with its left edge, or its right edge with ``align='right'``."""

    def __init__(self, text: str = '', role: str | None = None, tip: str = '', *, up: bool = False,
                 align: str = 'left', parent: QWidget | None = None):
        super().__init__(text, parent)
        from PySide6.QtWidgets import QMenu
        from . import theme
        if role:
            self.setProperty('role', role)
        if tip:
            self.setToolTip(tip)
        self.setAccessibleName(text or tip)
        self.setAccessibleDescription(texts.OPENS_MENU)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)      # the ▾ after the words
        self._arrow_colour = 'on_inverse' if role in ('primary', 'main') else 'text'
        theme.bind(self, self._draw_arrow)
        tab_focus(self)
        self.up, self.align = up, align
        self.menu = QMenu(self)
        self.menu.setToolTipsVisible(True)
        opens_menu(self, self.show_menu)

    def _draw_arrow(self):
        """The arrow in the colour of the words."""
        from . import theme
        gap = theme.ARROW_GAP if self.text() else 0
        self.setIcon(chevron_icon(90, theme.PALETTE[self._arrow_colour], theme.ARROW, gap))
        self.setIconSize(QSize(theme.ARROW + gap, theme.ARROW))

    def setText(self, text: str):       # noqa: N802 (Qt's name)
        had = bool(self.text())
        super().setText(text)
        if had != bool(text):
            self._draw_arrow()

    def add_action(self, text: str, slot, tip: str = ''):
        from PySide6.QtGui import QAction
        action = QAction(text.replace('&', '&&'), self.menu)        # "&" marks a letter otherwise ("R&B/Soul")
        action.triggered.connect(slot)
        if tip:
            action.setToolTip(tip)
        self.menu.addAction(action)
        return action

    def show_menu(self):
        drop_menu(self.menu, self, up=self.up, right=self.align == 'right')


class Pick(MenuButton):
    """One of several, chosen from a menu: shows the chosen one of its ``names`` ({key: words}). ``name``: what is chosen here."""
    picked = Signal(object)

    def __init__(self, names: dict, name: str, value, tips: dict | None = None):
        super().__init__('', role='menu')
        self.names, self.name = names, name
        self.actions_ = {}
        for key, words in names.items():
            action = self.add_action(words, lambda _checked=False, key=key: self._pick(key), (tips or {}).get(key, ''))
            action.setCheckable(True)
            self.actions_[key] = action
        self.setToolTip(name)
        self.set_value(value)

    def _pick(self, key):
        self.set_value(key)
        self.picked.emit(key)

    def set_value(self, key):
        self.value = key
        self.setText(self.names[key])
        self.setAccessibleName(f'{self.name}: {self.names[key]}')
        for other, action in self.actions_.items():
            action.setChecked(other == key)


# ---------- settings rows ----------

class SettingRow(QFrame):
    """One setting: its title, short notes in dim text under it, and its controls on the right. ``add_below`` puts a
    widget across the row's whole width under that line (a path box, release notes). ``sub=True``: a row inside a
    fold-out, indented. Rows sit in a ``SettingGroup``, which draws the thin lines between them."""

    def __init__(self, title: str, note: str | QLabel = '', *controls: QWidget, buddy: QWidget | None = None,
                 sub: bool = False):
        super().__init__()
        from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout
        self.setObjectName('SettingRow')
        self.setProperty('sub', sub)
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(32 if sub else 16, 10, 16, 10)
        self.outer.setSpacing(8)
        self.line = QHBoxLayout()
        self.line.setSpacing(8)
        self.texts = QVBoxLayout()
        self.texts.setSpacing(2)
        self.title = label(title, wrap=True)
        if buddy is not None:
            self.title.setBuddy(buddy)
        self.texts.addWidget(self.title)
        self.line.addLayout(self.texts, 1)
        self.outer.addLayout(self.line)
        self.note_labels: list[QLabel] = []
        if isinstance(note, QLabel) or note:
            self.add_note(note)
        for control in controls:
            self.add(control)
        if not title:
            self.title.setVisible(False)           # never shown: it has a parent already

    def add_note(self, note: str | QLabel) -> QLabel:
        """A line of dim text under the title (an existing label keeps its own role, e.g. 'ok' or 'error')."""
        if not isinstance(note, QLabel):
            note = label(note, 'dim', True)
        note.setWordWrap(True)
        self.texts.addWidget(note)
        self.note_labels.append(note)
        return note

    def add(self, control: QWidget) -> QWidget:
        """A control on the right, after the ones already there."""
        self.line.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        margins = self.outer.contentsMargins()          # a switch keeps room for its focus ring: its track still ends
        margins.setRight(16 - (Switch.MARGIN if isinstance(control, Switch) else 0))    # where the other controls do
        self.outer.setContentsMargins(margins)
        return control

    def add_below(self, widget: QWidget, at: int | None = None) -> QWidget:
        """A widget across the whole row under the title line (``at``: its place among the ones below)."""
        if at is None:
            self.outer.addWidget(widget)
        else:
            self.outer.insertWidget(1 + at, widget)
        return widget


class FoldRow(SettingRow):
    """A row that folds out more rows under it (Programs, Files created, Run tests). Click anywhere on it (or Tab to
    its › and press Space): ``body`` opens by height over ``motion.NORMAL`` and the › turns down; with Reduce Motion
    or the Animations setting off it jumps. Starts closed. Put rows in ``body_layout`` (``SettingRow(..., sub=True)``).
    ``opening``: just before the body shows, for a body that is only filled when someone looks."""
    opening = Signal()

    def __init__(self, title: str, note: str | QLabel = '', *controls: QWidget):
        super().__init__(title, note, *controls)
        from PySide6.QtWidgets import QVBoxLayout
        self.setProperty('fold', True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        for words in (self.title, *self.note_labels):
            words.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)   # a click folds, not selects
        self.chevron = FoldButton('', self.toggle)
        self.chevron.setAccessibleName(title)
        self.chevron.setAccessibleDescription(texts.CLOSED)
        self.add(self.chevron)
        self.body = QFrame()
        self.body.setObjectName('FoldBody')
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(0)
        self._open = False

    def add_note(self, note):
        note = super().add_note(note)
        if hasattr(self, 'chevron'):            # notes added later must not catch the click either
            note.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        return note

    def is_open(self) -> bool:
        return self._open

    def toggle(self):
        self.set_open(not self._open)

    def set_open(self, open_: bool):
        """Open or close the body; pressing again half-way turns round from where it got to."""
        from . import motion
        show = bool(open_)
        if show == self._open and motion.running(self, 'reveal') is None:
            return
        self._open = show
        self.chevron.set_open(show)
        if show:
            self.opening.emit()
        body = self.body

        def done():
            body.setMaximumHeight(16777215)              # QWIDGETSIZE_MAX: free again
            body.setVisible(show)
        if not self.isVisible():
            motion.stop(self, 'reveal')
            done()
            return
        start = body.maximumHeight() if motion.running(self, 'reveal') else (0 if show else body.height())
        body.setVisible(True)
        target = body.sizeHint().height() if show else 0
        body.setMaximumHeight(start)
        motion.tween(self, 'reveal', start, target, lambda value: body.setMaximumHeight(round(value)),
                     duration=motion.NORMAL, done=done)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.toggle()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mousePressEvent(self, event):
        event.accept()                          # so the release comes here


class SettingGroup(QWidget):
    """A short heading and one frame holding its rows, with a thin line between rows (not one box per setting)."""

    def __init__(self, title: str):
        super().__init__()
        from PySide6.QtWidgets import QVBoxLayout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.heading = label(title, 'heading')
        layout.addWidget(self.heading)
        self.frame = QFrame()
        self.frame.setObjectName('SettingGroup')
        self.rows_layout = QVBoxLayout(self.frame)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(0)
        layout.addWidget(self.frame)
        self.rows: list[SettingRow] = []

    def add(self, row: SettingRow) -> SettingRow:
        self.rows_layout.addWidget(row)
        self.rows.append(row)
        if isinstance(row, FoldRow):
            self.rows_layout.addWidget(row.body)
            row.body.setVisible(False)          # closed at the start (it has a parent now)
        return row


def divider(vertical: bool = False, length: int = 18) -> QFrame:
    """A 1 px line: across a page (above an editor or the bottom strip), or upright between two toolbar groups."""
    line = QFrame()
    line.setProperty('role', 'divider')
    if vertical:
        line.setFixedSize(1, length)
    else:
        line.setFixedHeight(1)
    return line
