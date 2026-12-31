"""What changes on a page moves there instead of jumping: rows that come, go and change their place, an empty page that is filled,
messages and results, a list that goes to another place.

The change itself is always done at once, so the mouse, the keys and the tests find everything where it will be. What is seen
moving is a picture: ``change`` takes one before and one after and moves the parts between the two on a sheet that lies over the page
for ``motion.NORMAL`` ms, lets every click through, and is gone afterwards. So nothing can stay behind half-way, and a page is laid
out once, not for every picture of the movement.

    with moves.change(self.scroll, lambda: self.rows):                  # the rows: widgets, or {name: QRect}
        self.column.insertWidget(...)

    with moves.around(self.options):                                    # it opens, or its controls change: all beside it gives way
        self.more.setVisible(True)

    moves.show(self.result, bool(words))                                # in the place of setVisible

Without animation (``motion.enabled``) all of it is the bare change.
"""
from __future__ import annotations

import sys
from contextlib import ExitStack, contextmanager
from functools import partial, wraps
from itertools import count

import shiboken6
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QRegion
from PySide6.QtWidgets import (QAbstractItemView, QAbstractScrollArea, QAbstractSlider, QAbstractSpinBox, QApplication, QLineEdit,
                               QMainWindow, QPlainTextEdit, QScrollArea, QSplitter, QStackedWidget, QTextEdit, QWidget)

from . import live, middle, motion, theme
from .live import between

_INPUTS = QLineEdit, QAbstractSpinBox, QTextEdit, QPlainTextEdit, QAbstractSlider
_HOLDERS = QStackedWidget, QSplitter
_EDGE = 16              # px at the lower end of a list or panel that belong to its frame
_LEAVES = 0.6           # what goes is gone after this part of the way, so that it is not in the way of what comes
_sheets: dict[int, _Sheet] = {}
_numbers = count(1)


def picture_of(area: QWidget) -> QImage:
    """This part of the window as it is on the screen now, with whatever lies under the widget."""
    window, ratio, large = area.window(), area.devicePixelRatioF(), area.rect().size()        # (a page may have a ``size`` of its own)
    image = QImage(large * ratio, QImage.Format.Format_RGB32)
    image.setDevicePixelRatio(ratio)
    image.fill(QColor(theme.PALETTE['ground']))
    painter = QPainter(image)
    window.render(painter, QPoint(0, 0), QRegion(QRect(area.mapTo(window, QPoint(0, 0)), large)))
    painter.end()
    return image


def as_it_was(area: QWidget) -> QImage:
    """``picture_of``, for a page that nothing has happened to yet: a copy of what the window painted last, which costs next to
    nothing. A Mac hands its last picture on and has none to copy."""
    window = area.window()
    if sys.platform == 'darwin' or window.windowHandle() is None or not window.windowHandle().isExposed():
        return picture_of(area)
    window.repaint(0, 0, 1, 1)              # with it goes everything that still waits to be painted
    painted = window.backingStore().paintDevice() if window.backingStore() is not None else None
    ratio, place = area.devicePixelRatioF(), QRect(area.mapTo(window, QPoint(0, 0)), area.rect().size())
    if not isinstance(painted, QImage) or painted.devicePixelRatio() != ratio or not window.rect().contains(place):
        return picture_of(area)
    # The same rounding as an empty picture of this size, which the later one is.
    image = painted.copy(QRect(QPoint(round(place.x() * ratio), round(place.y() * ratio)), place.size() * ratio))
    image.setDevicePixelRatio(ratio)
    return image.convertToFormat(QImage.Format.Format_RGB32)


def parts(*holders: QWidget, deep: bool = False) -> list[QWidget]:
    """What is seen in these widgets, one by one: plain holders and lists that scroll are taken apart. ``deep``: so are splitters and pages
    that lie over each other."""
    found = []
    for holder in holders:
        for child in holder.children():
            if not isinstance(child, QWidget) or child.isWindow() or child.isHidden() or isinstance(child, (_Sheet, _Ghost)):
                continue
            inside = child.widget() if isinstance(child, QScrollArea) else child
            plain = inside is not None and (type(inside).paintEvent is QWidget.paintEvent or deep and isinstance(inside, _HOLDERS))
            found += (plain and parts(inside, deep=deep)) or [child]
    return found


def _window_of(area: QWidget, part: QWidget) -> QRect | None:
    """What of ``area`` the part can be seen in, when it lies in a list that scrolls."""
    over = part.parentWidget()
    while over is not None and over is not area:
        above = over.parentWidget()
        if isinstance(above, QAbstractScrollArea) and above.viewport() is over:
            return QRect(over.mapTo(area, QPoint(0, 0)), over.rect().size())
        over = above
    return None


