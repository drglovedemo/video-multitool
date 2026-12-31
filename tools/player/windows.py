"""The player's two other windows: the full screen, and a small one that stays on top of everything."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter
from PySide6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout, QWidget

from core import motion, moves, theme
from core.shortlabel import ShortLabel
from core.volume import Volume
from core.widgets import button, key_button

from . import keys, texts
from .parts import FAST_PICTURE, Clock, Keys, Screen, SeekStrip, Sign, Speed, Tracks
from .session import Session

NAME_FROM = 1100                # px: a narrower full screen has no room for the file's name
HIDES_AFTER = 2500              # ms without the mouse, while it plays
SMALLEST, USUAL = QSize(240, 135), QSize(480, 270)
EDGE = 8                        # px at a side that change the small window's size


class _Bar(QWidget):
    """The controls over the picture's lower end."""

    def __init__(self, parent):
        super().__init__(parent)
        if FAST_PICTURE:                        # the graphics card's picture is a window of its own: only another lies over it
            self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)

    def paintEvent(self, _event):       # noqa: N802
        QPainter(self).fillRect(self.rect(), QColor(theme.PALETTE['raised']))


class _View(QWidget):
    """A window with the picture and a bar over it that comes and goes. ``left``: it was closed, in whatever way."""
    left = Signal()
    leaving = Signal()          # it is about to go, and still there
    dropped = Signal(list)      # files

    def __init__(self, session: Session, screen: Screen, flags=Qt.WindowType.Window):
        super().__init__(None, flags)
        self.session, self.screen_ = session, screen
        self.setWindowTitle(texts.TITLE)
        self.setWindowIcon(theme.app_icon())
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)         # not the first button: the keys steer the player
        screen.setParent(self)
        self.bar = _Bar(self)
        self.sign = Sign(session, self)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        screen.setMouseTracking(True)
        self._hides = QTimer(self, singleShot=True, interval=HIDES_AFTER, timeout=self._hide_bar)
        self._over = False
        self._bar_wanted, self._part = False, 0.0       # whether the bar is there or coming, and how much of it is in sight
        self.bar.hide()
        session.changed.connect(self._changed)

    def dragEnterEvent(self, event):    # noqa: N802
        if any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):         # noqa: N802
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            event.acceptProposedAction()
            self.dropped.emit(paths)

    def resizeEvent(self, event):       # noqa: N802
        super().resizeEvent(event)
        self.screen_.setGeometry(self.rect())
        self.bar.resize(self.width(), self.bar.sizeHint().height())
        self._place_bar(self._part)

    def paintEvent(self, _event):       # noqa: N802
        QPainter(self).fillRect(self.rect(), QColor(theme.PALETTE['stage']))

    def showEvent(self, event):         # noqa: N802
        super().showEvent(event)
        self.setFocus()

    def _place_bar(self, part: float):
        """So much of the bar is in sight, from below; subtitles go up with it."""
        self._part, high = part, round(self.bar.height() * part)
        self.bar.move(0, self.height() - high)
        if high != self.screen_.covered:
            self.screen_.covered = high
            if self.screen_.player.subtitle:            # nothing else in the picture depends on it
                self.screen_.update()

    def _slide_bar(self, wanted: bool):
        if wanted is self._bar_wanted:
            return
        self._bar_wanted = wanted
        if wanted:
            self.bar.show()
            self.bar.raise_()
        motion.tween(self.bar, 'slides', self._part, float(wanted), self._place_bar, duration=motion.QUICK,
                     done=None if wanted else self.bar.hide)

    def show_bar(self):
        self._slide_bar(True)
        self.unsetCursor()
        self._hides.start()

    def focusNextPrevChild(self, forward):      # noqa: N802
        self.show_bar()                         # Tab goes to its controls, which cannot be reached while it is hidden
        return super().focusNextPrevChild(forward)

    def _hide_bar(self):
        if not self.session.playing or self.bar.underMouse() or QApplication.activePopupWidget() is not None:
            self._hides.start()                 # not now: ask again later
            return
        focused = self.focusWidget()
        if focused is not None and self.bar.isAncestorOf(focused):
            self.setFocus()                     # else Qt looks for the next control while the bar goes, and that shows it again
        self._slide_bar(False)
        self.setCursor(Qt.CursorShape.BlankCursor)

    def _changed(self):
        if self.isVisible() and not self.session.playing:
            self.show_bar()

    def closeEvent(self, event):        # noqa: N802
        if self.isVisible():
            self.leaving.emit()
        self._hides.stop()
        super().closeEvent(event)
        self.left.emit()


