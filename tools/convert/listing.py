"""The list of Convert. Qt keeps the places, the selection and the keys; the rows are widgets, but only for the videos in sight: about ten
of them, which are given other videos as the list scrolls. So two thousand videos cost as much to show as ten.

    self.list = List(prepare=self._foresee)         # called for a video before its row is shown, and after it has changed
    self.list.add(videos); self.list.remove(videos); self.list.put_back([(place, video), ...])
    self.list.chosen()                              # the selected videos, in the list's order
"""
from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import QAbstractListModel, QItemSelection, QItemSelectionModel, QModelIndex, QSize, Qt, Signal
from PySide6.QtGui import QColor, QKeySequence, QPen
from PySide6.QtWidgets import QAbstractItemView, QApplication, QFrame, QListView, QStyle, QStyledItemDelegate, QWidget

from core import moves, theme

from . import rows, texts
from .videos import Video

HELD = 60               # videos that keep their pictures after they went out of sight, so that they are there at once on the way back
STEP = 20               # px: an arrow of the scroll bar; one notch of the wheel is three of them, as on every page
EDGE = theme.SIDE // 2  # px from the side of the list to the ground of a selected row
APART = 3               # px between two of them


class Videos(QAbstractListModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.shown: list[Video] = []

    def rowCount(self, parent=QModelIndex()) -> int:       # noqa: N802, B008 (Qt's name and default)
        return 0 if parent.isValid() else len(self.shown)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self.shown):
            return None
        if role == Qt.ItemDataRole.DisplayRole:
            return self.shown[index.row()].path.name
        if role == Qt.ItemDataRole.AccessibleTextRole:
            return self.shown[index.row()].spoken()
        return None

    def add(self, videos: list[Video]):
        self.beginInsertRows(QModelIndex(), len(self.shown), len(self.shown) + len(videos) - 1)
        self.shown += videos
        self.endInsertRows()

    def arrange(self, videos: list[Video]):
        self.beginResetModel()
        self.shown = videos
        self.endResetModel()


class _Ground(QStyledItemDelegate):
    """What lies under a row: the ground of a selected one, and the line round the current one for people on the keyboard."""

    def sizeHint(self, _option, _index) -> QSize:      # noqa: N802
        return QSize(1, self.parent().row_height())

    def paint(self, painter, option, _index):
        place = option.rect.adjusted(EDGE, 0, -EDGE, -APART)
        if option.state & QStyle.StateFlag.State_Selected:
            theme.fill(painter, place, theme.PALETTE['selection'])
        if option.state & QStyle.StateFlag.State_HasFocus and self.parent().shows_focus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(theme.PALETTE['text']), theme.FRAME))
            theme.box(painter, place.adjusted(1, 1, -1, -1))


def _blocks(model, numbers: list[int]) -> QItemSelection:
    """These rows, neighbours as one piece: Qt takes one piece at once, but minutes for thousands of single rows."""
    found, first = QItemSelection(), 0
    for at, number in enumerate(numbers, 1):
        if at == len(numbers) or numbers[at] != number + 1:
            found.select(model.index(numbers[first], 0), model.index(number, 0))
            first = at
    return found