def _places(area: QWidget, items, windows: dict) -> dict:
    """Where each part is: {part: QRect in ``area``}. ``windows`` learns which of them are seen only through a part of it."""
    found = items() if callable(items) else items
    windows.clear()
    if isinstance(found, dict):
        if isinstance(area, QAbstractScrollArea):
            windows.update(dict.fromkeys(found, area.viewport().geometry()))
        return {name: QRect(place) for name, place in found.items()}
    places = {}
    for part in found:
        if isinstance(part, tuple):                 # it says itself where it is, or where it waits out of sight
            places[id(part[0])] = QRect(part[1])
        elif part.isVisibleTo(area) and area.isAncestorOf(part):
            places[id(part)] = QRect(part.mapTo(area, QPoint(0, 0)), part.rect().size())
            if (window := _window_of(area, part)) is not None:
                windows[id(part)] = window
    return places


def _can_move(area: QWidget) -> bool:
    if not motion.enabled() or not area.isVisible() or area.window().isMinimized():
        return False
    over, seen = area, area.rect()
    while over is not None and not over.isWindow():         # a page that is just coming in brings its changes with it
        if over.graphicsEffect() is not None or over is not area and id(over) in _sheets:
            return False
        over, seen = over.parentWidget(), seen.translated(over.pos())
        seen = seen.intersected(over.rect())
    return not seen.isEmpty()               # (Qt's own answer counts what a sheet covers as out of sight)


def _above(widget: QWidget, area: QWidget):
    """The widget and those it lies in, up to ``area``."""
    while widget is not None and widget is not area:
        yield widget
        widget = widget.parentWidget()


@contextmanager
def change(area: QWidget, items=(), *, duration: float = motion.NORMAL, held: QWidget | None = None, front: QWidget | None = None,
           films: bool = False, pressed: bool = False, ground: str = 'ground'):
    """What is done inside is seen as a movement. ``items``: the parts that keep who they are, as widgets or as ``{name: QRect}`` (or a
    function that gives them): they glide to their new places, new ones fade in, others fade out. The rest goes over from the one
    picture into the other. A change on top of a change goes on from what is seen at that moment. ``held``: the part that the hand is
    moving; it is where it belongs from the first picture on. ``front``: a part as wide as ``area`` that slides over all others from its
    lower edge; ``items`` has it as ``(widget, QRect)``, also while it is hidden below. ``films``: videos grow and shrink with their
    places, and one that plays goes on. ``pressed``: it comes with the press of a mouse button already, not with its release.
    ``ground``: the colour (of the palette) that ``items`` lie on."""
    dragged = held is None and not pressed and QApplication.mouseButtons()
    if not _can_move(area) or dragged:              # while the hand moves something, the page follows it at once
        finish(area)
        yield
        return
    running = _sheets.get(id(area))
    if running is not None and running.fresh:               # several changes in one go are one
        yield
        return
    sheet = running
    if sheet is None:
        playing = live.Playing(area) if films else None         # first: what the graphics card draws is in no picture of the window
        sheet = _Sheet(area, as_it_was(area), items, front, playing)
        sheet.ground = ground
        motion.arrive(area, 'fade', 'ghost')                    # what still came or went there is in that picture: it is part of this now
    for other in list(_sheets.values()):                    # what moves inside is part of this now
        if other is not sheet and area.isAncestorOf(other.area):
            other.end()
    sheet.items, sheet.duration, sheet.held, sheet.waits = items, duration, held, True
    try:
        yield
    except BaseException:
        sheet.waits = False
        sheet.end()
        raise
    if not sheet.over:
        sheet.raise_()                      # a stack puts the page it turns to on top
    QTimer.singleShot(0, sheet, sheet.go)   # once everything has found its place, which is before the next picture


def around(widget: QWidget, *, duration: float = motion.NORMAL):
    """``change`` for something in the middle of a page that opens, closes or gets other controls: they and what stands beside
    ``widget`` glide to their new places."""
    beside = widget.parentWidget()
    if beside is None or widget.isWindow():
        return change(widget, lambda: parts(widget), duration=duration)
    return change(beside, lambda: [*parts(widget), *(part for part in parts(beside) if part is not widget)], duration=duration)


def gliding(areas, *, duration: float = motion.QUICK):
    """For the method that brings a page up to date: what it changes in the widgets ``areas(page)`` gives (or
    ``(widget, items)``) is seen as a movement."""
    def decorate(method):
        @wraps(method)
        def moved(page, *args, **named):
            with ExitStack() as open_ones:
                for area in areas(page):
                    area, items = area if isinstance(area, tuple) else (area, partial(parts, area))
                    open_ones.enter_context(change(area, items, duration=duration))
                return method(page, *args, **named)
        return moved
    return decorate


