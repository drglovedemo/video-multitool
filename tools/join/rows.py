"""The clips of Join: one row for each, a line of words above its own frames. A row is dragged to its place, or moved with its arrows."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QToolTip, QVBoxLayout, QWidget

from core import icons, strip, theme, words
from core.widgets import button, chevron_icon, label, set_icon, set_role

from . import texts

CAPTION = 26
BELOW = 14              # px between two clips
NUMBER = 30             # px: "200"
_EDGE, _SPEED = 40, 12  # px from the list's edge where a dragged row makes it scroll, and how far each time


class ShortLabel(QLabel):
    """Words that give way when the room ends, whole in the tooltip. Only what is painted is shortened."""

    def __init__(self, role: str | None = None, where=Qt.TextElideMode.ElideMiddle):
        super().__init__()
        self.where = where
        set_role(self, role)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.setTextFormat(Qt.TextFormat.PlainText)

    def set_words(self, text: str):
        self.setText(' '.join(text.split()))
        self.setAccessibleName(self.text())

    def shown_text(self) -> str:
        return self.fontMetrics().elidedText(self.text(), self.where, self.contentsRect().width())

    def is_cut(self) -> bool:
        return self.shown_text() != self.text()

    def sizeHint(self):         # noqa: N802 (Qt's name)
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 4, super().sizeHint().height())

    def minimumSizeHint(self):  # noqa: N802
        return QSize(40, super().minimumSizeHint().height())

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            if self.is_cut():
                QToolTip.showText(event.globalPos(), self.text(), self)
            return True
        return super().event(event)

    def paintEvent(self, _event):       # noqa: N802
        painter = QPainter(self)
        self.style().drawItemText(painter, self.contentsRect(), int(self.alignment()), self.palette(), self.isEnabled(),
                                  self.shown_text(), self.foregroundRole())
        painter.end()


class StripView(QWidget):
    """The row of frames of one clip."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.frames, self.upright = None, False
        self.done, self.state = 0.0, 'waiting'
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._size()

    def set_clip(self, clip):
        self.release()
        self.upright = clip.video.upright
        self.frames = strip.Frames.of(clip)
        self.frames.ready.connect(self.update)
        self._size()
        self.update()

    def release(self):
        if self.frames is not None:
            self.frames.ready.disconnect(self.update)
            self.frames.drop()
            self.frames = None

    def set_done(self, done: float, state: str):
        if (done, state) != (self.done, self.state):
            self.done, self.state = done, state
            self.update()

    def _size(self):
        _, _, high = strip.layout(max(self.width(), 300) - 2 * theme.SIDE, self.upright)
        self.setFixedHeight(round(high) + 2 * theme.FRAME)

    def resizeEvent(self, event):       # noqa: N802
        super().resizeEvent(event)
        self._size()

    def paintEvent(self, _event):       # noqa: N802
        place = QRectF(self.rect()).adjusted(theme.SIDE, theme.FRAME, -theme.SIDE, -theme.FRAME)
        painter = QPainter(self)
        if self.frames is not None:
            strip.paint(painter, place, self.frames, done=self.done, state=self.state)
            return
        count, wide, high = strip.layout(place.width(), False)          # not read yet, or it cannot be
        for number in range(count):
            painter.fillRect(QRectF(place.x() + number * (wide + theme.GAP), place.y(), wide, high), QColor(theme.PALETTE['raised']))