class BigView(_View):
    """The whole screen. Esc, F or a double click leave it."""

    def __init__(self, session: Session):
        super().__init__(session, Screen(session, backdrop='stage'))
        self.screen_.double_clicked.connect(self.close)
        self.screen_.installEventFilter(self)
        self.name = ShortLabel('name')
        self.clock = Clock(session)
        self.leave = button(texts.LEAVE_FULL_SCREEN, self.close, 'line', texts.LEAVE_TIP)
        self.leave.setAccessibleName(texts.LEAVE_TIP)
        self.line = line = QHBoxLayout()
        line.addWidget(Keys(session))
        line.addWidget(self.clock)
        line.addWidget(self.name, 1)
        for part in (Volume(session.listening), Speed(session), Tracks(session, 'audio'), Tracks(session, 'subtitles'), self.leave):
            line.addWidget(part)
        layout = QVBoxLayout(self.bar)
        layout.setContentsMargins(theme.SIDE, 8, theme.SIDE, 12)
        layout.setSpacing(6)
        layout.addWidget(SeekStrip(session, frames=False, margin=0))
        layout.addLayout(line)
        keys.add(self, session, leave=self.close, keys_of=keys.FULL)
        session.changed.connect(self._say_name)
        self._say_name()

    def _say_name(self):
        self.name.setText(self.session.current.whole_name if self.session.current and self.width() >= NAME_FROM else '')

    def resizeEvent(self, event):       # noqa: N802
        self.line.setSpacing(16 if self.width() >= NAME_FROM else 6)
        super().resizeEvent(event)
        self._say_name()

    def open_on(self, screen, place: QRect | None = None):
        """Fill this screen. ``place``: where it seems to come from, for a system that makes the movement itself."""
        if screen is not None:
            self.setScreen(screen)
            self.setGeometry(place or screen.geometry())
        self.showFullScreen()
        self.activateWindow()

    def eventFilter(self, _screen, event):      # noqa: N802
        if event.type() == event.Type.MouseMove:
            self.show_bar()
        return False


class _MovingScreen(Screen):
    """The small window's picture: dragging it moves the window, dragging near a side changes its size."""

    def _sides(self, spot: QPoint) -> Qt.Edge:
        sides = Qt.Edge(0)
        for side, near in ((Qt.Edge.LeftEdge, spot.x() < EDGE), (Qt.Edge.RightEdge, spot.x() >= self.width() - EDGE),
                           (Qt.Edge.TopEdge, spot.y() < EDGE), (Qt.Edge.BottomEdge, spot.y() >= self.height() - EDGE)):
            if near:
                sides |= side
        return sides

    def mousePressEvent(self, event):       # noqa: N802
        self._from = event.position().toPoint()
        sides = self._sides(self._from)
        if sides and event.button() == Qt.MouseButton.LeftButton and self.window().windowHandle() is not None:
            self.window().windowHandle().startSystemResize(sides)
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):        # noqa: N802
        spot = event.position().toPoint()
        if not event.buttons():
            sides = self._sides(spot)
            across, up = Qt.Edge.LeftEdge | Qt.Edge.RightEdge, Qt.Edge.TopEdge | Qt.Edge.BottomEdge
            self.setCursor(
                Qt.CursorShape.ArrowCursor if not sides else
                Qt.CursorShape.SizeHorCursor if not sides & up else Qt.CursorShape.SizeVerCursor if not sides & across else
                Qt.CursorShape.SizeFDiagCursor if sides in (Qt.Edge.LeftEdge | Qt.Edge.TopEdge, Qt.Edge.RightEdge | Qt.Edge.BottomEdge)
                else Qt.CursorShape.SizeBDiagCursor)
        elif self._pressed and (spot - self._from).manhattanLength() >= QApplication.startDragDistance():
            self._pressed = False                   # it was no click
            self.window().windowHandle().startSystemMove()