def turn(stack: QStackedWidget, index: int):
    """``setCurrentIndex``: the one goes over into the other."""
    if stack.currentIndex() != index:
        with change(stack):
            stack.setCurrentIndex(index)


def finish(area: QWidget):
    """End what moves there at once."""
    sheet = _sheets.get(id(area))
    if sheet is not None:
        sheet.end()


def _page_area(stack: QStackedWidget) -> QWidget:
    """What the pages are seen in: it keeps its size when they have different heights."""
    view = stack.parentWidget().parentWidget() if stack.parentWidget() is not None else None
    return view if isinstance(view, QScrollArea) else stack


def open_page(stack: QStackedWidget, index: int, *, pressed: bool = False):
    """``setCurrentIndex`` for the app's pages: the page that is seen goes over straight into the new one. There is never an empty moment
    between them, for in the dark that is a black flash. Whoever opens the next page meanwhile goes on from what is seen, also when it is
    Activity that is still on its way: that goes on too, with the new page behind it. ``pressed``: as in ``change``."""
    area = _page_area(stack)
    over = next((_sheets[id(holder)] for holder in _around(area) if id(holder) in _sheets), None)
    if over is not None and stack.currentIndex() != index:
        over.whole = over.alone = True
        with change(over.area, over.items, duration=max(motion.PAGE, over.left()), pressed=pressed):
            stack.setCurrentIndex(index)
        return
    if stack.currentIndex() == index or not _can_move(area) or not pressed and QApplication.mouseButtons():
        if stack.currentIndex() != index:
            finish(area)
        stack.setCurrentIndex(index)
        return
    playing = live.Playing(area)            # what the graphics card draws gets into the picture of the old page, which stops now
    try:
        with change(area, duration=motion.PAGE, pressed=pressed):
            _sheets[id(area)].whole = True
            stack.setCurrentIndex(index)
    finally:
        playing.end()


def _around(area: QWidget):
    """What it lies in, up to its window."""
    while not area.isWindow() and area.parentWidget() is not None:
        area = area.parentWidget()
        yield area


@contextmanager
def recoloured(windows, *, duration: float = motion.NORMAL):
    """Other colours for whole windows: what was seen stays while they are made, which takes a moment, and goes over into the new ones."""
    kinds = Qt.WindowType.Popup, Qt.WindowType.ToolTip, Qt.WindowType.SplashScreen
    before = [(window, as_it_was(window)) for window in windows if window.windowType() not in kinds and _can_move(window)
              and not window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)]
    for sheet in list(_sheets.values()):
        if any(sheet.area.window() is window for window, _ in before):
            sheet.end()
    yield
    for window, picture in before:
        if shiboken6.isValid(window) and _can_move(window):
            finish(window)
            sheet = _Sheet(window, picture, ())
            sheet.duration, sheet.whole = duration, True
            QTimer.singleShot(0, sheet, sheet.go)


def _or_ends(step):
    """If something goes wrong in a step of a sheet, its picture must not stay over the page. The error is told as ever."""
    @wraps(step)
    def careful(sheet):
        try:
            step(sheet)
        except Exception:
            sheet.end()
            raise
    return careful