class List(QListView):
    """Signals with a video: the button in its line (``action``), its cross (``off``), its details. ``opened``: a double-click or Enter.
    ``choice``: others are selected."""
    action = Signal(object)
    off = Signal(object)
    details = Signal(object)
    opened = Signal()
    choice = Signal()

    def __init__(self, prepare=lambda video: None, parent=None):
        super().__init__(parent)
        self._prepare = prepare
        self.videos = Videos(self)
        self.rows: dict[Video, rows.Row] = {}           # those in sight
        self._spare: list[rows.Row] = []
        self._held: OrderedDict[Video, object] = OrderedDict()
        self._by_key = False                            # a key of the list was the last thing used
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet('QListView, QListView:focus { background: transparent; border: 0; border-radius: 0; }')
        self.setModel(self.videos)
        self.setItemDelegate(_Ground(self))
        self.setAccessibleName(texts.LIST_NAME)
        self.setUniformItemSizes(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.doubleClicked.connect(lambda _index: self.opened.emit())

    # ----- the videos -----
    def add(self, videos: list[Video]):
        if videos:
            for video in videos:
                video.told = self.changed
            self.videos.add(videos)
            self.doItemsLayout()

    def remove(self, videos):
        """The row after the first one that goes becomes the current one."""
        gone, shown = set(videos), self.videos.shown
        first = next((number for number, video in enumerate(shown) if video in gone), None)
        if first is None:
            return
        for video in gone:
            self._held.pop(video, None)
            video.told = None
        self._arrange([video for video in shown if video not in gone], first)

    def put_back(self, places: list[tuple[int, Video]]):
        """``places``: where each one stood, in order."""
        shown = list(self.videos.shown)
        for number, video in places:
            video.told = self.changed
            shown.insert(min(number, len(shown)), video)
        self._arrange(shown, min(places[0][0], len(shown) - 1))

    def _arrange(self, shown: list[Video], current: int):
        chosen, spot, model = set(self.chosen()), self.verticalScrollBar().value(), self.videos
        model.arrange(shown)
        self.doItemsLayout()
        picks = self.selectionModel()
        if shown:
            picks.setCurrentIndex(model.index(min(current, len(shown) - 1), 0), QItemSelectionModel.SelectionFlag.NoUpdate)
        if chosen:
            picks.select(_blocks(model, [number for number, video in enumerate(shown) if video in chosen]),
                         QItemSelectionModel.SelectionFlag.Select)
        self.verticalScrollBar().setValue(spot)
        self.choice.emit()

    def chosen(self) -> list[Video]:
        numbers = {number for part in self.selectionModel().selection() for number in range(part.top(), part.bottom() + 1)}
        return [self.videos.shown[number] for number in sorted(numbers) if number < len(self.videos.shown)]

    def current(self) -> Video | None:
        number = self.currentIndex().row()
        return self.videos.shown[number] if 0 <= number < len(self.videos.shown) else None

    def focused(self) -> Video | None:
        """The one the keyboard is at: in its line, or its row has the ring."""
        found = QApplication.focusWidget()
        inside = next((video for video, row in self.rows.items() if found is not None and row.isAncestorOf(found)), None)
        return inside or (self.current() if self.shows_focus() else None)

    def places(self) -> dict:
        """The rows in sight and where they are, for ``moves.change``."""
        return moves.rows_in_sight(self, lambda number: id(self.videos.shown[number]))

    def changed(self, video: Video, moved: bool = False):
        row = self.rows.get(video)
        if row is None:                                 # out of sight: it costs nothing
            return
        if not moved:
            self._prepare(video)
        row.changed(moved)
        if not moved:
            index = self.videos.index(row.number, 0)
            self.videos.dataChanged.emit(index, index)

    def look_again(self):
        """What will become of the videos is another matter now."""
        for video, row in self.rows.items():
            self._prepare(video)
            row.show_facts()

    def release(self):
        """The page closes."""
        for row in self.rows.values():
            row.release()
        self._held.clear()

    # ----- the rows in sight -----
    def _gives(self) -> int:
        """How much wider it is than beside the scroll bar: the height of the rows is counted without that (``strip.bar_room``)."""
        bar = self.verticalScrollBar().sizeHint().width()
        return min(bar, max(0, self.viewport().width() - (self.width() - bar)))

    def row_height(self) -> int:
        return rows.height(self.viewport().width(), self._gives())

    def _place(self):
        shown, port, high, top = self.videos.shown, self.viewport(), self.row_height(), self.verticalScrollBar().value()
        first = max(0, top // high)
        seen = shown[first:(top + port.height() - 1) // high + 1]
        free = [self._hold(video) for video in self.rows.keys() - set(seen)]
        current, gives = self.current(), self._gives()
        for number, video in enumerate(seen, first):
            row = self.rows.get(video)
            if row is None:
                row = self.rows[video] = free.pop() if free else self._spare.pop() if self._spare else self._new_row()
                self._leave(row)
                self._prepare(video)
                row.show_video(video)
                self._held.pop(video, None)
            row.number, row.strip.gives = number, gives
            self._stops(row, video is current)
            row.setGeometry(0, number * high - top, port.width(), high)
            row.show()
        for row in free:
            self._leave(row)
            row.release()
            row.hide()
        self._spare += free

    def _leave(self, row: rows.Row):
        """The keyboard was in a row that goes out of sight: it stays in the list."""
        found = QApplication.focusWidget()
        if found is not None and row.isAncestorOf(found):
            self.setFocus(Qt.FocusReason.OtherFocusReason)

    def _new_row(self) -> rows.Row:
        row = rows.Row(self.viewport())
        for signal, mine in ((row.action, self.action), (row.off, self.off), (row.details, self.details)):
            signal.connect(mine)
        return row

    def _stops(self, row: rows.Row, on: bool):
        """Tab goes from the list into its current row, and on from there."""
        if on is not row.stops:
            row.set_stops(on)
            if on:
                for before, key in zip((self, *row.buttons), row.buttons):
                    QWidget.setTabOrder(before, key)

    def _hold(self, video: Video) -> rows.Row:
        """It goes out of sight: its row is free, its pictures stay for a while (unless it left the list)."""
        row = self.rows.pop(video)
        if row.strip.frames is not None and video.told is not None:
            self._held[video] = row.strip.frames
            while len(self._held) > HELD:
                self._held.popitem(last=False)
        return row

    # ----- what Qt asks -----
    def updateGeometries(self):             # noqa: N802
        super().updateGeometries()
        self.verticalScrollBar().setSingleStep(STEP)
        self._place()

    def scrollContentsBy(self, dx: int, dy: int):       # noqa: N802
        super().scrollContentsBy(dx, dy)                # (it takes the rows along)
        self._place()

    def resizeEvent(self, event):           # noqa: N802
        before = self._high
        super().resizeEvent(event)
        self._high = self.row_height()
        if before != self._high:                        # the row at the top stays there
            top = self.verticalScrollBar().value() / before if before else 0
            self.doItemsLayout()
            self.verticalScrollBar().setValue(round(top * self._high))
        self._place()

    _high = 0

    def selectionChanged(self, chosen, gone):           # noqa: N802
        super().selectionChanged(chosen, gone)
        self.choice.emit()

    def currentChanged(self, now, before):              # noqa: N802
        super().currentChanged(now, before)
        current = self.current()
        for video, row in self.rows.items():
            self._stops(row, video is current)

    def shows_focus(self) -> bool:
        return self.hasFocus() and (self._by_key or self.window().testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange))

    def by_key(self):
        """The keyboard is at work here: the current row gets its ring."""
        self._by_key = True
        self.viewport().update()

    def mousePressEvent(self, event):       # noqa: N802
        self._by_key = False
        super().mousePressEvent(event)

    def keyPressEvent(self, event):         # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.opened.emit()
            return
        self.by_key()
        if event.key() == Qt.Key.Key_Escape and self.selectionModel().hasSelection():
            self.clearSelection()
            return
        if event.text() and not event.matches(QKeySequence.StandardKey.SelectAll) and event.key() not in (Qt.Key.Key_Space, Qt.Key.Key_Escape):
            event.ignore()                  # no jumping to names while one means a key of the page
            return
        super().keyPressEvent(event)
