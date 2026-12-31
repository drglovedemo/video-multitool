"""The whole video from left to right. The part that is used stands in colour with a frame round it, the rest is grey;
small lines under it show where still pictures will be taken; the line with a head is where the video is."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QApplication, QSizePolicy, QToolTip, QWidget

from core import strip, theme, words
from core.timefield import TimeMark

from . import texts

HEIGHT = 130
RULER, RULER_WORDS = 14, 44
TOP, TALL = 20, 72                      # px: where the frames begin, and their height
LABELS = TOP + TALL + 12
SPACE = 14                              # px between the times and the length
GRAB = 6                                # px around an edge that take hold of it
BETWEEN = 2                             # px between two frames
MOST_MARKS = 200                        # more marks than this would be one solid line
_STEPS = (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200)


def ticks(length: float, width: float, room: float = 72) -> list[int]:
    """The seconds the ruler names: round numbers, at least ``room`` px apart."""
    if length <= 0 or width <= 0:
        return [0]
    step = next((step for step in _STEPS if step / length * width >= room), _STEPS[-1])
    return list(range(0, int(length) + 1, step))


class PartStrip(QWidget):
    """``went(seconds, still_dragging)``: a place was clicked or dragged to. ``moved(side, seconds, still_dragging)``: the
    'start' or 'end' of the part was dragged. ``typed(side, seconds)``: the same, typed as a time."""
    went = Signal(float, bool)
    moved = Signal(str, float, bool)
    typed = Signal(str, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)
        self.setAccessibleName(texts.STRIP)
        self.setAccessibleDescription(texts.STRIP_HELP)
        self.clip = self.frames = None
        self.part = None
        self.marks: list[float] = []            # where pictures will be taken
        self.length, self.now = 1.0, 0.0
        self.working: float | None = None       # percent while something is made
        self._held = None                       # what the mouse has: 'now', 'start' or 'end'
        self._near, self._from = None, 0.0      # the edge that was pressed, until it is pulled, and where the press was
        self.locked = False                     # nothing is moved while a job runs
        self.check = lambda _side, _seconds: ''     # why a typed time cannot be, or '' (the page knows)
        self.times = {}                         # 'start' and 'end': the part's times, to type another one
        for side, name in (('start', texts.PART_START), ('end', texts.PART_END)):
            self.times[side] = mark = TimeMark(name, self)
            mark.check = lambda seconds, side=side: self.check(side, seconds)
            mark.typed.connect(lambda seconds, side=side: self.typed.emit(side, seconds))
            mark.hide()

    def set_clip(self, clip, length: float):
        self.release()
        self.clip, self.length = clip, length
        self.frames = strip.Frames.of(clip)
        self.frames.ready.connect(self.update)
        self.now, self.working, self.part, self.marks = 0.0, None, None, []
        for mark in self.times.values():
            mark.close_field()
        self.update()

    def release(self):
        if self.frames is not None:
            self.frames.ready.disconnect(self.update)
            self.frames.drop()
            self.frames = None

    def show_part(self, part, marks=()):
        self.part, self.marks = part, list(marks)
        self._place_times()
        self.update()

    def set_now(self, seconds: float):
        if seconds != self.now:
            old, self.now = self.now, seconds
            for place in (old, seconds):            # only the line moves: no need to draw the pictures again
                self.update(QRectF(self.x_of(place) - 4, TOP - 6, 8, TALL + 12).toAlignedRect())

    def show_working(self, percent: float | None):
        self.working, self.locked = percent, percent is not None
        for mark in self.times.values():
            mark.setEnabled(not self.locked)
        self.update()

    # ----- places -----
    def _inside(self) -> float:
        return max(1.0, self.width() - 2 * theme.SIDE)

    def x_of(self, seconds: float) -> float:
        return theme.SIDE + self._inside() * seconds / self.length

    def seconds_at(self, x: float) -> float:
        return min(self.length, max(0.0, (x - theme.SIDE) / self._inside() * self.length))

    def _count(self) -> int:
        shape = self.clip.video.width / self.clip.video.height
        return max(1, min(60, round(self._inside() / (TALL * shape))))

    # ----- drawing -----
    def paintEvent(self, event):            # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        colours = theme.PALETTE
        if self.clip is None or self.frames is None or self.part is None:
            return
        self._ruler(painter, colours)
        self.frames.want(self._count(), self.clip.video.upright)
        part = self.part
        apart = BETWEEN / self._inside() * self.length
        self._pieces(painter, 0.0, part.start - apart, True)
        self._pieces(painter, part.end + apart, self.length, True)
        if self.working is None:
            self._pieces(painter, part.start, part.end, False)
        else:                               # being made: it fills up like the rows of a list
            middle = part.start + part.seconds * self.working / 100
            self._pieces(painter, middle, part.end, True)
            self._pieces(painter, part.start, middle, False)
        a, b = self.x_of(part.start), self.x_of(part.end)
        pen = QPen(QColor(colours['live' if self.working is not None else 'text']), theme.FRAME)
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(a - 1, TOP - 1, max(2.0, b - a + 2), TALL + 2))
        for at in self.marks[:MOST_MARKS]:
            painter.fillRect(QRectF(min(self.x_of(at), theme.SIDE + self._inside() - 2), TOP + TALL + 4, 2, 6),
                             QColor(colours['text']))
        self._label(painter, colours)
        now = self.x_of(self.now)
        strip.playhead(painter, now, TOP - 5, TALL + 10)

    def _ruler(self, painter, colours):
        painter.setFont(theme.font(theme.TINY, mono=True))
        painter.setPen(QColor(colours['muted']))
        right = theme.SIDE + self._inside()
        for second in ticks(self.length, self._inside()):
            x = self.x_of(second)
            last = x + RULER_WORDS > right
            painter.fillRect(QRectF(min(x, right - 1), 0, 1, RULER), QColor(colours['muted']))
            place = QRectF(x - RULER_WORDS - 4 if last else x + 4, 0, RULER_WORDS if last else RULER_WORDS + 12, RULER)
            side = Qt.AlignmentFlag.AlignRight if last else Qt.AlignmentFlag.AlignLeft
            painter.drawText(place, side | Qt.AlignmentFlag.AlignVCenter, words.clock(second))

    def _label(self, painter, colours):
        """What stands between and after the two times: "0:02.00 to 0:07.00  ·  5.0 s"."""
        for font, said, x in self._words():
            painter.setFont(font)
            painter.setPen(QColor(colours['text']))
            painter.drawText(QRectF(x, LABELS, 200, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, said)

    def _words(self) -> list[tuple]:
        """(font, words, x)"""
        start, end = self.times['start'].geometry(), self.times['end'].geometry()
        return [(theme.font(theme.BODY), texts.TO, start.x() + start.width() + 6),
                (theme.font(theme.SMALL, mono=True), self._seconds(), end.x() + end.width() + SPACE)]

    def _seconds(self) -> str:
        return '·  ' + texts.SECONDS.format(seconds=f'{self.part.seconds:.1f}')

    def _place_times(self):
        """Under the part, all of it kept inside the page."""
        if self.part is None:
            for mark in self.times.values():
                mark.hide()
            return
        start, end = self.times['start'], self.times['end']
        start.set_seconds(self.part.start, self.length)
        end.set_seconds(self.part.end, self.length)
        to = QFontMetrics(theme.font(theme.BODY)).horizontalAdvance(texts.TO) + 12
        after = SPACE + QFontMetrics(theme.font(theme.SMALL, mono=True)).horizontalAdvance(self._seconds()) + 4
        wide = start.width() + to + end.width() + after
        x = round(min(max(self.x_of(self.part.start), theme.SIDE), theme.SIDE + self._inside() - wide)) - 1
        start.move(x, LABELS)
        end.move(x + start.width() + to, LABELS)
        start.show()
        end.show()

    def resizeEvent(self, event):           # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self._place_times()

    def _pieces(self, painter, start: float, end: float, grey: bool):
        """The frames between two moments. They stand where the whole row would have them, so nothing jumps."""
        if end <= start:
            return
        window = QRectF(self.x_of(start), TOP, self.x_of(end) - self.x_of(start), TALL)
        count = self._count()
        each = self._inside() / count
        painter.save()
        painter.setClipRect(window, Qt.ClipOperation.IntersectClip)
        for number in range(int((window.left() - theme.SIDE) / each), min(count, int((window.right() - theme.SIDE) / each) + 1)):
            place = QRectF(theme.SIDE + number * each, TOP, each - BETWEEN, TALL)
            strip.draw_shown(painter, place, self.frames.look((number + 0.5) / count), grey)
        if grey:
            veil = QColor(theme.PALETTE['veil'])
            veil.setAlphaF(theme.VEIL)
            painter.fillRect(window, veil)
        painter.restore()

    # ----- the mouse -----
    def _edge_at(self, place: QPointF):
        if self.locked or self.part is None or not TOP - 4 <= place.y() <= TOP + TALL + 4:
            return None
        near = [(abs(self.x_of(getattr(self.part, side)) - place.x()), side) for side in ('start', 'end')]
        near = [found for found in near if found[0] <= GRAB]
        return min(near)[1] if near else None

    def mousePressEvent(self, event):       # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.clip is not None and event.position().y() < LABELS:
            self._held, self._near, self._from = 'now', self._edge_at(event.position()), event.position().x()
            self._drag(event.position().x(), True)

    def mouseMoveEvent(self, event):        # noqa: N802
        if self._held is not None:
            self._drag(event.position().x(), True)
            return
        over = self.clip is not None and self._edge_at(event.position())
        self.setCursor(Qt.CursorShape.SizeHorCursor if over else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event):     # noqa: N802
        if self._held is not None and event.button() == Qt.MouseButton.LeftButton:
            self._drag(event.position().x(), False)
            self._held = None

    def _drag(self, x: float, dragging: bool):
        if self._near and abs(x - self._from) >= QApplication.startDragDistance():      # a pull, no click: it takes the edge along
            self._held, self._near = self._near, None
        seconds = self.seconds_at(x)
        if self._held == 'now':
            self.went.emit(seconds, dragging)
        else:
            self.moved.emit(self._held, seconds, dragging)

    def event(self, event):
        if event.type() == event.Type.ToolTip and self.part is not None:
            if self.part.start <= self.seconds_at(event.pos().x()) <= self.part.end:
                QToolTip.showText(event.globalPos(), texts.PART_TIP.format(
                    start=words.clock(self.part.start, 2), end=words.clock(self.part.end, 2),
                    length=texts.SECONDS.format(seconds=f'{self.part.seconds:.1f}')), self)
            else:
                QToolTip.hideText()
            return True
        return super().event(event)