class _Sheet(QWidget):
    """The picture of a change, laid over the place where it happens."""

    def __init__(self, area: QWidget, before: QImage, items, front: QWidget | None = None, playing: live.Playing | None = None):
        super().__init__(area)
        self.area, self.items, self.duration, self.held = area, (), motion.NORMAL, None
        self.front, self.playing, self.ground = id(front), playing, 'ground'
        self.old_windows, self.windows = {}, {}         # part -> what it is seen through, before and after
        self.before, self.old = before, _places(area, items, self.old_windows)
        self.films: dict = {}               # videos: part -> the widget
        self.old_films, self.new_films = self._films(self.old), {}      # part -> where in the area the picture lies
        self.after: QImage | None = None
        self.new: dict = {}
        self.number = next(_numbers)
        self.fresh = True                   # the change has not been looked at yet
        self.waits = True                   # a change has been made that is not on its way yet
        self.over = False
        self.whole = False                  # it covers all, the box that has the focus too: nobody has typed there yet
        self.alone = False                  # only what is in front is a part of its own: the page behind it is another one now
        self._part = 0.0
        self._still = self._parts = None    # the ground under the parts; the parts that are in sight
        self._lower: set = set()            # those that get lower or higher
        self._middles: dict = {}            # those of them with words in the middle
        self._sized: set = set()            # those that get wider or narrower with it: a square, a picture
        self._others: set = set()           # those of them that look different now
        self._last = False
        self._colours = dict(theme.PALETTE)
        self.ensurePolished()               # first: the app's style sheet makes every widget see-through, and all under it is painted too
        for attribute in (Qt.WidgetAttribute.WA_TransparentForMouseEvents, Qt.WidgetAttribute.WA_OpaquePaintEvent,
                          Qt.WidgetAttribute.WA_NoSystemBackground):
            self.setAttribute(attribute)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setGeometry(area.rect())
        _sheets[id(area)] = self
        area.installEventFilter(self)
        if isinstance(area, QAbstractItemView) and area.selectionModel() is not None:       # who goes through a list sees each step at once
            area.selectionModel().selectionChanged.connect(self._scrolled)
        self.show()
        self.raise_()

    @_or_ends
    def go(self):
        """On the way to how the page is now, from what is seen at this moment."""
        if self.over or not self.waits:
            return
        QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
        if self.over:
            return
        if self.area.rect().size() != self.size():     # the layout gave it another size, not only for a moment on the way
            self.end()
            return
        self.waits = False
        windows: dict = {}
        after, new, films = self._page(windows)
        if self.over:                       # so did what was laid out only for the picture
            return
        self._follow_bars()
        if self.fresh:
            self.fresh = False
        elif after == self.after and new == self.new:
            return                          # nothing new: what moves goes on as it was
        else:
            seen = self._as_seen(), self.places_now(), {name: self._film_at(name)[1] for name in self.new_films}
            self.old_windows = {name: self._window(name) for name in seen[1]}
            self.before, self.old, self.old_films = seen
        if self.alone:
            self.old = {name: place for name, place in self.old.items() if name == self.front}
            self.old_films = {}
            if self.playing is not None:        # (what it showed is in the picture)
                self.playing.end()
                self.playing = None
        self.after, self.new, self._last, self._part = after, new, False, 0.0
        self.windows, self.new_films = windows, films
        self._leave_free()
        if self.before.size() != after.size() or self.before == after:
            self.end()
            return
        self._prepare()
        motion.tween(self, 'change', 0.0, 1.0, self._show, duration=self.duration, done=self._arrived)

    def _follow_bars(self):
        """Scrolling ends it. Asked for anew each time: a page may have built its lists again, and one that is gone must not be touched."""
        views = [self.area] if isinstance(self.area, QAbstractScrollArea) else []
        if self.whole or not views:             # (a page that was just opened has bars of its own)
            views += self.area.findChildren(QAbstractScrollArea)
        for bar in (view.verticalScrollBar() for view in views if view.isVisible()):
            if bar.property('sheet') != self.number:
                bar.setProperty('sheet', self.number)
                bar.valueChanged.connect(self._scrolled)

    def _leave_free(self):
        """The box that is being typed in is never covered: each letter is seen at once."""
        box = QApplication.focusWidget()
        if (not self.whole and isinstance(box, _INPUTS) and self.area.isAncestorOf(box) and self.old.get(id(box)) == self.new.get(id(box))
                and not any(id(over) == self.front for over in _above(box, self.area))):
            self.setMask(QRegion(self.rect()) - QRegion(QRect(box.mapTo(self.area, QPoint(0, 0)), box.rect().size())))
        else:
            self.clearMask()

    @_or_ends
    def _arrived(self):
        """What happened on the page meanwhile (a file was read, a picture came) is no jump either."""
        now = None if self._last else self._page({})[0]
        if self.over:
            return
        if now is None or now == self.after or now.size() != self.after.size():
            self.end()
            return
        self.before, self.after = self.after, now
        self.old, self.held = self.new, None        # (all of them: whoever changes something now goes on from where they are)
        self.old_films, self.old_windows = self.new_films, self.windows
        self._last, self._part = True, 0.0
        self._prepare()
        motion.tween(self, 'change', 0.0, 1.0, self._show, duration=motion.QUICK, done=self.end)

    def _page(self, windows: dict) -> tuple[QImage, dict, dict]:
        """How the page itself looks now, and where its parts and its videos are."""
        self.hide()
        try:
            image, places = picture_of(self.area), _places(self.area, self.items, windows)
            if self.alone:
                places = {name: place for name, place in places.items() if name == self.front}
            films = self._films(places)
            if films:                                   # they are painted apart, whatever they show by now
                painter = QPainter(image)
                for name in films:
                    painter.fillRect(places[name].intersected(windows.get(name, self.rect())), QColor(theme.PALETTE['ground']))
                painter.end()
            return image, places, films
        finally:
            self.show()
            self.raise_()

    def _as_seen(self) -> QImage:
        image = QImage(self.after.size(), self.after.format())
        image.setDevicePixelRatio(self.after.devicePixelRatio())
        painter = QPainter(image)
        self._paint(painter)
        painter.end()
        return image

    def _prepare(self):
        """Sort out what stays, comes and goes, once for the whole movement."""
        if self.held is not None and id(self.held) in self.new:         # what the hand moves is there at once
            self.old[id(self.held)] = self.new[id(self.held)]
        self._parts = [name for name in {**self.old, **self.new}        # (what stays where it is goes over from the one into the other)
                       if any(name in places and self._seen(name, places) for places in (self.old, self.new)) and self._moves(name)]
        if self.held is not None:
            self._parts.sort(key=lambda name: name == id(self.held))    # and over the others
        self._parts.sort(key=lambda name: name == self.front)
        self._still = tuple(self._ground(image, places) for image, places in ((self.before, self.old), (self.after, self.new)))
        if self.front in self._parts:
            self._behind_front()
        if self._still[0] == self._still[1]:
            self._still = self._still[1:]
        self._lower = {name for name in self._parts if self._gets_lower(name)}
        found = {name: middle.of(self._cut(self.before, self.old[name]), self._cut(self.after, self.new[name])) for name in self._lower}
        self._sized = {name for name in self._parts if self._gets_another_size(name)}
        found |= {name: middle.square(self._cut(self.before, self.old[name]), self._cut(self.after, self.new[name]))
                  for name in self._sized}
        self._middles = {name: words for name, words in found.items() if words is not None}
        self._others = {name for name in self._parts if name in self.old and name in self.new
                        and name not in self._lower | self._sized and self._looks_new(name)}

    def _scrolled(self, *_):
        if not self.waits:
            self.end()

    def _moves(self, name) -> bool:
        old, new = self.old.get(name), self.new.get(name)
        return (old is None or new is None or old.topLeft() != new.topLeft() or name in self.new_films or self._gets_lower(name)
                or self._gets_another_size(name) or self.held is not None and name == id(self.held))

    def _gets_lower(self, name) -> bool:
        """The front takes a part of its height, or gives it back: a list, an empty page's panel."""
        return self._makes_room(name) and abs(self.old[name].width() - self.new[name].width()) <= _EDGE       # (its page got a scroll bar)

    def _gets_another_size(self, name) -> bool:
        """The same for what gets narrower with it, because it keeps its shape."""
        if not self._makes_room(name) or self._gets_lower(name):
            return False
        old, new = self.old[name], self.new[name]
        return abs(old.width() * new.height() - new.width() * old.height()) <= _EDGE * max(old.height(), new.height())

    def _makes_room(self, name) -> bool:
        old, new = self.old.get(name), self.new.get(name)
        return (self.front in self.new and name != self.front and name not in self.new_films and old is not None and new is not None
                and old.height() != new.height() and min(old.height(), new.height()) > 2 * _EDGE
                and self._seen(name, self.old) == old and self._seen(name, self.new) == new)

    def _behind_front(self):
        """It slides over the page, or off it: so there the page is as it is while nothing lies over it."""
        still, ratio = self._still, self.after.devicePixelRatio()
        for at, places, page in ((1, self.new, self.old), (0, self.old, self.new)):
            place = QRect(places[self.front])
            place.setBottom(page[self.front].top() - 1)
            if place.height() > 0:
                painter = QPainter(still[at])
                painter.drawImage(QRectF(place), still[1 - at], QRectF(place.x() * ratio, place.y() * ratio, place.width() * ratio,
                                                                       place.height() * ratio))
                painter.end()
                return

    def _seen(self, name, places: dict) -> QRect:
        """What is in sight of this part."""
        seen = places[name].intersected((self.old_windows if places is self.old else self.windows).get(name, self.rect()))
        if name != self.front and self.front in places:
            seen = seen.intersected(QRect(0, 0, self.width(), max(0, places[self.front].top())))
        return seen

    def _window(self, name) -> QRect:
        """What it is seen through on the way."""
        windows = [found[name] for found in (self.old_windows, self.windows) if name in found]
        return windows[0].united(windows[-1]) if windows else self.rect()

    # ----- videos -----
    def _films(self, places: dict) -> dict:
        """Where in the area the picture of each video lies that is a part of its own."""
        found = {} if self.playing is None else {id(film): film for film in live.pictures(self.area) if id(film) in places}
        self.films.update(found)            # (what is seen until now can have others than what comes)
        return {name: film.place().translated(QPointF(film.mapTo(self.area, QPoint(0, 0)))) for name, film in found.items()}

    def _film_at(self, name) -> tuple[QRectF, QRectF]:
        """The place of the widget and that of its picture on the way."""
        old, new = self.old.get(name, self.new[name]), self.new[name]
        there = self.new_films[name]
        return between(QRectF(old), QRectF(new), self._part), between(self.old_films.get(name, there), there, self._part)

    def _looks_new(self, name) -> bool:
        """Its words or its picture changed too: then the old look fades while it moves."""
        old, new = self.old[name], self.new[name]
        whole = self._seen(name, self.old) == old and self._seen(name, self.new) == new
        alike = old.size() == new.size() and self._seen(name, self.old).height() == self._seen(name, self.new).height()
        return (whole or alike) and self._cut(self.before, old) != self._cut(self.after, new)

    @staticmethod
    def _cut(image: QImage, place: QRect) -> QImage:
        ratio = image.devicePixelRatio()
        return image.copy(round(place.x() * ratio), round(place.y() * ratio), round(place.width() * ratio), round(place.height() * ratio))

    def _ground(self, image: QImage, places: dict) -> QImage:
        """A picture without its parts."""
        if not any(name in places for name in self._parts):
            return image
        ground = QImage(image)
        painter = QPainter(ground)
        for name in self._parts:
            if name in places:
                painter.fillRect(self._seen(name, places), QColor(theme.PALETTE[self.ground]))
        painter.end()
        return ground

    def places_now(self) -> dict:
        """Where the parts are seen at this moment."""
        now = {}
        for name in {**self.old, **self.new}:
            old, new = self.old.get(name), self.new.get(name)
            if name in self.new_films:
                now[name] = self._film_at(name)[0].toRect()
                continue
            now[name] = QRect(self._between(old, new)) if old is not None and new is not None else new if new is not None else old
        return now

    def _between(self, old: QRect, new: QRect) -> QRect:
        way = new.topLeft() - old.topLeft()
        return QRect(old.topLeft() + QPoint(round(way.x() * self._part), round(way.y() * self._part)), new.size())

    def left(self) -> float:
        """How many ms it still takes."""
        move = motion.running(self, 'change')
        return self.duration if move is None else move.duration() - move.currentTime()

    def _show(self, part: float):
        self._part = part
        self.update()

    def end(self, *_):
        """All of it is over: only the page itself is there."""
        if self.over:
            return
        self.over = True
        if _sheets.get(id(self.area)) is self:
            del _sheets[id(self.area)]
        motion.stop(self, 'change')
        if self.playing is not None:
            self.playing.end()
        if shiboken6.isValid(self):
            if shiboken6.isValid(self.area):
                self.area.removeEventFilter(self)
            self.before = self.after = self._still = None
            self.hide()
            self.deleteLater()

    def eventFilter(self, _area, event):        # noqa: N802 (Qt's name)
        if event.type() == QEvent.Type.Resize and self.waits:       # a page that gets filled may be laid out twice: ``go`` looks how it ends
            return False
        if event.type() == QEvent.Type.PaletteChange and self._colours == theme.PALETTE:    # Qt has only given it the ones it has already
            return False
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Hide, QEvent.Type.PaletteChange, QEvent.Type.StyleChange):
            self.end()
        return False

    def paintEvent(self, event):                # noqa: N802
        painter = QPainter(self)
        if self.before is not None:
            self._paint(painter)

    def _paint(self, painter: QPainter):
        if self._still is None:                 # the first moment: as it was
            painter.drawImage(0, 0, self.before)
            return
        if self.playing is not None:
            self.playing.take()
        painter.drawImage(0, 0, self._still[0])
        if len(self._still) > 1:
            painter.setOpacity(self._part)
            painter.drawImage(0, 0, self._still[1])
        for name in self._parts:
            painter.setClipRect(self._window(name))
            old, new = self.old.get(name), self.new.get(name)
            if new is None:
                self._draw(painter, self.before, self._seen(name, self.old), old, old, 1 - self._part / _LEAVES)
            elif name in self.new_films:
                painter.setOpacity(1)
                place, inside = self._film_at(name)
                if shiboken6.isValid(self.films[name]):
                    self.films[name].paint_at(painter, place, inside, self._window(name))
            elif old is None:
                self._draw(painter, self.after, self._seen(name, self.new), new, new.translated(0, round(motion.RISE * (1 - self._part))),
                           self._part)
            else:
                self._draw_moving(painter, name, old, new)

    def _draw_moving(self, painter: QPainter, name, old: QRect, new: QRect):
        if name in self._lower:
            self._draw_lower(painter, name, old, new)
            return
        if name in self._sized:
            self._draw_sized(painter, name, old, new)
            return
        place, fades = self._between(old, new), name in self._others
        was, now = self._seen(name, self.old), self._seen(name, self.new)
        if fades and old.size() != new.size():      # words that got longer, a list that got lower: one over the other where both are
            both = was.intersected(QRect(old.topLeft(), new.size()))
            self._draw(painter, self.before, was, old, place, 1 - self._part)
            self._draw(painter, self.before, both, old, place, 1)
            self._draw(painter, self.after, now, new, place, self._part)
            return
        if now.height() >= was.height():
            self._draw(painter, self.after, now, new, place, 1)
        else:                                       # it goes out of sight: only the old picture has all of it
            self._draw(painter, self.before, was, old, place, 1)
        if fades:
            self._draw(painter, self.before, was, old, place, 1 - self._part)

    def _draw_lower(self, painter: QPainter, name, old: QRect, new: QRect):
        """Its lower edge goes along; what it holds stays at its upper one."""
        place = self._between(old, new)
        place.setHeight(round(old.height() + (new.height() - old.height()) * self._part))
        if name in self._middles:
            painter.setOpacity(1)
            self._middles[name].paint(painter, QRectF(place), self._part)
            return
        looks = [(self.before, old, 1 - self._part), (self.after, new, self._part)]
        looks.sort(key=lambda look: -look[1].height())          # the higher one is there all the way, the other one over it
        window = painter.clipBoundingRect().toRect()
        for (image, there, _), opacity in zip(looks, (1, looks[1][2])):
            edge = QRect(there.x(), there.bottom() + 1 - _EDGE, there.width(), _EDGE)
            painter.setClipRect(QRect(place.topLeft(), QSize(place.width(), place.height() - _EDGE)).intersected(window))
            self._draw(painter, image, there.adjusted(0, 0, 0, -_EDGE), there, place, opacity)
            painter.setClipRect(window)
            self._draw(painter, image, edge, edge, QRect(QPoint(place.x(), place.bottom() + 1 - _EDGE), edge.size()), opacity)

    def _draw_sized(self, painter: QPainter, name, old: QRect, new: QRect):
        """It grows or shrinks to its new place; words in its middle keep their size."""
        place, ratio = between(QRectF(old), QRectF(new), self._part), self.after.devicePixelRatio()
        painter.setOpacity(1)
        if name in self._middles:
            self._middles[name].paint(painter, place, self._part)
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        for image, there, opacity in ((self.before, old, 1), (self.after, new, self._part)):
            painter.setOpacity(opacity)
            painter.drawImage(place, image, QRectF(there.x() * ratio, there.y() * ratio, there.width() * ratio, there.height() * ratio))
        painter.restore()

    @staticmethod
    def _draw(painter: QPainter, image: QImage, seen: QRect, there: QRect, place: QRect, opacity: float):
        """What of the part at ``there`` is ``seen`` in this picture, with the part at ``place`` now."""
        if opacity <= 0:
            return
        painter.setOpacity(opacity)
        ratio = image.devicePixelRatio()
        inside = seen.intersected(QRect(QPoint(0, 0), image.size() / ratio))
        if inside.isEmpty():
            return
        to = QRectF(inside.translated(place.topLeft() - there.topLeft()))
        painter.drawImage(to, image, QRectF(inside.x() * ratio, inside.y() * ratio, inside.width() * ratio, inside.height() * ratio))


