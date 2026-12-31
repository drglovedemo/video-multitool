"""The queue: one row per file with a small picture, its name, its length and what is going on with it."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QItemSelection, QItemSelectionModel, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QAbstractItemView, QHBoxLayout, QListView, QMenu, QVBoxLayout, QWidget

from core import motion, moves, sendto
from core.widgets import MenuButton, button, label, show_file

from . import logic, rows, sleep, texts
from .follow import Follower
from .listhead import Times
from .parts import Line, key_button
from .rowbuttons import RowButtons
from .session import Session

def blocks(model, rows) -> QItemSelection:
    """These rows, neighbours as one piece: Qt takes one piece at once, but minutes for thousands of single rows."""
    chosen, first, last = QItemSelection(), None, None
    for row in [*sorted(rows), None]:
        if first is not None and row != last + 1:
            chosen.merge(QItemSelection(model.index(first, 0), model.index(last, 0)), QItemSelectionModel.SelectionFlag.Select)
            first = None
        first, last = row if first is None else first, row
    return chosen


_THROUGH = (Qt.Key.Key_Home, Qt.Key.Key_End, Qt.Key.Key_PageUp, Qt.Key.Key_PageDown)


class List(QListView):
    """Double-click or Enter plays, dragging changes the order, a right click has the rest."""

    def __init__(self, session: Session):
        super().__init__()
        self.session = session
        self.entries = rows.Entries(session, self)
        self.setModel(self.entries)
        self.setItemDelegate(rows.Row(session, self))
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
        self.follower = Follower(self, session)
        self.keys = RowButtons(self)
        session.queue_changed.connect(self._new_order)
        session.rows_changed.connect(self._other_rows)
        session.changed.connect(self.viewport().update)
        for news in (session.entry_changed, session.pictured):
            news.connect(self._entry_changed)

    @property
    def high(self) -> int:
        """px: a row."""
        return rows.HIGH[self.session.row_height]

    def shows_focus(self) -> bool:
        return self.hasFocus() and self.window().testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)

    # ----- what is chosen -----
    def chosen(self) -> list:
        places = sorted(index.row() for index in self.selectedIndexes())
        return [self.entries.shown[row] for row in places if row < len(self.entries.shown)]

    def choose(self, entries):
        places = sorted(self.entries.place[entry] for entry in set(entries) if entry in self.entries.place)
        self.selectionModel().clear()
        if places:
            self.selectionModel().select(blocks(self.entries, places), QItemSelectionModel.SelectionFlag.ClearAndSelect)
            self.selectionModel().setCurrentIndex(self.entries.index(places[0]), QItemSelectionModel.SelectionFlag.NoUpdate)

    def _new_order(self):
        self._show_anew(lambda: self.verticalScrollBar().value())

    def _other_rows(self):
        """Compact or roomy: the same file stays at the top."""
        top = max(0, self.indexAt(self.viewport().rect().topLeft()).row())
        self._show_anew(lambda: top * self.high)

    def _show_anew(self, where):
        chosen, where = self._before, where()
        with self.follower.own(), moves.change(self, lambda: moves.rows_in_sight(self, lambda row: id(self.entries.shown[row]))):
            self.entries.beginResetModel()
            self.entries.show(self.entries.fresh())
            self.entries.endResetModel()
            self.executeDelayedItemsLayout()                    # else the bar still ends where the list ended before
            self.choose(chosen)
            self.verticalScrollBar().setValue(where)
        self.follower.look()

    def look_for(self, words: str):
        """Only the files with these words in their names, titles or artists; all of them without any."""
        self.entries.looked_for = words
        self.setDragEnabled(not words.strip())      # between which files something is dropped cannot be seen now
        self._new_order()

    def selectionChanged(self, chosen, gone):      # noqa: N802
        super().selectionChanged(chosen, gone)
        self._before = set(self.chosen())           # by the time the queue has changed, rows mean other files

    _before: set = set()

    def _entry_changed(self, entry):
        if entry in self.entries.place:
            self.update(self.entries.index(self.entries.place[entry]))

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
        return min(len(self.session.queue), max(0, (y + self.verticalScrollBar().value() + self.high // 2) // self.high))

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
        menu.addAction(texts.FILE_INFO, lambda: session.inform(chosen[0]))
        kind = 'audio' if chosen[0].sound else 'video'
        sendto.add_send_menu(menu, session.ctx.bus, 'player', lambda target: self._send(target, chosen), kind=kind)
        menu.addSeparator()
        menu.addAction(texts.REMOVE, lambda: session.remove(chosen))
        menu.popup(self.viewport().mapToGlobal(spot))
        return menu

    def _send(self, target: str, chosen):
        bus = self.session.ctx.bus
        bus.message.emit(sendto.send_files(bus, target, [entry.path for entry in chosen]))


class QueuePanel(QWidget):
    """The list with the lines above it: add, a menu with what is needed less often, and how long the queue is."""

    def __init__(self, session: Session, choose_files, choose_folder):
        super().__init__()
        self.session = session
        self.title, self.times = label(texts.QUEUE, 'name'), Times(session)
        self.add = MenuButton(texts.ADD, None, align='right')
        self.add.add_action(texts.CHOOSE_FILES, choose_files)
        self.add.add_action(texts.CHOOSE_FOLDER, choose_folder)
        self.add.menu.addSeparator()
        self._usual = len(self.add.menu.actions())
        self.add.menu.aboutToShow.connect(self.fill_folders)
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
        self.keep_list = self.menu.addAction(texts.SAVE_LIST, self.ask_name)
        self.menu.addSeparator()
        self.compact = self._choice(texts.COMPACT, lambda on: session.set_row_height(logic.COMPACT if on else logic.ROOMY))
        self.menu.addSeparator()
        self.sleep = self.menu.addMenu(texts.SLEEP)
        self.sleeps = {choice: self._choice(text, lambda _on, choice=choice: session.sleep.choose(choice), menu=self.sleep) for choice, text in (
            *((count, texts.SLEEP_MINUTES.format(count=count)) for count in sleep.MINUTES), (sleep.FILE, texts.SLEEP_FILE), (None, texts.SLEEP_OFF))}
        self.media_keys = self._choice(texts.MEDIA_KEYS, session.set_media_keys, texts.MEDIA_KEYS_TIP)
        self.media_keys.setVisible(session.has_media_keys)
        self.menu.setToolTipsVisible(True)
        self.list = List(session)
        self.locate = key_button('crosshair', texts.LOCATE, self.go_to_playing, width=30)
        self.locate.hide()
        self.list.follower.away.connect(lambda away: moves.show(self.locate, away))
        self.find = Line(texts.FIND)
        self.found = label('', 'data')
        inside = QHBoxLayout(self.find)
        inside.setContentsMargins(0, 0, 10, 0)
        inside.addStretch(1)
        inside.addWidget(self.found)
        self.find.hide()
        self.find.textChanged.connect(self._look_for)
        self.find.over.connect(self.close_find)
        self.find.left.connect(lambda: self.find.text().strip() or self._show(self.find, False))
        self.find.down.connect(self._to_list)
        self.find.returnPressed.connect(self._play_found)
        line = QHBoxLayout()
        line.setSpacing(8)
        line.addWidget(self.title)
        line.addStretch(1)
        line.addWidget(self.locate)
        line.addWidget(self.add)
        line.addWidget(self.more)
        self.order = label('', 'dim', wrap=True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addLayout(line)
        layout.addWidget(self.times)
        layout.addWidget(self._name_line())
        layout.addWidget(self.find)
        layout.addWidget(self.list, 1)
        layout.addWidget(self.order)
        session.queue_changed.connect(self.refresh)
        session.changed.connect(self.refresh)
        session.rows_changed.connect(self.refresh)
        self.refresh()

    # ----- the menus -----
    def fill_folders(self):
        """The folders opened lately, under the two ways to add something."""
        menu = self.add.menu
        for action in menu.actions()[self._usual:]:
            menu.removeAction(action)
        names = [Path(folder).name or folder for folder in self.session.folders]
        for folder, name in zip(self.session.folders, names):
            twice = names.count(name) > 1 and Path(folder).parent.name
            self.add.add_action(f'{name} ({Path(folder).parent.name})' if twice else name,
                                lambda _checked=False, folder=folder: self.session.add([folder]), folder)

    def _name_line(self) -> QWidget:
        """Where the name of a playlist is written; there only while it is."""
        self.naming, self.name = QWidget(), Line(texts.LIST_NAME)
        self.name.over.connect(lambda: self._show(self.naming, False))
        self.name.returnPressed.connect(self._keep_list)
        line = QHBoxLayout(self.naming)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(8)
        line.addWidget(self.name, 1)
        line.addWidget(button(texts.SAVE, self._keep_list, 'outlined'))
        self.naming.hide()
        return self.naming

    def ask_name(self):
        current = self.session.current or self.session.queue.entries[0]
        self.name.setText(current.path.parent.name)
        self.name.selectAll()
        self._show(self.naming, True)
        self.name.setFocus()

    def _keep_list(self):
        if self.name.text().strip() and len(self.session.queue):
            self.session.save_list(self.name.text())
            self._show(self.naming, False)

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

    def go_to_playing(self):
        """Out of a search that hides it, too."""
        if self.session.current is not None:
            if self.session.current not in self.list.entries.place:
                self.find.clear()
            self.list.follower.go()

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
        if not len(queue):
            self.naming.hide()
        shown = self.list.entries
        self.found.setText(texts.FOUND.format(count=f'{len(shown.shown):,}', total=f'{len(queue):,}') if shown.looked_for.strip() else '')
        self.keep_list.setEnabled(len(queue) > 0)
        self.compact.setChecked(self.session.row_height == logic.COMPACT)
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
