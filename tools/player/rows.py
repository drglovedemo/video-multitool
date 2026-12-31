"""The queue's rows: what each shows, compact or roomy. Only rows in sight are painted, and only then is their file read."""
from __future__ import annotations

from PySide6.QtCore import QAbstractListModel, QModelIndex, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

from core import icons, strip, theme, words

from . import logic, texts
from .session import Session

HIGH = {logic.ROOMY: 58, logic.COMPACT: 34}                     # px: a row
PICTURE = {logic.ROOMY: QSize(76, 43), logic.COMPACT: QSize(46, 26)}
LEFT = 8                                # px beside the picture, both sides
TINT = 0.07                             # how far the playing row's ground goes from the list's towards the words: lighter than a chosen row


def state_of(session: Session, entry) -> str:
    """What the row says after its length."""
    if entry.gone:
        return texts.ROW_GONE
    if entry.problem:
        return texts.ROW_PROBLEM
    if entry is session.current:
        if session.opening:
            return texts.OPENING
        return texts.PLAYING if session.playing else texts.PAUSED
    return ''


class Entries(QAbstractListModel):
    def __init__(self, session: Session, parent=None):
        super().__init__(parent)
        self.session = session
        self.looked_for = ''
        self.place: dict = {}                           # entry -> its row
        self.show(list(session.queue.entries))

    def show(self, entries: list):
        """What the list shows: the queue, until it has moved to its new order."""
        self.shown = entries
        self.place = {entry: row for row, entry in enumerate(entries)}

    def fresh(self) -> list:
        """The queue as it is now, or those of it that have all the words looked for in their name, title or artist."""
        sought = logic.folded(self.looked_for).split()
        entries = self.session.queue.entries
        return [entry for entry in entries if all(word in entry.sought for word in sought)] if sought else list(entries)

    def rowCount(self, parent=QModelIndex()) -> int:       # noqa: N802, B008 (Qt's name and default)
        return 0 if parent.isValid() else len(self.shown)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self.shown):
            return None
        entry = self.shown[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return entry.shown
        if role == Qt.ItemDataRole.ToolTipRole:
            return entry.problem or (texts.GONE.format(name=entry.name) if entry.gone else entry.name)
        if role == Qt.ItemDataRole.AccessibleTextRole:
            state = state_of(self.session, entry)
            return texts.ROW_NAME.format(name=entry.whole_name, state=state) if state else entry.whole_name
        return None

    def flags(self, index):
        usual = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsDragEnabled
        return usual if index.isValid() else Qt.ItemFlag.ItemIsDropEnabled

    def supportedDropActions(self):         # noqa: N802
        return Qt.DropAction.MoveAction


class Row(QStyledItemDelegate):
    def __init__(self, session: Session, parent=None):
        super().__init__(parent)
        self.session = session

    def sizeHint(self, _option, _index) -> QSize:      # noqa: N802
        return QSize(200, HIGH[self.session.row_height])

    def paint(self, painter: QPainter, option, index):
        entry, session = index.model().shown[index.row()], self.session
        session.look_at(entry)
        colours, rect, current = theme.PALETTE, option.rect, entry is session.current
        if option.state & QStyle.StateFlag.State_Selected:
            theme.fill(painter, rect, colours['selection'])
        elif current:
            theme.fill(painter, rect, theme.mix(colours['field'], colours['text'], TINT))
        elif option.state & QStyle.StateFlag.State_MouseOver:
            theme.fill(painter, rect, colours['hover'])
        size = PICTURE[session.row_height]
        place = QRect(rect.x() + LEFT, rect.y() + (rect.height() - size.height()) // 2, size.width(), size.height())
        self._picture(painter, place, entry, current)
        left = place.right() + 1 + 10
        room = QRect(left, rect.y(), rect.right() - 10 - left - self.parent().keys.room(entry), rect.height())
        font = theme.font(theme.BODY, 600 if current else 500)
        (self._one_line if session.row_height == logic.COMPACT else self._two_lines)(painter, room, entry, font)
        if option.state & QStyle.StateFlag.State_HasFocus and self.parent().shows_focus():
            painter.setPen(QPen(QColor(colours['text']), 1))
            theme.box(painter, rect.adjusted(0, 0, -1, -1))

    def _picture(self, painter, place: QRect, entry, current: bool):
        colours, picture = theme.PALETTE, self.session.pictures.get(entry)
        if picture is None:
            painter.fillRect(place, QColor(colours['raised']))
            icon = icons.line_icon('speaker-high' if entry.sound else 'video', colours['muted'], theme.ICON)
            painter.drawPixmap(place.center().x() - theme.ICON // 2 + 1, place.center().y() - theme.ICON // 2 + 1, icon)
        else:
            strip.draw_frame(painter, picture, QRectF(place))
        if current:
            pen = QPen(QColor(colours['live' if self.session.playing else 'text']), theme.FRAME)
            pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
            painter.setPen(pen)
            painter.drawRect(QRectF(place).adjusted(-1, -1, 1, 1))

    def _two_lines(self, painter, room: QRect, entry, font):
        """The name, and under it the length, what is going on and who made it."""
        self._name(painter, QRect(room.x(), room.y() + 9, room.width(), 20), entry, entry.shown, font)
        below = QRect(room.x(), room.y() + 30, room.width(), 18)
        length = '' if entry.bad or not entry.seconds else words.clock(entry.seconds)
        if length:
            figures = theme.font(theme.SMALL, mono=True)
            _line(painter, below, length, figures, theme.PALETTE['muted'])
            below.setLeft(below.left() + QFontMetrics(figures).horizontalAdvance(length) + 10)
        if entry.bad:
            _warning(painter, below)
        said = ' · '.join(filter(None, (state_of(self.session, entry), '' if entry.bad else entry.artist)))
        _line(painter, below, said, theme.font(theme.SMALL), theme.PALETTE['warning' if entry.bad else 'text'])

    def _one_line(self, painter, room: QRect, entry, font):
        """The name, and at the end the length or what is wrong."""
        end = state_of(self.session, entry) if entry.bad else words.clock(entry.seconds) if entry.seconds else ''
        small = theme.font(theme.SMALL, mono=not entry.bad)
        wide = QFontMetrics(small).horizontalAdvance(end) + (20 if entry.bad else 0)
        last = QRect(room.right() + 1 - wide, room.y(), wide, room.height())
        self._name(painter, room.adjusted(0, 0, -wide - (10 if end else 0), 0), entry, entry.whole_name, font)
        if entry.bad:
            _warning(painter, last)
        _line(painter, last, end, small, theme.PALETTE['warning' if entry.bad else 'muted'])

    @staticmethod
    def _name(painter, place: QRect, entry, name: str, font):
        _line(painter, place, name, font, theme.PALETTE['muted' if entry.gone else 'text'],
              Qt.TextElideMode.ElideRight if entry.title else Qt.TextElideMode.ElideMiddle)


def _line(painter, place: QRect, text: str, font, colour: str, cut=Qt.TextElideMode.ElideRight):
    painter.setFont(font)
    painter.setPen(QColor(colour))
    painter.drawText(place, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, QFontMetrics(font).elidedText(text, cut, place.width()))


def _warning(painter, place: QRect):
    """The sign, and the words after it."""
    painter.drawPixmap(place.x(), place.y() + (place.height() - 14) // 2, icons.line_icon('warning', theme.PALETTE['warning'], 14))
    place.setLeft(place.left() + 20)