# ----- one small thing that comes or goes -----

class _Ghost(QWidget):
    """The picture of something that is gone already, fading where it was."""

    def __init__(self, parent: QWidget | None, image: QImage, place: QRect, kind=Qt.WindowType.Widget):
        super().__init__(parent, kind)
        self.image, self.opacity = image, 1.0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        self.setGeometry(place)
        self.show()
        self.raise_()

    def fade(self, opacity: float):
        self.opacity = opacity
        self.update()

    def paintEvent(self, _event):       # noqa: N802
        painter = QPainter(self)
        painter.setOpacity(self.opacity)
        painter.drawImage(0, 0, self.image)


def close_softly(window: QWidget):
    """For the closeEvent of a small window: it is gone at once, and its picture fades where it was."""
    if not motion.enabled() or not window.isVisible() or window.isMinimized() or not any(
            other.isVisible() for other in QApplication.topLevelWidgets() if other is not window and isinstance(other, QMainWindow)):
        return                              # (when the app itself is closing, nothing may stay behind on the screen)
    kind = Qt.WindowType
    image = window.grab().toImage()
    ghost = _Ghost(None, image, window.geometry(), kind.Tool | kind.FramelessWindowHint | kind.WindowStaysOnTopHint
                   | kind.WindowTransparentForInput | kind.WindowDoesNotAcceptFocus | kind.NoDropShadowWindowHint)
    ghosts.append(ghost)

    def over():
        ghosts.remove(ghost)
        ghost.hide()
        ghost.deleteLater()
    motion.tween(ghost, 'ghost', window.windowOpacity(), 0.0, ghost.setWindowOpacity, duration=motion.QUICK * _LEAVES, done=over)


