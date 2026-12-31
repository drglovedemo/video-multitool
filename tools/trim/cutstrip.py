"""The strip of Trim: the whole video from left to right. What is kept stands tall and in colour, the rest is a low grey row;
amber is what a lossless cut takes along before the mark; the line with a head is where the video is."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QApplication, QSizePolicy, QToolTip, QWidget

from core import strip, theme, words
from core.timefield import TimeMark
from core.widgets import button, label, set_icon

from . import logic, texts

HEIGHT = 188
TOP, TALL, LOW = 22, 96, 40             # px: where the pictures begin, a kept part's height, the height of the rest
RULER, RULER_WORDS = 14, 44
LABELS = TOP + TALL + 12
LABEL_WIDTH = 176                       # px a part's words need
NUMBER, WITH_CROSS = 12, 36             # px its number alone needs, and the number with the cross beside it
GRAB = 6                                # px around an edge that take hold of it
BETWEEN = 2                             # px between two frames


@dataclass(frozen=True)
class _Words:
    """What stands under a part: ``whole``: all of its words; else only its ``number``, or nothing; ``cross``: the cross that removes it."""
    x: float
    whole: bool
    number: bool = True
    cross: bool = True


class CutStrip(QWidget):
    """``went(seconds, still_dragging)``: a place was clicked or dragged to. ``moved(number, side, seconds, still_dragging)``: the
    'start' or 'end' of a part was dragged. ``typed(number, side, seconds)``: the same, typed as a time. ``removed(number)``: its cross was
    pressed."""
    went = Signal(float, bool)
    moved = Signal(int, str, float, bool)
    typed = Signal(int, str, float)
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
        self.way = logic.SEPARATE                   # what the parts become: with CUT_OUT they are what goes
        self.length, self.now = 1.0, 0.0
        self.working: tuple[int | None, float] | None = None        # (part, percent) while it saves; None for the part: all of them
        self.saved: set[int] = set()
        self._held = None                           # what the mouse has: 'now' or (number, side)
        self.check = lambda _number, _side, _seconds: ''            # why a typed time cannot be, or '' (the page knows)
        self._near, self._from = None, 0.0          # the edge that was pressed, until it is pulled, and where the press was
        self._crosses: list = []
        self._times: dict[int, tuple[TimeMark, TimeMark]] = {}      # part -> where it starts and ends, to type another time
        self.how_to = label(texts.MARK_HOW.format(start=texts.START_HERE, end=texts.END_HERE), 'dim')      # while nothing is marked
        self.how_to.setParent(self)
        self.how_to.move(theme.SIDE, LABELS)
        self.how_to.hide()
        self._chosen: int | None = None             # the part the video is in: its words are there also where room is short

    # ----- what it shows -----
    def set_clip(self, clip):
        self.release()
        self.clip, self.length = clip, clip.seconds
        self.frames = strip.Frames.of(clip)
        self.frames.ready.connect(self.update)
        self.now, self.working, self.saved = 0.0, None, set()
        for pair in self._times.values():
            for mark in pair:
                mark.close_field()
        self.set_parts([], [])

    def release(self):
        if self.frames is not None:
            self.frames.ready.disconnect(self.update)
            self.frames.drop()
            self.frames = None

    def set_parts(self, parts, starts, way: str = logic.SEPARATE):
        self.parts, self.starts, self.way = list(parts), list(starts), way
        self._chosen = self._part_at(self.now)
        while len(self._crosses) < len(self.parts):
            number = len(self._crosses)
            cross = button('', lambda _=False, number=number: self.removed.emit(number), 'icon', texts.REMOVE_PART.format(number=number + 1))
            cross.setAccessibleName(cross.toolTip())
            set_icon(cross, 'close', 13)
            cross.setProperty('low', True)
            cross.setParent(self)
            cross.setFixedSize(22, 22)
            self._crosses.append(cross)
        self.how_to.setVisible(self.clip is not None and not self.parts)
        self._place_words()
        self.update()

    def set_now(self, seconds: float):
        if seconds != self.now:
            old, self.now = self.now, seconds
            for place in (old, seconds):            # only the line moves: no need to draw the pictures again
                self.update(QRectF(self.x_of(place) - 4, TOP - 6, 8, TALL + 12).toAlignedRect())
            if (chosen := self._part_at(seconds)) != self._chosen and not self._typing():
                self._chosen = chosen
                self._place_words()
                self.update(QRectF(0, LABELS - 4, self.width(), HEIGHT - LABELS + 4).toAlignedRect())

    def _typing(self) -> bool:
        """A time is being typed: its words stay, also under a narrow part the video has just left."""
        return any(mark.editing for pair in self._times.values() for mark in pair)

    def _part_at(self, seconds: float) -> int | None:
        """The part this moment is in; where two meet, the one that begins."""
        found = [number for number, part in enumerate(self.parts) if part.start - logic.SAME <= seconds <= part.end + logic.SAME]
        return found[-1] if found else None

    def show_working(self, working: tuple[int | None, float] | None, saved=()):
        self.working, self.saved = working, set(saved)
        for item in (*self._crosses, *(mark for pair in self._times.values() for mark in pair)):
            item.setEnabled(working is None)
        self.update()

    # ----- places -----
    def _inside(self) -> float:
        return max(1.0, self.width() - 2 * theme.SIDE)

    def x_of(self, seconds: float) -> float:
        return theme.SIDE + self._inside() * seconds / self.length

    def seconds_at(self, x: float) -> float:
        return min(self.length, max(0.0, (x - theme.SIDE) / self._inside() * self.length))

    def _label_places(self) -> list[_Words]:
        """What each part has under it: all of its words where there is room, else its number, with the cross if that fits too. The part the video
        is in always has all of its words; numbers in their way go."""
        places, free = [], theme.SIDE
        right = theme.SIDE + self._inside()
        for number, part in enumerate(self.parts):
            x = min(max(self.x_of(part.start), theme.SIDE), right - LABEL_WIDTH)
            following = self.x_of(self.parts[number + 1].start) if number + 1 < len(self.parts) else right + 1
            whole = x >= free and (x + LABEL_WIDTH <= following or number + 1 == len(self.parts))
            places.append(_Words(x, True) if whole else self._only_number(part))
            if whole:
                free = x + LABEL_WIDTH
        chosen = self._chosen
        if chosen is not None and chosen < len(places) and not places[chosen].whole:
            x = min(max(self.x_of(self.parts[chosen].start), theme.SIDE), right - LABEL_WIDTH)
            for number, other in enumerate(places):
                if other.whole and other.x < x + LABEL_WIDTH and x < other.x + LABEL_WIDTH:
                    other = self._only_number(self.parts[number])
                if not other.whole:
                    if other.x < x + LABEL_WIDTH and x < other.x + NUMBER:
                        other = _Words(other.x, False, False, False)
                    elif other.x < x + LABEL_WIDTH and x < other.x + WITH_CROSS:
                        other = _Words(other.x, False, other.number, False)
                places[number] = other
            places[chosen] = _Words(x, True)
        return places

    def _only_number(self, part) -> _Words:
        x = max(self.x_of(part.start), theme.SIDE)
        wide = self.x_of(part.end) - x
        return _Words(x, False, wide > NUMBER, wide >= WITH_CROSS)

    def _place_words(self):
        """The crosses and the times one can type: they are controls of their own, the other words are painted."""
        places = self._label_places()
        for number, cross in enumerate(self._crosses):
            shown = number < len(places) and places[number].cross
            if shown:
                x, whole = places[number].x, places[number].whole
                end = max(x + self.x_of(self.parts[number].end) - self.x_of(self.parts[number].start) - 18, x + 104) if whole else x + 14
                if whole and number + 1 < len(places):          # not under the words after it
                    following = next((other.x for other in places[number + 1:] if other.whole or other.number), self.width())
                    end = min(end, max(x + 104, following - 24))
                cross.move(round(min(end, self.width() - theme.SIDE - 18)), LABELS - 2)
            cross.setVisible(shown)
        for number in range(max(len(places), max(self._times, default=-1) + 1)):
            whole = number < len(places) and places[number].whole
            if whole:
                start, end = self._times_of(number)
                part, x = self.parts[number], places[number].x
                start.set_seconds(part.start, self.length)
                end.set_seconds(part.end, self.length)
                start.move(round(x) - 1, LABELS + 17)           # (a button's words begin 1 px inside it)
                end.move(round(x) - 1 + start.width() + self._to_width(), LABELS + 17)
            for mark in self._times.get(number, ()):
                mark.setVisible(whole)

    def _times_of(self, number: int) -> tuple[TimeMark, TimeMark]:
        if number not in self._times:
            pair = []
            for side, name in (('start', texts.PART_START), ('end', texts.PART_END)):
                mark = TimeMark(name.format(number=number + 1), self)
                mark.typed.connect(lambda seconds, side=side: self.typed.emit(number, side, seconds))
                mark.check = lambda seconds, side=side: self.check(number, side, seconds)
                mark.setEnabled(self.working is None)
                if side == 'start':             # its open field may cover the word between the two, which is not painted then, but never the other time
                    mark.after = self._to_width() - 4
                    mark.opened.connect(lambda _open: self.update())
                else:
                    mark.before = 4
                pair.append(mark)
            self._times[number] = tuple(pair)
        return self._times[number]

    @staticmethod
    def _to_width() -> int:
        """The word between the two times, and the space around it."""
        return QFontMetrics(theme.font(theme.BODY)).horizontalAdvance(texts.TO) + 12

    def resizeEvent(self, event):           # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self._place_words()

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
        apart = BETWEEN / self._inside() * self.length
        if self.way == logic.CUT_OUT:
            self._cut_out(painter, apart)
        else:
            spot = 0.0
            for part, start in [*zip(self.parts, self._shown_starts()), (None, None)]:      # what goes: low and grey
                until = start - apart if part else self.length
                self._pieces(painter, spot, until, TOP + (TALL - LOW) / 2, LOW, True)
                if part:
                    spot = part.end + apart
            for part, start in zip(self.parts, self._shown_starts()):
                self._extra(painter, part, start)
            for number, part in enumerate(self.parts):      # above every extra: one can reach into the part before it
                self._part(painter, number, part)
        for number, place in enumerate(self._label_places()):
            self._label(painter, number, place)
        now = self.x_of(self.now)
        strip.playhead(painter, now, TOP - 5, TALL + 10)

    def _cut_out(self, painter, apart: float):
        """The marked parts go, so they are the low grey ones here; the rest stands tall. Their frames stay: they can be dragged as ever."""
        for number, kept in enumerate(kept_ones := logic.wanted(self.parts, self.way, self.length)):
            ends = logic.Part(kept.start + (apart if kept.start else 0), kept.end - (apart if kept.end < self.length else 0))
            self._filling(painter, ends, self._done(number, kept_ones))
        for part in self.parts:
            self._pieces(painter, part.start, part.end, TOP + (TALL - LOW) / 2, LOW, True)
            self._frame(painter, part, theme.PALETTE['text'])

    def _done(self, number: int, parts) -> float | None:
        """How far this one of the ``parts`` is, 0 to 1; None while nothing is made of it."""
        if self.working is None:
            return None
        which, percent = self.working
        if which is not None:
            return percent / 100 if which == number else None
        reached = percent / 100 * sum(part.seconds for part in parts) - sum(part.seconds for part in parts[:number])
        return min(1.0, max(0.0, reached / max(0.001, parts[number].seconds)))

    def _filling(self, painter, part, done: float | None):
        """The pictures of a part that is kept. While it is saved it fills up like the rows of a list."""
        middle = part.end if done is None else part.start + part.seconds * done
        self._pieces(painter, middle, part.end, TOP, TALL, True)
        self._pieces(painter, part.start, middle, TOP, TALL, False)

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
            strip.draw_shown(painter, place, self.frames.look((number + 0.5) / count), grey)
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
        done = self._done(number, self.parts)
        self._filling(painter, part, done)
        self._frame(painter, part, theme.PALETTE['live' if done is not None and (done < 1 or self.working[0] is not None) else 'text'])

    def _frame(self, painter, part, colour: str):
        a, b = self.x_of(part.start), self.x_of(part.end)
        pen = QPen(QColor(colour), theme.FRAME)
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(a - 1, TOP - 1, max(2.0, b - a + 2), TALL + 2))

    def _label(self, painter, number: int, place: _Words):
        """The words that are no controls: "Part 1", its length, and what stands between and under its times."""
        colours, part, x = theme.PALETTE, self.parts[number], place.x
        start = self._shown_starts()[number]
        strong, data, body = theme.font(theme.BODY, 500), theme.font(theme.SMALL, mono=True), theme.font(theme.BODY)
        if not place.whole:
            if place.number:
                self._write(painter, str(number + 1), strong, colours['text'], x, LABELS)
            return
        after = self._write(painter, texts.PART.format(number=number + 1), strong, colours['text'], x, LABELS) + 14
        said = texts.SECONDS.format(seconds=f'{part.end - start:.1f}')
        if self.working and self.working[0] == number:
            said = f'{int(self.working[1])}%'
        self._write(painter, said, data, colours['muted'], after, LABELS)
        if not self._times[number][0].editing:
            self._write(painter, texts.TO, body, colours['text'], round(x) + self._times[number][0].width() + 5, LABELS + 18)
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