class Row(QWidget):
    """``moved(row, way)``: an arrow was pressed; ``off``: take it off the list."""
    moved = Signal(object, int)
    off = Signal(object)

    def __init__(self, path: Path, parent=None):
        super().__init__(parent)
        self.path, self.look, self.error = Path(path), None, None
        self.number, self.change = 1, ''
        self.place = label('', 'data')
        self.place.setFixedWidth(NUMBER)
        self.sign = QLabel()
        self.sign.setFixedWidth(21)
        self.name = ShortLabel()
        self.name.setProperty('kind', 'row')
        self.name.set_words(self.path.name)
        self.problem = ShortLabel('warning', Qt.TextElideMode.ElideRight)
        self.changes = ShortLabel('dim', Qt.TextElideMode.ElideRight)
        self.facts = label('', 'data')
        self.up = button('', lambda: self.moved.emit(self, -1), 'icon', tip=texts.EARLIER)
        self.down = button('', lambda: self.moved.emit(self, 1), 'icon', tip=texts.LATER)
        self.cross = button('', lambda: self.off.emit(self), 'icon', tip=texts.TAKE_OFF)
        set_icon(self.cross, 'close', 13)
        for key in (self.up, self.down, self.cross):
            key.setProperty('low', True)
        self.caption = QWidget()
        self.caption.setFixedHeight(CAPTION)
        line = QHBoxLayout(self.caption)
        line.setContentsMargins(theme.SIDE, 0, theme.SIDE - 8, 4)
        line.setSpacing(0)
        line.addWidget(self.place)
        line.addWidget(self.sign)
        line.addWidget(self.name, 1)
        line.addSpacing(18)
        for widget, space in ((self.problem, 12), (self.changes, 18), (self.facts, 10), (self.up, 0), (self.down, 0), (self.cross, 0)):
            line.addWidget(widget)
            line.addSpacing(space)
        self.strip = StripView()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, BELOW - 2 * theme.FRAME)
        layout.setSpacing(0)
        layout.addWidget(self.caption)
        layout.addWidget(self.strip)
        theme.bind(self, self.show_state)

    @property
    def ready(self) -> bool:
        return self.look is not None

    def set_look(self, look):
        self.look, self.error = look, None
        self.strip.set_clip(look.clip)
        self.strip.set_done(0.0, 'waiting')
        self.show_state()

    def fail(self, error, reached: float = 0.0):
        self.error = error
        self.strip.set_done(reached, 'failed')
        self.show_state()

    def forget_error(self):
        """The list is tried again. A file that could not be read stays marked."""
        if self.ready and self.error is not None:
            self.error = None
            self.show_state()

    def set_place(self, number: int, count: int, change: str, working: bool):
        self.number, self.change = number, change
        self.up.setEnabled(number > 1)
        self.down.setEnabled(number < count)
        for key in (self.up, self.down, self.cross):
            key.setVisible(not working)
        self.setCursor(Qt.CursorShape.OpenHandCursor if count > 1 and not working else Qt.CursorShape.ArrowCursor)
        self.show_state()

    def show_state(self):
        colours, failed = theme.PALETTE, self.error is not None
        self.up.setIcon(_arrow(-90))
        self.down.setIcon(_arrow(90))
        self.place.setText(str(self.number))
        self.sign.setVisible(failed)
        if failed:
            self.sign.setPixmap(icons.line_icon('warning', colours['warning'], 16))
        self.problem.setVisible(failed)
        self.problem.set_words(str(self.error or ''))
        self.changes.setVisible(bool(self.change) and not failed)
        self.changes.set_words(self.change)
        self.facts.setVisible(self.ready or not failed)
        self.facts.setText(self._facts())
        set_role(self.name, None if self.ready else 'dim')
        state = texts.FAILED if failed else texts.READY if self.ready else texts.READING
        self.setAccessibleName(texts.ROW_NAME.format(number=self.number, name=self.path.name, state=state))

    def _facts(self) -> str:
        if not self.ready:
            return texts.READING
        video = self.look.clip.video
        return f'{video.width}×{video.height}  {words.clock(self.look.seconds)}'

    def release(self):
        self.strip.release()


def _arrow(angle: float) -> QIcon:
    icon = QIcon(chevron_icon(angle, theme.PALETTE['text'], 14))
    icon.addPixmap(chevron_icon(angle, theme.PALETTE['muted'], 14).pixmap(14, 14), QIcon.Mode.Disabled)
    return icon