ghosts: list[_Ghost] = []           # nothing else holds a window without a parent


def picture_alone(widget: QWidget) -> QImage:
    """The widget without what lies under it."""
    ratio = widget.devicePixelRatioF()
    image = QImage(widget.size() * ratio, QImage.Format.Format_ARGB32_Premultiplied)
    image.setDevicePixelRatio(ratio)
    image.fill(0)
    widget.render(image, QPoint(0, 0), QRegion(widget.rect()), QWidget.RenderFlag.DrawChildren)
    return image


def show(widget: QWidget, on: bool, *, duration: float = motion.QUICK, seen: QImage | None = None):
    """``setVisible`` for a message, a result, a button: it fades in; when it goes, its picture fades where it was. Nothing happens when it
    is as wanted already, so this may be called with every update of a page. ``seen``: its ``picture_alone`` from
    before, when it looks different by now."""
    on = bool(on)
    if on is not widget.isHidden():
        return
    parent = widget.parentWidget()
    if parent is None or not parent.isVisible() or not _can_move(parent) or id(parent) in _sheets:
        if motion.stop(widget, 'fade'):
            widget.setGraphicsEffect(None)
        widget.setVisible(on)
        return
    if on:
        motion.fade_in(widget, duration=duration)
        return
    if motion.stop(widget, 'fade'):
        widget.setGraphicsEffect(None)
    ghost = _Ghost(parent, picture_alone(widget) if seen is None else seen, widget.geometry())
    widget.setVisible(False)
    motion.tween(ghost, 'ghost', 1.0, 0.0, ghost.fade, duration=duration * _LEAVES, done=ghost.deleteLater)


