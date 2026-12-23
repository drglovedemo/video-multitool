"""The strip of the open song: its sound from start to end, and above it the pictures the part shows, each as long as it is seen."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

from core import strip, theme, words

from . import logic, texts

TOP, PICTURES, WAVE = 24, 62, 46            # px: where the pictures begin, their height, the height of the sound under them
APART = 4                                   # px between the pictures and the sound
WHOLE = PICTURES + APART + WAVE
HEIGHT = TOP + WHOLE + 8
RULER, RULER_WORDS = 14, 44
GRAB = 8                                    # px around an edge that take hold of it
BAR = 6                                     # px: the edges of the part are thick enough to be seen as handles
BETWEEN = 2                                 # px between two frames of the same picture


class SongStrip(QWidget):
    """``went(seconds, still_dragging)``: a place was clicked or dragged to. ``moved(side, seconds, still_dragging)``: the
    'start' or 'end' of the part was dragged."""
    went = Signal(float, bool)
    moved = Signal(str, float, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)
        self.setAccessibleName(texts.STRIP)
        self.setAccessibleDescription(texts.STRIP_HELP)
        self.setToolTip(texts.STRIP_HELP)
        self.song: logic.Song | None = None
        self.frames: list[QImage | None] = []       # small finished pictures, in the order they are seen
        self.shape = logic.DEFAULTS['shape']
        self.now = 0.0
        self.percent: float | None = None           # while its video is being made
        self.locked = False                         # the part cannot be changed now
        self._held: str | None = None
        self._bars: tuple = (None, [])              # (what they were made for, heights from 0 to 1)

    # ----- what it shows -----
    def set_song(self, song, frames, shape: str):
        self.song = song if song is not None and song.clip is not None else None
        self.frames, self.shape = frames, shape
        self.update()

    def set_now(self, seconds: float):
        old, self.now = self.now, seconds
        if self.song is not None and old != seconds:        # only the line moves
            for place in (old, seconds):
                self.update(QRectF(self.x_of(place) - 4, TOP - 6, 8, WHOLE + 12).toAlignedRect())

    def show_working(self, percent: float | None, locked: bool):
        if (percent, locked) != (self.percent, self.locked):
            self.percent, self.locked = percent, locked
            self.update()

    # ----- places -----
    def _inside(self) -> float:
        return max(1.0, self.width() - 2 * theme.SIDE)

    def x_of(self, seconds: float) -> float:
        return theme.SIDE + self._inside() * seconds / max(0.001, self.song.seconds)

    def seconds_at(self, x: float) -> float:
        return min(self.song.seconds, max(0.0, (x - theme.SIDE) / self._inside() * self.song.seconds))

    # ----- drawing -----
    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        colours = theme.PALETTE
        whole = QRectF(theme.SIDE, TOP + PICTURES + APART, self._inside(), WAVE)
        if self.song is None:
            painter.fillRect(whole, QColor(colours['raised']))
            return
        self._ruler(painter)
        a, b = self.x_of(self.song.start), self.x_of(self.song.end)
        self._wave(painter, whole, a, b)
        self._pictures(painter, a, b)
        frame = QColor(colours['text'])
        if self.percent is not None:            # what is not made yet is veiled, like the rows of a list
            veil = QColor(colours['veil'])
            veil.setAlphaF(0.7)
            done = a + (b - a) * self.percent / 100
            painter.fillRect(QRectF(done, TOP, b - done, WHOLE), veil)
            frame = QColor(colours['live'])
        edge, line = min(BAR, (b - a) / 3), theme.FRAME
        for x in (a - line, b + line - edge):
            painter.fillRect(QRectF(x, TOP - line, edge, WHOLE + 2 * line), frame)
        for y in (TOP - line, TOP + WHOLE):
            painter.fillRect(QRectF(a - line, y, b - a + 2 * line, line), frame)
        painter.fillRect(QRectF(self.x_of(self.now) - 1.5, TOP - 5, 3, WHOLE + 10), QColor(colours['live']))

    def _ruler(self, painter):
        colour, right = QColor(theme.PALETTE['muted']), theme.SIDE + self._inside()
        painter.setFont(theme.font(theme.TINY, mono=True))
        painter.setPen(colour)
        for second in logic.ticks(self.song.seconds, self._inside()):
            x = self.x_of(second)
            last = x + RULER_WORDS > right
            painter.fillRect(QRectF(min(x, right - 1), 0, 1, RULER), colour)
            place = QRectF(x - RULER_WORDS - 4 if last else x + 4, 0, RULER_WORDS, RULER)
            side = Qt.AlignmentFlag.AlignRight if last else Qt.AlignmentFlag.AlignLeft
            painter.drawText(place, side | Qt.AlignmentFlag.AlignVCenter, words.clock(second))

    def _heights(self) -> list[float]:
        """One bar every three pixels."""
        count = max(1, int(self._inside() // 3))
        made_for = id(self.song.peaks), count
        if self._bars[0] != made_for:
            peaks = self.song.peaks or (0.0,)
            loudest = max(peaks) or 1.0
            bars = []
            for number in range(count):
                piece = peaks[number * len(peaks) // count:max(number * len(peaks) // count + 1, (number + 1) * len(peaks) // count)]
                bars.append(sum(piece) / len(piece) / loudest)
            self._bars = made_for, bars
        return self._bars[1]

    def _wave(self, painter, place: QRectF, a: float, b: float):
        bars = self._heights()
        inside, outside = QColor(theme.PALETTE['text']), QColor(theme.PALETTE['edge'])
        each = place.width() / len(bars)
        for number, height in enumerate(bars):
            x = place.x() + number * each
            high = max(1.0, height * (place.height() - 6))
            painter.fillRect(QRectF(x, place.center().y() - high / 2, 2, high), inside if a <= x + 1 <= b else outside)

    def _pictures(self, painter, a: float, b: float):
        count = len(self.frames)
        if not count:
            painter.fillRect(QRectF(a, TOP, b - a, PICTURES), QColor(theme.PALETTE['raised']))
            return
        wide, high = logic.SHAPES[self.shape]
        each = PICTURES * wide / high
        for number, picture in enumerate(self.frames):
            left, right = a + (b - a) * number / count, a + (b - a) * (number + 1) / count
            if number:
                left += min(theme.GAP / 2, (right - left) / 4)
            if number + 1 < count:
                right -= min(theme.GAP / 2, (right - left) / 4)
            repeats = max(1, round((right - left) / (each + BETWEEN)))
            step = (right - left + BETWEEN) / repeats
            for turn in range(repeats):
                place = QRectF(left + turn * step, TOP, max(1.0, step - BETWEEN), PICTURES)
                if picture is None:
                    painter.fillRect(place, QColor(theme.PALETTE['raised']))
                else:
                    strip.draw_frame(painter, picture, place)

    # ----- the mouse -----
    def _edge_at(self, place: QPointF) -> str | None:
        if self.locked or self.song is None or not TOP - 4 <= place.y() <= TOP + WHOLE + 4:
            return None
        near = min(((abs(self.x_of(self.song.start) - place.x()), 'start'), (abs(self.x_of(self.song.end) - place.x()), 'end')))
        return near[1] if near[0] <= GRAB else None

    def mousePressEvent(self, event):       # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.song is not None:
            self._held = self._edge_at(event.position()) or 'now'
            self._drag(event.position().x(), True)

    def mouseMoveEvent(self, event):        # noqa: N802
        if self._held is not None:
            self._drag(event.position().x(), True)
            return
        self.setCursor(Qt.CursorShape.SizeHorCursor if self._edge_at(event.position()) else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event):     # noqa: N802
        if self._held is not None and event.button() == Qt.MouseButton.LeftButton:
            self._drag(event.position().x(), False)
            self._held = None

    def _drag(self, x: float, dragging: bool):
        if self.song is None:
            return
        if self._held == 'now':
            self.went.emit(self.seconds_at(x), dragging)
        else:
            self.moved.emit(self._held, self.seconds_at(x), dragging)