class Rows(QScrollArea):
    """All rows. While one is dragged, the others make room at once, so what is seen is the order. ``order_changed``: it ended there."""
    order_changed = Signal()
    menu_wanted = Signal(object, object)            # row, place on the screen
    off = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inside = QWidget()
        self.column = QVBoxLayout(inside)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(0)
        self.column.addStretch(1)
        self.setWidget(inside)
        self.rows: list[Row] = []
        self.fixed = False                      # while the clips are being joined
        self._held: Row | None = None
        self._from = None                       # where the button went down, until it is a drag
        self._spot = None
        self._dragging = self._changed = False
        self._scroller = QTimer(self)
        self._scroller.setInterval(16)
        self._scroller.timeout.connect(self._scroll_on)

    def add(self, path, at: int | None = None) -> Row:
        row = Row(path)
        row.moved.connect(self._step)
        row.off.connect(self.off)
        row.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        row.customContextMenuRequested.connect(lambda spot, row=row: self.menu_wanted.emit(row, row.mapToGlobal(spot)))
        row.installEventFilter(self)
        at = len(self.rows) if at is None else at
        self.rows.insert(at, row)
        self.column.insertWidget(at, row)
        return row

    def take(self, row: Row):
        if row is self._held:
            self._let_go()
        self.rows.remove(row)
        row.release()
        self.column.removeWidget(row)
        row.hide()
        row.deleteLater()

    def move(self, row: Row, to: int) -> bool:
        to = min(max(to, 0), len(self.rows) - 1)
        if self.rows.index(row) == to:
            return False
        self.rows.remove(row)
        self.rows.insert(to, row)
        self.column.removeWidget(row)
        self.column.insertWidget(to, row)
        self.column.activate()
        return True

    def _step(self, row: Row, way: int):
        if not self.fixed and self.move(row, self.rows.index(row) + way):
            self.order_changed.emit()
            arrow = row.up if way < 0 else row.down         # the same arrow again, or at the end the other one
            (arrow if arrow.isEnabled() else row.down if way < 0 else row.up).setFocus()
            QTimer.singleShot(0, self, lambda: row in self.rows and self.ensureWidgetVisible(row, 0, 10))

    # ----- dragging -----
    def eventFilter(self, row, event):          # noqa: N802
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton and not self.fixed and len(self.rows) > 1:
            self._held, self._from = row, event.globalPosition()
            return True
        if kind == QEvent.Type.MouseMove and row is self._held:
            if not self._dragging and (event.globalPosition() - self._from).manhattanLength() >= QApplication.startDragDistance():
                self._dragging = True
                row.setCursor(Qt.CursorShape.ClosedHandCursor)
                self._scroller.start()
            if self._dragging:
                self._drag_to(event.globalPosition())
            return True
        if kind == QEvent.Type.MouseButtonRelease and row is self._held:
            self._let_go()
            return True
        return super().eventFilter(row, event)

    def _drag_to(self, spot):
        self._spot = spot
        y = self.widget().mapFromGlobal(spot.toPoint()).y()
        others = [row for row in self.rows if row is not self._held]
        here = self.rows.index(self._held)
        to = here
        while to > 0 and y < others[to - 1].geometry().center().y():
            to -= 1
        while to < len(others) and y > others[to].geometry().center().y():
            to += 1
        self._changed = self.move(self._held, to) or self._changed

    def _scroll_on(self):
        y = self.viewport().mapFromGlobal(self._spot.toPoint()).y()
        way = -1 if y < _EDGE else 1 if y > self.viewport().height() - _EDGE else 0
        bar = self.verticalScrollBar()
        if way and bar.value() != (bar.minimum() if way < 0 else bar.maximum()):
            bar.setValue(bar.value() + way * _SPEED)
            self._drag_to(self._spot)

    def _let_go(self):
        self._scroller.stop()
        self._held.setCursor(Qt.CursorShape.OpenHandCursor)
        self._held, self._dragging = None, False
        if self._changed:
            self._changed = False
            self.order_changed.emit()