# ----- scrolling -----

def scroll_to(view: QAbstractScrollArea, value: int, *, duration: float = motion.NORMAL, easing=motion.FAR):
    """The list goes there instead of standing there at once. The wheel, a key or the bar take over at any moment. From far away it
    jumps close first: rows that only fly past would be painted, and their files read, for nothing."""
    bar = view.verticalScrollBar()
    value = max(bar.minimum(), min(bar.maximum(), value))
    motion.stop(bar, 'scroll')
    if value == bar.value():
        return
    if not view.isVisible():
        bar.setValue(value)
        return
    way, close = value - bar.value(), view.viewport().height()
    if abs(way) > 2 * close:
        bar.setValue(value - close if way > 0 else value + close)
    last = [bar.value()]

    def step(at):
        if bar.value() != last[0]:          # somebody else moved it: it is theirs now
            motion.stop(bar, 'scroll')
            return
        bar.setValue(round(at))
        last[0] = bar.value()
    motion.tween(bar, 'scroll', bar.value(), value, step, duration=duration, easing=easing)


def scroll_into_view(area: QScrollArea, widget: QWidget, margin: int = 0):
    """``ensureWidgetVisible``, but it goes there."""
    top = widget.mapTo(area.widget(), QPoint(0, 0)).y() - margin
    bottom = top + widget.height() + 2 * margin
    bar, high = area.verticalScrollBar(), area.viewport().height()
    if top < bar.value() or bottom - top > high:
        scroll_to(area, top)
    elif bottom > bar.value() + high:
        scroll_to(area, bottom - high)


def scroll_to_row(view: QAbstractItemView, index):
    """``scrollTo``: only as far as it takes to see the row, but it goes there."""
    place, high, at = view.visualRect(index), view.viewport().height(), view.verticalScrollBar().value()
    if place.top() < 0:
        scroll_to(view, at + place.top())
    elif place.bottom() >= high:
        scroll_to(view, at + place.bottom() + 1 - high)


def rows_in_sight(view: QAbstractItemView, name_of) -> dict:
    """The rows of a list or table that are in sight, for ``change``: {name: place in the view}. ``name_of(row)``: who it is."""
    model, port, found = view.model(), view.viewport(), {}
    index = view.indexAt(QPoint(1, 1))
    row = index.row() if index.isValid() else 0
    while row < model.rowCount():
        place = view.visualRect(model.index(row, 0))
        if place.y() >= port.height():
            break
        found[name_of(row)] = QRect(port.x(), port.y() + place.y(), port.width(), place.height())
        row += 1
    return found
