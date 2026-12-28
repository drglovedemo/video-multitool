"""The queue: one row per file with a small picture, its name, its length and what is going on with it."""
from __future__ import annotations

from PySide6.QtCore import QAbstractListModel, QEvent, QItemSelection, QItemSelectionModel, QModelIndex, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QKeySequence, QPainter, QPen
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QListView, QMenu, QStyle, QStyledItemDelegate, QVBoxLayout,
                               QWidget)

from core import icons, motion, moves, sendto, strip, theme, words
from core.widgets import MenuButton, label, show_file

from . import logic, sleep, texts
from .parts import Line, key_button
from .session import Session

HIGH = 58                               # px: a row
PICTURE = QSize(76, 43)
LEFT = 8                                # px beside the picture, both sides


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
        self.shown = list(session.queue.entries)        # what the list shows: the queue, until it has moved to its new order

    def fresh(self) -> list:
        """The queue as it is now, or those of it whose name has all the words looked for."""
        sought = self.looked_for.casefold().split()
        return [entry for entry in self.session.queue.entries if all(word in entry.name.casefold() for word in sought)]

    def rowCount(self, parent=QModelIndex()) -> int:       # noqa: N802, B008 (Qt's name and default)
        return 0 if parent.isValid() else len(self.shown)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self.shown):
            return None
        entry = self.shown[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return entry.name
        if role == Qt.ItemDataRole.ToolTipRole:
            return entry.problem or (texts.GONE.format(name=entry.name) if entry.gone else entry.name)
        if role == Qt.ItemDataRole.AccessibleTextRole:
            state = state_of(self.session, entry)
            return texts.ROW_NAME.format(name=entry.name, state=state) if state else entry.name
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
        return QSize(200, HIGH)

    def paint(self, painter: QPainter, option, index):
        entry = index.model().shown[index.row()]
        self.session.look_at(entry)                     # only rows in sight are painted
        colours, rect = theme.PALETTE, option.rect
        selected = option.state & QStyle.StateFlag.State_Selected
        hovered = option.state & QStyle.StateFlag.State_MouseOver
        if selected or hovered:
            theme.fill(painter, rect, colours['selection' if selected else 'hover'])
        place = QRect(rect.x() + LEFT, rect.y() + (HIGH - PICTURE.height()) // 2, PICTURE.width(), PICTURE.height())
        picture = self.session.pictures.get(entry)
        if picture is None:
            painter.fillRect(place, QColor(colours['raised']))
            sound = entry.path.suffix.lower() in _sound_suffixes()
            icon = icons.line_icon('speaker-high' if sound else 'video', colours['muted'], theme.ICON)
            painter.drawPixmap(place.center().x() - theme.ICON // 2 + 1, place.center().y() - theme.ICON // 2 + 1, icon)
        else:
            strip.draw_frame(painter, picture, QRectF(place))
        current = entry is self.session.current
        if current:
            pen = QPen(QColor(colours['live' if self.session.playing else 'text']), theme.FRAME)
            pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
            painter.setPen(pen)
            painter.drawRect(QRectF(place).adjusted(-1, -1, 1, 1))
        bad = entry.gone or bool(entry.problem)
        left = place.right() + 1 + 10
        wide = rect.right() - 10 - left
        self._line(painter, QRect(left, rect.y() + 9, wide, 20), entry.name, theme.font(theme.BODY, 600 if current else 500),
                   colours['muted' if entry.gone else 'text'], Qt.TextElideMode.ElideMiddle)
        below = QRect(left, rect.y() + 30, wide, 18)
        length = words.clock(entry.seconds) if entry.seconds else ''
        if length and not bad:
            font = theme.font(theme.SMALL, mono=True)
            self._line(painter, below, length, font, colours['muted'])
            below.setLeft(below.left() + QFontMetrics(font).horizontalAdvance(length) + 10)
        if bad:
            painter.drawPixmap(below.x(), below.y() + 2, icons.line_icon('warning', colours['warning'], 14))
            below.setLeft(below.left() + 20)
        self._line(painter, below, state_of(self.session, entry), theme.font(theme.SMALL),
                   colours['warning' if bad else 'text'])
        if option.state & QStyle.StateFlag.State_HasFocus and self.parent().shows_focus():
            painter.setPen(QPen(QColor(colours['text']), 1))
            theme.box(painter, rect.adjusted(0, 0, -1, -1))

    @staticmethod
    def _line(painter, place: QRect, text: str, font, colour: str, cut=Qt.TextElideMode.ElideRight):
        painter.setFont(font)
        painter.setPen(QColor(colour))
        painter.drawText(place, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         QFontMetrics(font).elidedText(text, cut, place.width()))


def blocks(model, rows) -> QItemSelection:
    """These rows, neighbours as one piece: Qt takes one piece at once, but minutes for thousands of single rows."""
    chosen, first, last = QItemSelection(), None, None
    for row in [*sorted(rows), None]:
        if first is not None and row != last + 1:
            chosen.merge(QItemSelection(model.index(first, 0), model.index(last, 0)), QItemSelectionModel.SelectionFlag.Select)
            first = None
        first, last = row if first is None else first, row
    return chosen


def _sound_suffixes():
    from core import media
    return media.suffixes_of(('audio',))


_THROUGH = (Qt.Key.Key_Home, Qt.Key.Key_End, Qt.Key.Key_PageUp, Qt.Key.Key_PageDown)


class List(QListView):
    """Double-click or Enter plays, dragging changes the order, a right click has the rest."""

    def __init__(self, session: Session):
        super().__init__()
        self.session = session
        self.entries = Entries(session, self)
        self.setModel(self.entries)
        self.setItemDelegate(Row(session, self))
        self.setAccessibleName(texts.QUEUE)
        self.setAccessibleDescription(texts.QUEUE_HELP)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDropIndicatorShown(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.open_menu)
        self.doubleClicked.connect(lambda index: session.play_entry(self.entries.shown[index.row()]))
        self._current = session.current
        session.queue_changed.connect(self._new_order)
        session.changed.connect(self._changed)
        for news in (session.entry_changed, session.pictured):
            news.connect(self._entry_changed)

    def shows_focus(self) -> bool:
        return self.hasFocus() and self.window().testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)

    # ----- what is chosen -----
    def chosen(self) -> list:
        rows = sorted(index.row() for index in self.selectedIndexes())
        return [self.entries.shown[row] for row in rows if row < len(self.entries.shown)]

    def choose(self, entries):
        entries = set(entries)
        rows = [row for row, entry in enumerate(self.entries.shown) if entry in entries]
        self.selectionModel().clear()
        if rows:
            self.selectionModel().select(blocks(self.entries, rows), QItemSelectionModel.SelectionFlag.ClearAndSelect)
            self.selectionModel().setCurrentIndex(self.entries.index(rows[0]), QItemSelectionModel.SelectionFlag.NoUpdate)

    def _new_order(self):
        chosen, where = self._before, self.verticalScrollBar().value()
        with moves.change(self, lambda: moves.rows_in_sight(self, lambda row: id(self.entries.shown[row]))):
            self.entries.beginResetModel()
            self.entries.shown = self.entries.fresh()
            self.entries.endResetModel()
            self.choose(chosen)
            self.verticalScrollBar().setValue(where)

    def look_for(self, words: str):
        """Only the files with these words in their names; all of them without any."""
        self.entries.looked_for = words
        self.setDragEnabled(not words.strip())      # between which files something is dropped cannot be seen now
        self._new_order()

    def selectionChanged(self, chosen, gone):      # noqa: N802
        super().selectionChanged(chosen, gone)
        self._before = set(self.chosen())           # by the time the queue has changed, rows mean other files

    _before: set = set()

    def _changed(self):
        if self.session.current is not self._current:
            self._current = self.session.current
            if self._current in self.entries.shown:
                moves.scroll_to_row(self, self.entries.index(self.entries.shown.index(self._current)))
        self.viewport().update()

    def _entry_changed(self, entry):
        if entry in self.entries.shown:
            self.update(self.entries.index(self.entries.shown.index(entry)))

    # ----- keys and dragging -----
    def event(self, event):
        if event.type() == QEvent.Type.ShortcutOverride and event.modifiers() == Qt.KeyboardModifier.NoModifier and event.key() in _THROUGH:
            event.accept()                          # they go through the list here, not through the film
            return True
        return super().event(event)

    def keyPressEvent(self, event):         # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.chosen():
            self.session.play_entry(self.chosen()[0])
        elif event.matches(QKeySequence.StandardKey.SelectAll) or not event.text() or event.key() == Qt.Key.Key_Escape:
            super().keyPressEvent(event)
        else:
            event.ignore()                          # no jumping to names: letters are the player's keys

    def dragEnterEvent(self, event):        # noqa: N802
        if event.source() is self:
            super().dragEnterEvent(event)
        else:
            event.ignore()                          # files from outside are the window's matter

    def place_at(self, y: int) -> int:
        """Before which file something dropped here goes."""
        return min(len(self.session.queue), max(0, (y + self.verticalScrollBar().value() + HIGH // 2) // HIGH))

    def dropEvent(self, event):             # noqa: N802
        if event.source() is not self:
            event.ignore()
            return
        event.setDropAction(Qt.DropAction.IgnoreAction)     # the queue moves them itself: Qt must not take rows out
        event.accept()
        self.session.move(self.chosen(), self.place_at(event.position().toPoint().y()))

    # ----- the right-click menu -----
    def open_menu(self, spot) -> QMenu | None:
        chosen = self.chosen()
        if not chosen:
            return None
        session, menu = self.session, QMenu(self)
        menu.aboutToHide.connect(menu.deleteLater)
        order = session.queue.entries
        first, last = order.index(chosen[0]), order.index(chosen[-1])
        menu.addAction(texts.PLAY_NOW, lambda: session.play_entry(chosen[0]))
        menu.addAction(texts.PLAY_NEXT, lambda: session.play_next(chosen)).setEnabled(chosen != [session.current])
        menu.addSeparator()
        menu.addAction(texts.MOVE_UP, lambda: session.move(chosen, first - 1)).setEnabled(first > 0 and not self.entries.looked_for)
        menu.addAction(texts.MOVE_DOWN, lambda: session.move(chosen, last + 2)).setEnabled(last + 1 < len(order) and not self.entries.looked_for)
        menu.addSeparator()
        menu.addAction(texts.SHOW_FILE, lambda: show_file(chosen[0].path, self))
        kind = 'audio' if chosen[0].path.suffix.lower() in _sound_suffixes() else 'video'
        sendto.add_send_menu(menu, session.ctx.bus, 'player', lambda target: self._send(target, chosen), kind=kind)
        menu.addSeparator()
        menu.addAction(texts.REMOVE, lambda: session.remove(chosen))
        menu.popup(self.viewport().mapToGlobal(spot))
        return menu

    def _send(self, target: str, chosen):
        bus = self.session.ctx.bus
        bus.message.emit(sendto.send_files(bus, target, [entry.path for entry in chosen]))


class QueuePanel(QWidget):
    """The list with its line above: how many, add, and a menu with what is needed less often."""

    def __init__(self, session: Session, choose_files, choose_folder):
        super().__init__()
        self.session = session
        self.title, self.count = label(texts.QUEUE, 'name'), label('', 'data')
        self.add = MenuButton(texts.ADD, None, align='right')
        self.add.add_action(texts.CHOOSE_FILES, choose_files)
        self.add.add_action(texts.CHOOSE_FOLDER, choose_folder)
        self.more = key_button('dots-three', texts.MORE, self.show_more, width=30)
        self.menu = QMenu(self)
        self.shuffle = self._choice(texts.SHUFFLE, session.set_shuffle)
        self.repeat = {repeat: self._choice(text, lambda on, repeat=repeat: session.set_repeat(repeat if on else logic.OFF))
                       for repeat, text in ((logic.ALL, texts.REPEAT_ALL), (logic.ONE, texts.REPEAT_ONE))}
        self.folder = self._choice(texts.FOLDER, session.set_folder, texts.FOLDER_TIP)
        self.menu.addSeparator()
        self.menu.addAction(texts.FIND, self.open_find)
        self.menu.addAction(texts.SORT, session.sort)
        self.undo = self.menu.addAction(texts.UNDO, lambda: session.undo())
        self.redo = self.menu.addAction(texts.REDO, lambda: session.undo(1))
        self.menu.addAction(texts.CLEAR, session.clear)
        self.menu.addSeparator()
        self.sleep = self.menu.addMenu(texts.SLEEP)
        self.sleeps = {choice: self._choice(text, lambda _on, choice=choice: session.sleep.choose(choice), menu=self.sleep) for choice, text in (
            *((count, texts.SLEEP_MINUTES.format(count=count)) for count in sleep.MINUTES), (sleep.FILE, texts.SLEEP_FILE), (None, texts.SLEEP_OFF))}
        self.media_keys = self._choice(texts.MEDIA_KEYS, session.set_media_keys, texts.MEDIA_KEYS_TIP)
        self.media_keys.setVisible(session.has_media_keys)
        self.menu.setToolTipsVisible(True)
        self.list = List(session)
        self.find = Line(texts.FIND)
        self.find.hide()
        self.find.textChanged.connect(self._look_for)
        self.find.over.connect(self.close_find)
        self.find.left.connect(lambda: self.find.text().strip() or self._show(self.find, False))
        self.find.down.connect(self._to_list)
        self.find.returnPressed.connect(self._play_found)
        line = QHBoxLayout()
        line.setSpacing(8)
        line.addWidget(self.title)
        line.addWidget(self.count)
        line.addStretch(1)
        line.addWidget(self.add)
        line.addWidget(self.more)
        self.order = label('', 'dim', wrap=True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addLayout(line)
        layout.addWidget(self.find)
        layout.addWidget(self.list, 1)
        layout.addWidget(self.order)
        session.queue_changed.connect(self.refresh)
        session.changed.connect(self.refresh)
        self.refresh()

    def _choice(self, text: str, slot, tip: str = '', menu=None):
        action = (menu or self.menu).addAction(text)
        action.triggered.connect(slot)
        action.setCheckable(True)
        if tip:
            action.setToolTip(tip)
        return action

    # ----- looking for a file -----
    def open_find(self):
        self._show(self.find, True)
        self.find.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.find.selectAll()

    def close_find(self):
        self.find.clear()
        self._show(self.find, False)
        self.list.setFocus()

    def _show(self, part, there: bool):
        if part.isHidden() is there:
            with moves.change(self, lambda: moves.parts(self), duration=motion.QUICK):
                part.setVisible(there)

    def _look_for(self, words: str):
        self.list.look_for(words)
        self.refresh()

    def _to_list(self):
        self.list.setFocus(Qt.FocusReason.TabFocusReason)
        if self.list.entries.shown and not self.list.chosen():
            self.list.choose(self.list.entries.shown[:1])

    def _play_found(self):
        if self.find.text().strip() and self.list.entries.shown:
            self.session.play_entry(self.list.entries.shown[0])

    def show_more(self):
        spot = self.more.rect().bottomRight()
        spot.setX(spot.x() - self.menu.sizeHint().width())
        self.menu.popup(self.more.mapToGlobal(spot))

    def refresh(self):
        queue = self.session.queue
        if not len(queue) and not self.find.isHidden():
            self.find.hide()
            self.find.clear()
        self.count.setText(str(len(queue)))
        self.shuffle.setChecked(queue.shuffle)
        for repeat, action in self.repeat.items():
            action.setChecked(queue.repeat == repeat)
        self.folder.setChecked(self.session.folder)
        self.media_keys.setChecked(self.session.media_keys)
        self.undo.setEnabled(self.session.can_undo(-1))
        self.redo.setEnabled(self.session.can_undo(1))
        stops = self.session.sleep
        for choice, action in self.sleeps.items():
            action.setChecked(choice == stops.choice)
        if self.list.entries.looked_for.strip() and not self.list.entries.shown:
            said = [texts.NOT_FOUND]
        else:
            said = [texts.SHUFFLE] * queue.shuffle + {logic.ALL: [texts.REPEAT_ALL], logic.ONE: [texts.REPEAT_ONE]}.get(queue.repeat, [])
            said += [texts.FOLDER] * self.session.folder
            if stops.choice is not None:
                said.append(texts.STOPS_AFTER if stops.choice == sleep.FILE else texts.STOPS_IN.format(count=stops.minutes))
            if len(queue) > logic.MOST_REMEMBERED:
                said.append(texts.KEEPS.format(count=f'{logic.MOST_REMEMBERED:,}'))
        self.order.setText('. '.join(said))
        self._show(self.order, bool(said))