class SmallWindow(_View):
    """On top of the other windows, without a frame. ``back``: the page is wanted again. ``placed``: where it stands now."""
    back = Signal()
    placed = Signal(list)

    def __init__(self, session: Session, place):
        super().__init__(session, _MovingScreen(session, backdrop='stage'),
                         Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)        # also while another app is used
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        self.setMinimumSize(SMALLEST)
        self.screen_.double_clicked.connect(self.back)
        line = QHBoxLayout()
        line.setSpacing(4)
        line.addWidget(Keys(session))
        line.addStretch(1)
        self.to_app = key_button('open_window', texts.BACK_TO_APP, self.back.emit)
        self.shut = key_button('close', texts.CLOSE, self.close)
        line.addWidget(self.to_app)
        line.addWidget(self.shut)
        layout = QVBoxLayout(self.bar)
        layout.setContentsMargins(8, 2, 8, 4)
        layout.setSpacing(0)
        layout.addWidget(SeekStrip(session, frames=False, margin=2))
        layout.addLayout(line)
        keys.add(self, session, leave=self.close, keys_of=keys.SMALL)
        self._clip = None
        self.setGeometry(fitting(place, [screen.availableGeometry() for screen in QGuiApplication.screens()]))
        self._placing = QTimer(self, singleShot=True, interval=500, timeout=self._say_place)
        self._shape()
        session.changed.connect(self._shape)
        self.leaving.connect(lambda: moves.close_softly(self))

    def appear(self):
        self.setWindowOpacity(0.0 if motion.enabled() else 1.0)
        self.show()
        motion.tween(self, 'appears', 0.0, 1.0, self.setWindowOpacity, duration=motion.QUICK)

    def _shape(self):
        """As wide as before, as high as the video needs."""
        clip = self.session.clip
        if clip is None or clip is self._clip or clip.video is None:
            return
        self._clip = clip
        shape = clip.video.width / clip.video.height
        area = self.screen().availableGeometry() if self.screen() else QRect(0, 0, 1280, 720)
        wide = max(SMALLEST.width(), min(self.width(), round(area.height() * 0.8 * shape)))
        self.resize(wide, max(SMALLEST.height(), round(wide / shape)))

    def _say_place(self):
        self.placed.emit([self.x(), self.y(), self.width(), self.height()])

    def moveEvent(self, event):         # noqa: N802
        super().moveEvent(event)
        self._placing.start()

    def resizeEvent(self, event):       # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, '_placing'):
            self._placing.start()

    def enterEvent(self, event):        # noqa: N802
        super().enterEvent(event)
        self.show_bar()
        self._hides.stop()                      # it stays while the mouse is there

    def leaveEvent(self, event):        # noqa: N802
        super().leaveEvent(event)
        self._hides.setInterval(400)
        self._hides.start()

    def closeEvent(self, event):        # noqa: N802
        self._placing.stop()
        self._say_place()
        super().closeEvent(event)


def fitting(place, areas: list[QRect]) -> QRect:
    """Where the small window goes: its last place if that is still on a screen, else the lower right corner."""
    if isinstance(place, list) and len(place) == 4 and all(type(value) is int for value in place):
        wanted = QRect(*place)
        if wanted.width() >= SMALLEST.width() and wanted.height() >= SMALLEST.height() and any(area.contains(wanted) for area in areas):
            return wanted
    area = areas[0] if areas else QRect(0, 0, 1280, 720)
    corner = area.bottomRight() - QPoint(USUAL.width() + theme.SIDE, USUAL.height() + theme.SIDE)
    return QRect(corner, USUAL)
