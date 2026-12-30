"""The image converter page: a command line, the list of pictures, and the settings at the side.

Reading the list and converting are jobs; the originals are only read.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QSize, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QHBoxLayout, QHeaderView, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from core import intake, media, moves, parallel, safety, theme, words
from core.errors import Cancelled, MultitoolError
from core.jobs import FAILED
from core.latest import Latest
from core.result import ResultRow
from core.shortlabel import ShortLabel
from core.stepper import Stepper
from core.widgets import EmptyHint, MenuButton, Segmented, add_shortcut, button, label, page, set_action

from . import convert, crowd, shapes, texts
from .framer import Framer

DEFAULTS = {'format': 'jpg', 'level': 'good', 'shape': '', 'side': 0, 'other_side': 1600, 'limit': 0, 'other_limit': 800}
SIDES = (0, 3840, 2560, 1920, 1280, 800)
LIMITS = (0, 10_000, 5_000, 2_000, 1_000, 500, 200)         # KB
OTHER = -1                                                  # "another …" in the two menus
SIDE_RANGE = (16, 30_000)
LIMIT_RANGE = (10, 1_000_000)
PANEL = 300                                                 # px
NAME, PIXELS, SIZE, RESULT = range(4)
# a menu button lays itself out right to left (its arrow comes after the words), which would turn a plain "left" round
LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignAbsolute
WIDEST = {PIXELS: '00000 × 00000', SIZE: '000.0 MB'}       # what the narrow columns must hold
CELL = 24                                                   # px around the words in a cell
ROW_HIGH = 26
PREVIEW = 1200                                              # px: the longest side of the picture in the frame
PREVIEWS = 8                                                # kept, so going back to a picture shows it at once


def usable(saved: dict) -> dict:
    values = dict(DEFAULTS, **saved)
    allowed = {'format': tuple(convert.FORMATS), 'level': convert.LEVELS, 'shape': ('', *shapes.SHAPES), 'side': (*SIDES, OTHER),
               'limit': (*LIMITS, OTHER)}
    for key, choices in allowed.items():
        if values[key] not in choices:
            values[key] = DEFAULTS[key]
    for key, (least, most) in (('other_side', SIDE_RANGE), ('other_limit', LIMIT_RANGE)):
        if type(values[key]) is not int or not least <= values[key] <= most:
            values[key] = DEFAULTS[key]
    return values


def limit_words(kilobytes: int) -> str:
    if kilobytes == OTHER:
        return texts.OTHER_LIMIT
    return words.size(kilobytes * 1000) if kilobytes else texts.NO_LIMIT


def shape_words(key: str) -> str:
    return texts.SHAPES[key] if key else texts.OWN_SHAPE


def side_words(side: int) -> str:
    if side == OTHER:
        return texts.OTHER_SIDE
    return texts.LONGEST.format(side=side) if side else texts.AS_IS


@dataclass
class Row:
    path: Path
    item: QTreeWidgetItem
    info: convert.Info | None = None
    result: convert.Result | None = None
    made_with: convert.Options | None = None        # the choices of the result
    made: dict = field(default_factory=dict)        # Options -> the result with these choices
    problem: str = ''
    place: float = shapes.MIDDLE                     # which part of it stays when it is cut to a shape
    working: bool = False


class Told(QObject):
    """What the jobs' threads tell the page."""

    found = Signal(object)              # paths new to the list
    read = Signal(object, object)       # path, Info or the words of a problem
    started = Signal(object, int, int)  # path, its number, how many
    made = Signal(object, object)       # path, Result
    failed = Signal(object, str)


class Menu(MenuButton):
    """A choice out of a menu; ``value()`` is the chosen key."""

    def __init__(self, choices, value, words_of, name: str, chosen):
        super().__init__('', role='menu')
        self.setProperty('words', 'true')
        self.words_of, self.name_, self.chosen = words_of, name, chosen
        self.choices = {}
        for choice in choices:
            action = self.add_action(words_of(choice), lambda _checked=False, choice=choice: self.choose(choice))
            action.setCheckable(True)
            self.choices[choice] = action
        self.value_ = value
        self._show()

    def value(self):
        return self.value_

    def choose(self, value):
        self.value_ = value
        self._show()
        self.chosen(value)

    def _show(self):
        self.setText(self.words_of(self.value_))
        self.setAccessibleName(f'{self.name_}: {self.words_of(self.value_)}')
        for choice, action in self.choices.items():
            action.setChecked(choice == self.value_)


class ImagesPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        values = usable(ctx.settings.section('images', DEFAULTS))
        self.rows: dict[Path, Row] = {}
        self.job = None
        self.converting = False
        self.reading = 0
        self.note = ''                  # what the last adding or converting came to
        self.note_bad = False
        self.files: list[Path] = []     # made by the last converting
        self.failed = 0
        self._framed_now = None                     # what of them the frame shows
        self.previews: dict[Path, object] = {}      # path -> the small picture, or the words of a problem
        self.looker = Latest(lambda path, _cancel: convert.preview(path, PREVIEW), self._looked, self)
        self.told = Told(self)
        self.told.found.connect(self._found)
        self.told.read.connect(self._read)
        self.told.started.connect(self._started)
        self.told.made.connect(self._made)
        self.told.failed.connect(self._failed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._command(values))
        body = QHBoxLayout()
        body.setContentsMargins(theme.SIDE, 8, theme.SIDE, 14)
        body.setSpacing(28)
        left = QVBoxLayout()
        left.setSpacing(10)
        left.addWidget(self._list(), 2)
        left.addWidget(self._framing(), 3)
        self.state = ResultRow(ctx.bus, 'images', room=theme.KEY)
        left.addWidget(self.state)
        body.addLayout(left, 1)
        body.addWidget(self._side(values))
        layout.addLayout(body, 1)
        self._refresh()

    # ----- the parts -----
    def _command(self, values: dict) -> QWidget:
        line_widget = QWidget()
        line = QHBoxLayout(line_widget)
        line.setContentsMargins(theme.SIDE, 16, theme.SIDE, 8)
        line.setSpacing(0)
        self.add = button(texts.ADD, self.choose_files, 'line')
        self.clear = button(texts.CLEAR, self.clear_list)
        self.formats = Segmented(list(texts.FORMATS.items()), values['format'], big=True)
        for key, item in self.formats.buttons.items():
            item.setToolTip(texts.FORMAT_TIPS[key])
        self.main = button(texts.CONVERT_NONE, self.press, 'main')
        line.addWidget(self.add)
        line.addSpacing(8)
        line.addWidget(self.clear)
        line.addStretch(1)
        line.addSpacing(12)
        line.addWidget(self.formats)
        line.addSpacing(12)
        line.addWidget(self.main)
        add_shortcut(self, 'Ctrl+O', self.choose_files, shown_on=self.add)
        add_shortcut(self, 'Ctrl+S', self.start, what=texts.JOB_CONVERT)
        self.formats.on_change(lambda value: self._chose('format', value))
        return line_widget

    def _list(self) -> QTreeWidget:
        tree = self.tree = QTreeWidget()
        tree.setColumnCount(4)
        tree.setHeaderLabels([texts.COLUMNS[key] for key in ('name', 'pixels', 'size', 'result')])
        tree.setRootIsDecorated(False)
        tree.setUniformRowHeights(True)
        tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        tree.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        tree.setAccessibleName(texts.LIST_NAME)
        header = tree.header()
        header.setStretchLastSection(False)
        header.setSectionsMovable(False)
        header.setSectionResizeMode(NAME, QHeaderView.ResizeMode.Stretch)
        figures = tree.fontMetrics()
        for column, sample in WIDEST.items():
            title = tree.headerItem().text(column)
            tree.headerItem().setTextAlignment(column, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
            header.resizeSection(column, max(figures.horizontalAdvance(sample), figures.horizontalAdvance(title)) + CELL)
        header.setSectionResizeMode(RESULT, QHeaderView.ResizeMode.Stretch)
        EmptyHint(tree, texts.DROP, texts.DESCRIPTION)
        tree.itemSelectionChanged.connect(self._refresh)
        add_shortcut(tree, 'Delete', self.remove_selected, what=texts.REMOVE)
        return tree

    def _framing(self) -> QWidget:
        """Under the list while a shape is chosen: one picture with the frame of what stays."""
        self.framing = QWidget()
        box = QVBoxLayout(self.framing)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(6)
        line = QHBoxLayout()
        line.setSpacing(16)
        self.framed_name = ShortLabel()
        self.framed_hint = label('', 'dim')
        line.addWidget(self.framed_name, 1)
        line.addWidget(self.framed_hint)
        box.addLayout(line)
        self.framer = Framer()
        self.framer.placed.connect(self._placed)
        box.addWidget(self.framer, 1)
        self.framing.hide()
        return self.framing

    def _side(self, values: dict) -> QWidget:
        side = QWidget()
        side.setFixedWidth(PANEL)
        box = QVBoxLayout(side)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(6)
        self.quality_name = label(texts.QUALITY, 'dim')
        self.level = Segmented(list(texts.LEVELS.items()), values['level'])
        self.exact = label(texts.EXACT, wrap=True)
        box.addWidget(self.quality_name)
        box.addWidget(self.level, 0, Qt.AlignmentFlag.AlignLeft)
        box.addWidget(self.exact)
        box.addSpacing(10)
        box.addWidget(label(texts.SHAPE, 'dim'))
        self.shape = Menu(('', *shapes.SHAPES), values['shape'], shape_words, texts.SHAPE, lambda value: self._chose('shape', value))
        box.addWidget(self.shape, 0, LEFT)
        box.addSpacing(10)
        box.addWidget(label(texts.RESIZE, 'dim'))
        self.side = Menu((*SIDES, OTHER), values['side'], side_words, texts.RESIZE, lambda value: self._chose('side', value))
        box.addWidget(self.side, 0, LEFT)
        self.other_side = self._stepper(SIDE_RANGE, ' px', values['other_side'], texts.SIDE_NAME, 'other_side')
        box.addWidget(self.other_side, 0, Qt.AlignmentFlag.AlignLeft)
        box.addSpacing(10)
        box.addWidget(label(texts.LIMIT, 'dim'))
        self.limit = Menu((*LIMITS, OTHER), values['limit'], limit_words, texts.LIMIT,
                          lambda value: self._chose('limit', value))
        box.addWidget(self.limit, 0, LEFT)
        self.other_limit = self._stepper(LIMIT_RANGE, ' KB', values['other_limit'], texts.LIMIT_NAME, 'other_limit')
        box.addWidget(self.other_limit, 0, Qt.AlignmentFlag.AlignLeft)
        box.addSpacing(14)
        self.flatten = label(texts.FLATTEN, 'warning', wrap=True)
        box.addWidget(self.flatten)
        box.addWidget(label(texts.KEPT, 'dim', wrap=True))
        box.addStretch(1)
        self.level.on_change(lambda value: self._chose('level', value))
        return side

    def _stepper(self, limits, suffix: str, value: int, name: str, key: str) -> Stepper:
        stepper = Stepper()
        stepper.setRange(*limits)
        stepper.setSuffix(suffix)
        stepper.box.setMinimumWidth(120)
        stepper.setValue(value)
        stepper.setAccessibleName(name)
        stepper.valueChanged.connect(lambda number: self._chose(key, number))
        return stepper

    # ----- the list -----
    def choose_files(self):
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('image',))))
        chosen, _ = QFileDialog.getOpenFileNames(self, texts.CHOOSE_TITLE, '',
                                                 f'{texts.PICTURES} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.accept_files(chosen)

    def accept_files(self, paths) -> None:
        """Pictures and folders for the list; also while it converts. They are looked at in the background."""
        listed = set(self.rows)

        def read(job):
            taken = intake.take(paths, ('image',))
            fresh = [path for path in taken.files if path not in listed]
            self.told.found.emit(fresh)
            for path in fresh:
                job.token.check()
                try:
                    self.told.read.emit(path, convert.info(path))
                except MultitoolError as error:
                    self.told.read.emit(path, str(error))
            if not taken.files:
                return '', taken.nothing()
            return texts.ADDED.format(count=len(fresh)) if fresh else texts.ADDED_NONE, taken.note()
        self.reading += 1
        self.ctx.jobs.submit(texts.JOB_ADD, texts.TITLE, read, on_done=self._all_read, ask_before_close=False)

    def _rows_moving(self):
        """The lines of the list glide to their places."""
        return moves.change(self.tree, lambda: moves.rows_in_sight(self.tree, lambda row: id(self.tree.topLevelItem(row))))

    def _found(self, paths: list):
        with self._rows_moving():
            self._put_in(paths)
        self._refresh()

    def _put_in(self, paths: list):
        for path in paths:
            if path in self.rows:
                continue
            item = QTreeWidgetItem([path.name, texts.READING, '', ''])
            item.setToolTip(NAME, str(path))
            item.setData(NAME, Qt.ItemDataRole.UserRole, str(path))
            item.setSizeHint(NAME, QSize(0, ROW_HIGH))
            for column in (PIXELS, SIZE):
                item.setTextAlignment(column, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.tree.addTopLevelItem(item)
            self.rows[path] = Row(path, item)

    def _read(self, path, answer):
        row = self.rows.get(path)
        if row is None:
            return
        if isinstance(answer, str):
            row.problem = answer
        else:
            row.info = answer
        self._show_row(row)
        self._refresh()

    def _all_read(self, said):
        self.reading -= 1
        if said is not None and not self.converting:
            self.note, self.note_bad = ' '.join(filter(None, said)), not said[0]
        self._refresh()

    def clear_list(self):
        if self.converting:
            return
        with self._rows_moving():
            self.tree.clear()
            self.rows.clear()
        self.previews.clear()
        self.note, self.files = '', []
        self._refresh()

    def remove_selected(self):
        if self.converting:
            return
        with self._rows_moving():
            for item in self.tree.selectedItems():
                self.rows.pop(Path(item.data(NAME, Qt.ItemDataRole.UserRole)), None)
                self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(item))
        self.note = ''
        self._refresh()

    def _show_row(self, row: Row, waiting: bool = False):
        item = row.item
        if row.info is not None:
            item.setText(PIXELS, texts.PIXELS.format(width=row.info.width, height=row.info.height))
            item.setText(SIZE, words.size(row.info.size))
        else:
            item.setText(PIXELS, '')
        if row.working:
            said = texts.WORKING
        elif row.result is not None:
            notes = ', '.join(texts.NOTES[note].format(width=row.result.width, height=row.result.height)
                              for note in row.result.notes)
            said = (texts.DONE_NOTES if notes else texts.DONE).format(size=words.size(row.result.size), notes=notes)
        elif row.problem:
            said = texts.FAILED
        else:
            said = texts.WAITING if waiting else ''
        item.setText(RESULT, said)
        item.setToolTip(RESULT, row.problem or said)
        failed = bool(row.problem) and not row.working and row.result is None
        item.setForeground(RESULT, QColor(theme.PALETTE['warning' if failed else 'text']))

    # ----- choices -----
    def _chose(self, name: str, value):
        self.ctx.settings.update_section('images', **{name: value})
        self._show_made()
        self._refresh()

    def _show_made(self):
        for row in self.rows.values() if not self.converting else ():
            options = self.options_of(row)
            if options in row.made and row.made_with != options:        # made with these choices before: that one is shown again
                row.result, row.problem, row.made_with = row.made[options], '', options
                self._show_row(row)

    def options(self) -> convert.Options:
        side = self.side.value()
        limit = self.limit.value()
        return convert.Options(format=self.formats.value(), level=self.level.value(),
                               shape=self.shape.value(),
                               side=self.other_side.value() if side == OTHER else side,
                               limit=1000 * (self.other_limit.value() if limit == OTHER else limit))

    def options_of(self, row: Row) -> convert.Options:
        """The choices for one picture: with its own frame, and without a shape when it has that one already."""
        options = self.options()
        if row.info is None or shapes.part((row.info.width, row.info.height), options.shape) is None:
            return replace(options, shape='')
        return replace(options, place=row.place)

    # ----- the frame of what stays -----
    def framed(self) -> Row | None:
        """The picture under the list: the chosen one, or the first."""
        chosen = [self.rows.get(Path(item.data(NAME, Qt.ItemDataRole.UserRole))) for item in self.tree.selectedItems()]
        return next((row for row in (*chosen, *self.rows.values()) if row is not None and row.info is not None), None)

    def _show_framed(self):
        row = self.framed() if self.shape.value() else None
        if self.framing.isHidden() is (row is not None):
            with moves.change(self, lambda: moves.parts(self)):
                self.framing.setVisible(row is not None)
        if row is None:
            self.looker.forget()
            return
        self.framed_name.set_words(row.path.name)
        self.framer.show_frame((row.info.width, row.info.height), self.shape.value(), row.place)
        self.framer.setEnabled(not self.converting)
        seen = self.previews.get(row.path)
        if isinstance(seen, str):
            self.framed_hint.setText(seen)
        else:
            self.framed_hint.setText(texts.READING if seen is None else
                                     texts.FRAME_DRAG if self.framer.movable() else texts.FRAME_FITS)
        if self._framed_now is not seen or seen is None:
            self._framed_now = seen
            self.framer.show_picture(None if isinstance(seen, str) else seen)
        if seen is None and self.looker.wanted != (row.path,):
            self.looker.ask(row.path)

    def _looked(self, path, answer):
        if isinstance(answer, Exception) and not isinstance(answer, MultitoolError):
            self.ctx.log(f'Showing a picture failed: {type(answer).__name__}')
            answer = texts.NOT_READABLE.format(name=path.name)
        while len(self.previews) >= PREVIEWS:
            self.previews.pop(next(iter(self.previews)))
        self.previews[path] = str(answer) if isinstance(answer, Exception) else answer
        self._show_framed()

    def _placed(self, place: float):
        row = self.framed()
        if row is not None:
            row.place = place
            self._show_made()
            self._refresh()

    # ----- converting -----
    def saving(self) -> bool:
        return self.converting

    def ready(self) -> list[Row]:
        return [row for row in self.rows.values() if row.info is not None]

    def pending(self) -> list[Row]:
        """What a press of the button makes: all but the pictures that are made with these very choices and still there."""
        ready = [(row, self.options_of(row)) for row in self.ready()]
        todo = [row for row, options in ready if options not in row.made]
        return todo or [row for row, options in ready if not row.made[options].path.exists()]

    def press(self):
        if self.converting:
            self.job.cancel()
        else:
            self.start()

    def start(self):
        rows = self.pending()
        if self.converting or self.reading or not rows:
            return
        options, root = [self.options_of(row) for row in rows], safety.output_folder()
        paths, pixels = [row.path for row in rows], [row.info.width * row.info.height for row in rows]
        for row, chosen in zip(rows, options):
            row.result, row.problem, row.made_with = None, '', chosen
            row.made.pop(chosen, None)
            self._show_row(row, waiting=True)
        self.failed = 0
        self.files, self.note = [], ''

        def work(job):
            guard, many = self.ctx.guard(root), crowd.Crowd()
            order = parallel.NameOrder([convert.name_of(path, chosen) for path, chosen in zip(paths, options)])
            over = parallel.Progress(len(paths), job.report)

            def one(index: int, path: Path):
                try:
                    with many.place(index, pixels[index]):
                        job.token.check()
                        self.told.started.emit(path, index + 1, len(paths))
                        self.told.made.emit(path, convert.convert(guard, path, options[index], job.token.check,
                                                                  order.turn(index)))
                except Cancelled:
                    raise
                except MultitoolError as error:
                    self.told.failed.emit(path, str(error))
                except Exception as error:          # one odd file must not stop the others
                    job.log(type(error).__name__)
                    self.told.failed.emit(path, texts.UNEXPECTED.format(name=path.name))
                finally:
                    order.finish(index)
                    over.set(index, 100)            # no name: it would stay in the bottom bar
            parallel.run_all(one, paths, workers=crowd.workers(), cancel=job.token)
            job.token.check()
            return len(paths)
        self.converting = True
        self.job = self.ctx.jobs.submit(texts.JOB_CONVERT, texts.TITLE, work, on_done=self._over)
        self._refresh()

    def _started(self, path, number: int, count: int):
        self.ctx.bus.status.emit('images', texts.STATUS.format(number=number, count=count))
        row = self.rows.get(path)
        if row is not None:
            row.working = True
            self._show_row(row)

    def _made(self, path, result):
        self.files.append(result.path)
        row = self.rows.get(path)
        if row is not None:
            row.working, row.result = False, result
            row.made[row.made_with] = result
            self._show_row(row)

    def _failed(self, path, problem: str):
        self.failed += 1
        row = self.rows.get(path)
        if row is not None:
            row.working, row.problem = False, problem
            self._show_row(row)

    def _over(self, result):
        self.converting = False
        self.ctx.bus.status.emit('images', '')
        for row in self.rows.values():
            row.working = False
            self._show_row(row)
        if result is None and self.job.state == FAILED:
            self.note, self.note_bad = self.job.error, True
        elif result is None:
            self.note, self.note_bad = texts.STOPPED.format(count=len(self.files)), False
        elif self.failed:
            self.note, self.note_bad = texts.SOME_FAILED.format(count=len(self.files), failed=self.failed), True
        else:
            self.note, self.note_bad = self._done(), False
        self._refresh()

    def _done(self) -> str:
        return texts.ALL_DONE_ONE if len(self.files) == 1 else texts.ALL_DONE.format(count=len(self.files))

    def changeEvent(self, event):               # noqa: N802 (Qt's name)
        """Back from another program: a converted file may be gone, and its picture can be converted again."""
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and hasattr(self, 'state') and self.isActiveWindow() and self.rows:
            self._refresh()

    def _selected(self) -> Row | None:
        items = self.tree.selectedItems()
        return self.rows.get(Path(items[0].data(NAME, Qt.ItemDataRole.UserRole))) if len(items) == 1 else None

    # ----- what is shown -----
    @moves.gliding(lambda self: [part.parentWidget() for part in (self.main, self.flatten)] + [self.state])
    def _refresh(self):
        format_ = self.formats.value()
        lossy = format_ != 'png'
        self.quality_name.setVisible(lossy)
        self.level.setVisible(lossy)
        self.exact.setVisible(not lossy)
        self.other_side.setVisible(self.side.value() == OTHER)
        self.other_limit.setVisible(self.limit.value() == OTHER)
        self._show_framed()
        ready = self.ready()
        self.flatten.setVisible(format_ not in convert.ALPHA_FORMATS and any(row.info.see_through for row in ready))
        count = 0 if self.converting else len(self.pending())
        if self.converting:
            text = texts.STOP
        else:
            text = (texts.CONVERT_NONE if not count else texts.CONVERT_ONE if count == 1 else
                    texts.CONVERT_MANY.format(count=count))
        set_action(self.main, self.converting)
        self.main.setText(text)
        self.main.setAccessibleName(text)
        self.main.setEnabled(self.converting or (count > 0 and not self.reading))
        self.main.setToolTip(texts.CONVERTED if ready and not count and not self.converting else '')
        self.clear.setEnabled(bool(self.rows) and not self.converting)
        row = self._selected()
        if row is not None and row.problem:
            done = self.files if self.note and not self.converting else []       # what the others came to stays, with its buttons
            self.state.say(f'{row.problem} {self._done()}' if done else row.problem, done, sign='warning')
        elif row is not None and row.result is not None:
            self.state.say(row.result.path.name, [row.result.path])
        elif self.note and not self.converting:
            self.state.say(self.note, self.files, sign='warning' if self.note_bad else 'check')
        else:
            self.state.say('')

    # ----- the page as a whole -----
    def shutdown(self):
        self.looker.stop()
