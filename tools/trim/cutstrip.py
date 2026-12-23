"""The strip of Trim: the whole video from left to right. What is kept stands tall and in colour, the rest is a low grey row;
amber is what a lossless cut takes along before the mark; the red line is where the video is."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from core import strip, theme, words
from core.widgets import button, set_icon

from . import logic, texts

HEIGHT = 188
TOP, TALL, LOW = 22, 96, 40             # px: where the pictures begin, a kept part's height, the height of the rest
RULER, RULER_WORDS = 14, 44
LABELS = TOP + TALL + 12
LABEL_WIDTH = 176                       # px a part's words need
GRAB = 6                                # px around an edge that take hold of it
BETWEEN = 2                             # px between two frames


class CutStrip(QWidget):
    """``went(seconds, still_dragging)``: a place was clicked or dragged to. ``moved(number, side, seconds, still_dragging)``: the
    'start' or 'end' of a part was dragged. ``removed(number)``: its cross was pressed."""
    went = Signal(float, bool)
    moved = Signal(int, str, float, bool)
    removed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)
        self.setAccessibleName(texts.STRIP)
        self.setAccessibleDescription(texts.STRIP_HELP)
        self.clip = self.frames = None
        self.parts: list[logic.Part] = []
        self.starts: list[float | None] = []        # where each part really starts; None: at its mark
        self.length, self.now = 1.0, 0.0
        self.working: tuple[int, float] | None = None       # (part, percent) while it saves
        self.saved: set[int] = set()
        self._held = None                           # what the mouse has: 'now' or (number, side)
        self._crosses: list = []

    # ----- what it shows -----
    def set_clip(self, clip):
        self.release()
        self.clip, self.length = clip, clip.seconds
        self.frames = strip.Frames.of(clip)
        self.frames.ready.connect(self.update)
        self.now, self.working, self.saved = 0.0, None, set()
        self.set_parts([], [])

    def release(self):
        if self.frames is not None:
            self.frames.ready.disconnect(self.update)
            self.frames.drop()
            self.frames = None

    def set_parts(self, parts, starts):
        self.parts, self.starts = list(parts), list(starts)
        while len(self._crosses) < len(self.parts):
            number = len(self._crosses)
            cross = button('', lambda _=False, number=number: self.removed.emit(number), 'icon', texts.REMOVE_PART.format(number=number + 1))
            cross.setAccessibleName(cross.toolTip())
            set_icon(cross, 'close', 13)
            cross.setProperty('low', True)
            cross.setParent(self)
            cross.setFixedSize(22, 22)
            self._crosses.append(cross)
        self._place_crosses()
        self.update()

    def set_now(self, seconds: float):
        if seconds != self.now:
            old, self.now = self.now, seconds
            for place in (old, seconds):            # only the line moves: no need to draw the pictures again
                self.update(QRectF(self.x_of(place) - 4, TOP - 6, 8, TALL + 12).toAlignedRect())

    def show_working(self, working: tuple[int, float] | None, saved=()):
        self.working, self.saved = working, set(saved)
        for cross in self._crosses:
            cross.setEnabled(working is None)
        self.update()

    # ----- places -----
    def _inside(self) -> float:
        return max(1.0, self.width() - 2 * theme.SIDE)

    def x_of(self, seconds: float) -> float:
        return theme.SIDE + self._inside() * seconds / self.length

    def seconds_at(self, x: float) -> float:
        return min(self.length, max(0.0, (x - theme.SIDE) / self._inside() * self.length))

    def _label_places(self) -> list[tuple[float, bool]]:
        """For each part: where its words begin, and whether there is room for all of them (else only its number)."""
        places, free = [], theme.SIDE
        right = theme.SIDE + self._inside()
        for number, part in enumerate(self.parts):
            x = min(max(self.x_of(part.start), theme.SIDE), right - LABEL_WIDTH)
            following = self.x_of(self.parts[number + 1].start) if number + 1 < len(self.parts) else right + 1
            whole = x >= free and (x + LABEL_WIDTH <= following or number + 1 == len(self.parts))
            if not whole:
                x = max(self.x_of(part.start), theme.SIDE)
            places.append((x, whole))
            if whole:
                free = x + LABEL_WIDTH
        return places

    def _place_crosses(self):
        places = self._label_places()
        for number, cross in enumerate(self._crosses):
            shown = number < len(places)
            if shown:
                x, whole = places[number]
                wide, y = self.x_of(self.parts[number].end) - x, LABELS - 2
                if not whole and wide <= 34:            # no room beside the number: below it
                    x, y = x - 18, LABELS + 16
                end = max(x + wide - 18, x + 104) if whole else x + 14
                cross.move(round(min(end, self.width() - theme.SIDE - 18)), y)
                shown = whole or wide > 12              # (a narrower one goes with the Delete key)
            cross.setVisible(shown)

    def resizeEvent(self, event):           # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self._place_crosses()

    # ----- drawing -----
    def _count(self) -> int:
        """How many tall frames fit side by side."""
        shape = self.clip.video.width / self.clip.video.height
        return max(1, min(60, round(self._inside() / (TALL * shape))))

    def paintEvent(self, event):            # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        colours = theme.PALETTE
        self._ruler(painter, colours)
        if self.clip is None or self.frames is None:
            return
        self.frames.want(self._count() * 2, self.clip.video.upright)
        spot = 0.0
        apart = BETWEEN / self._inside() * self.length
        for part, start in [*zip(self.parts, self._shown_starts()), (None, None)]:      # what goes: low and grey
            until = start - apart if part else self.length
            self._pieces(painter, spot, until, TOP + (TALL - LOW) / 2, LOW, True)
            if part:
                spot = part.end + apart
        for part, start in zip(self.parts, self._shown_starts()):
            self._extra(painter, part, start)
        for number, part in enumerate(self.parts):      # above every extra: one can reach into the part before it
            self._part(painter, number, part)
        for number, (x, whole) in enumerate(self._label_places()):
            self._label(painter, number, x, whole)
        now = self.x_of(self.now)
        painter.fillRect(QRectF(now - 1.5, TOP - 5, 3, TALL + 10), QColor(colours['live']))

    def _shown_starts(self) -> list[float]:
        return [part.start if start is None else start for part, start in zip(self.parts, self.starts)]

    def _ruler(self, painter, colours):
        painter.setFont(theme.font(theme.TINY, mono=True))
        painter.setPen(QColor(colours['muted']))
        right = theme.SIDE + self._inside()
        for second in logic.ticks(self.length, self._inside()):
            x = self.x_of(second)
            last = x + RULER_WORDS > right
            painter.fillRect(QRectF(min(x, right - 1), 0, 1, RULER), QColor(colours['muted']))
            place = QRectF(x - RULER_WORDS - 4 if last else x + 4, 0, RULER_WORDS + 12 if not last else RULER_WORDS, RULER)
            side = Qt.AlignmentFlag.AlignRight if last else Qt.AlignmentFlag.AlignLeft
            painter.drawText(place, side | Qt.AlignmentFlag.AlignVCenter, words.clock(second))

    def _pieces(self, painter, start: float, end: float, y: float, high: float, grey: bool):
        """The frames between two moments. They stand where the whole row would have them, so nothing jumps while dragging."""
        if end <= start:
            return
        window = QRectF(self.x_of(start), y, self.x_of(end) - self.x_of(start), high)
        count = self._count() * (1 if high == TALL else 2)
        each = self._inside() / count
        painter.save()
        painter.setClipRect(window, Qt.ClipOperation.IntersectClip)
        for number in range(int((window.left() - theme.SIDE) / each), min(count, int((window.right() - theme.SIDE) / each) + 1)):
            place = QRectF(theme.SIDE + number * each, y, each - BETWEEN, high)
            found = self.frames.at((number + 0.5) / count)
            if found is None:
                painter.fillRect(place, QColor(theme.PALETTE['raised']))
            else:
                strip.draw_frame(painter, found[1 if grey else 0], place)
        if grey:
            veil = QColor(theme.PALETTE['veil'])
            veil.setAlphaF(theme.VEIL)
            painter.fillRect(window, veil)
        painter.restore()

    def _extra(self, painter, part, start: float):
        """What a lossless cut takes along before the mark."""
        if start < part.start:
            self._pieces(painter, start, part.start, TOP, TALL, True)
            left = self.x_of(start)
            for y in (TOP - 2, TOP + TALL - 2):
                painter.fillRect(QRectF(left, y, max(2.0, self.x_of(part.start) - left - 2), 4), QColor(theme.PALETTE['warning']))

    def _part(self, painter, number: int, part):
        colours = theme.PALETTE
        a, b = self.x_of(part.start), self.x_of(part.end)
        now = self.working[1] / 100 if self.working and self.working[0] == number else None
        if now is None:
            self._pieces(painter, part.start, part.end, TOP, TALL, False)
        else:                               # being saved: it fills up like the rows of a list
            middle = part.start + part.seconds * now
            self._pieces(painter, middle, part.end, TOP, TALL, True)
            self._pieces(painter, part.start, middle, TOP, TALL, False)
        pen = QPen(QColor(colours['live' if now is not None else 'text']), theme.FRAME)
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(a - 1, TOP - 1, max(2.0, b - a + 2), TALL + 2))

    def _label(self, painter, number: int, x: float, whole: bool):
        colours, part = theme.PALETTE, self.parts[number]
        start = self._shown_starts()[number]
        strong, data, body = theme.font(theme.BODY, 500), theme.font(theme.SMALL, mono=True), theme.font(theme.BODY)
        if not whole:
            if self.x_of(part.end) - x > 12:
                self._write(painter, str(number + 1), strong, colours['text'], x, LABELS)
            return
        after = self._write(painter, texts.PART.format(number=number + 1), strong, colours['text'], x, LABELS) + 14
        said = texts.SECONDS.format(seconds=f'{part.end - start:.1f}')
        if self.working and self.working[0] == number:
            said = f'{int(self.working[1])}%'
        self._write(painter, said, data, colours['muted'], after, LABELS)
        at = self._write(painter, words.clock(part.start, 2), data, colours['text'], x, LABELS + 18) + 7
        at = self._write(painter, texts.TO, body, colours['text'], at, LABELS + 18) + 7
        self._write(painter, words.clock(part.end, 2), data, colours['text'], at, LABELS + 18)
        if start != part.start:             # (later, too: a clip cut before can begin with a hidden key frame)
            self._write(painter, texts.WILL_START.format(time=words.clock(start, 2)), theme.font(theme.SMALL), colours['warning'],
                        x, LABELS + 36)

    @staticmethod
    def _write(painter, text: str, font, colour: str, x: float, y: float) -> float:
        painter.setFont(font)
        painter.setPen(QColor(colour))
        width = QFontMetrics(font).horizontalAdvance(text)
        painter.drawText(QRectF(x, y, width + 4, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
        return x + width

    # ----- the mouse -----
    def _edge_at(self, place: QPointF):
        """The part's edge under the mouse, if any: (number, 'start' or 'end')."""
        if self.working is not None or not TOP - 4 <= place.y() <= TOP + TALL + 4:
            return None
        near = [(abs(self.x_of(getattr(part, side)) - place.x()), number, side)
                for number, part in enumerate(self.parts) for side in ('start', 'end')]
        near = [found for found in near if found[0] <= GRAB]
        return min(near)[1:] if near else None

    def mousePressEvent(self, event):       # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.clip is not None and event.position().y() < LABELS:
            self._held = self._edge_at(event.position()) or 'now'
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
        seconds = self.seconds_at(x)
        if self._held == 'now':
            self.went.emit(seconds, dragging)
        else:
            self.moved.emit(*self._held, seconds, dragging)

    def event(self, event):
        if event.type() == event.Type.ToolTip and self.clip is not None:
            number = next((n for n, part in enumerate(self.parts)
                           if part.start <= self.seconds_at(event.pos().x()) <= part.end), None)
            if number is None:
                QToolTip.hideText()
            else:
                part = self.parts[number]
                QToolTip.showText(event.globalPos(), texts.PART_TIP.format(
                    number=number + 1, start=words.clock(part.start, 2), end=words.clock(part.end, 2),
                    length=texts.SECONDS.format(seconds=f'{part.end - self._shown_starts()[number]:.1f}')), self)
            return True
        return super().event(event)
