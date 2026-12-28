"""The form for the details of a video, or of several at once. It holds what was typed; saving is done elsewhere."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QScrollArea, QVBoxLayout, QWidget

from core import tags, theme
from core.errors import MultitoolError, any_file_problem
from core.tags import save
from core.widgets import button, label

from . import texts
from .parts import CoverView, Sign, fitted

COVER_SIDE = 96                 # px
WORDS = ('title', 'show', 'season', 'episode', 'year')
TOGETHER = ('show', 'season', 'year')            # what several videos can have in common
PAUSE_MS = 700                  # so long nothing was typed: then a value that cannot be stored is said, not at its first figure


def scrolled(inside: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.setWidget(inside)
    return area


class Form(QWidget):
    changed = Signal()              # something was typed or chosen
    copy = Signal()
    original = Signal()

    def __init__(self):
        super().__init__()
        self._first: dict[str, str] = {}        # what each box said at the start
        self._cover, self._new_cover, self._cover_changed, self._pictures = None, None, False, 0
        self._filling, self._several = False, 0
        self._pause = QTimer(self)
        self._pause.setSingleShot(True)
        self._pause.setInterval(PAUSE_MS)
        self._pause.timeout.connect(self.check)
        inside = QWidget()
        column = QVBoxLayout(inside)
        column.setContentsMargins(theme.SIDE, 10, theme.SIDE, 10)
        column.setSpacing(10)
        self.note = label('', 'dim', wrap=True)
        column.addWidget(self.note)
        column.addLayout(self._boxes())
        column.addLayout(self._cover_line())
        column.addStretch(1)
        around = QVBoxLayout(self)
        around.setContentsMargins(0, 0, 0, 0)
        around.setSpacing(0)
        self.area = scrolled(inside)
        around.addWidget(self.area, 1)
        self.problem = Sign()                   # below the boxes, not among them: it must be seen in a small window too
        self.heed = Sign(None)                  # what saving does that one would not expect
        self.heed.hide()
        said = QVBoxLayout()
        said.setSpacing(8)
        said.setContentsMargins(theme.SIDE, 8, theme.SIDE, 0)
        said.addWidget(self.heed)
        said.addWidget(self.problem)
        around.addLayout(said)
        around.addLayout(self._keys())

    def _boxes(self) -> QGridLayout:
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(4)
        self.boxes: dict[str, QLineEdit] = {}
        self.names = {}
        places = {'title': (0, 0, 3), 'show': (3, 0, 3), 'season': (6, 0, 1), 'episode': (6, 1, 1), 'year': (6, 2, 1)}
        self.wrong: dict[str, Sign] = {}        # what is wrong with a box, right under it; the figures share a line
        for name in WORDS:
            row, column, wide = places[name]
            words, box = label(texts.FIELDS[name], 'dim'), QLineEdit()
            words.setBuddy(box)
            box.setAccessibleName(texts.FIELDS[name])
            if name in ('season', 'episode', 'year'):
                box.setProperty('role', 'figures')
                box.setMaxLength(4)
            box.textChanged.connect(lambda _text, name=name: self._typed(name))
            box.editingFinished.connect(self.check)
            grid.addWidget(words, row, column, 1, wide)
            grid.addWidget(box, row + 1, column, 1, wide)
            self.boxes[name], self.names[name] = box, words
            if column == 0:
                line = Sign(None)
                line.hide()
                grid.addWidget(line, row + 2, 0, 1, 3)
            self.wrong[name] = line
        for row in (1, 4):
            grid.setRowMinimumHeight(row, 34)
        return grid

    def _cover_line(self) -> QVBoxLayout:
        column = QVBoxLayout()
        column.setSpacing(4)
        line = QHBoxLayout()
        line.setSpacing(12)
        self.cover = CoverView(COVER_SIDE)
        beside = QVBoxLayout()
        beside.setSpacing(4)
        self.names['cover'] = label(texts.FIELDS['cover'], 'dim')
        self.choose = button(texts.CHOOSE_PICTURE, self.choose_cover, 'outlined')
        self.take_out = button(texts.TAKE_OUT, lambda: self.set_cover(None), 'outlined')
        for part in (self.choose, self.take_out):
            beside.addWidget(part, 0, Qt.AlignmentFlag.AlignLeft)
        beside.addStretch(1)
        line.addWidget(self.cover, 0, Qt.AlignmentFlag.AlignTop)
        line.addLayout(beside, 1)
        self.wrong['cover'] = Sign(None)
        self.wrong['cover'].hide()
        column.addWidget(self.names['cover'])
        column.addLayout(line)
        column.addWidget(self.wrong['cover'])
        return column

    def _keys(self) -> QHBoxLayout:
        line = QHBoxLayout()
        line.setContentsMargins(theme.SIDE, 8, theme.SIDE, theme.SIDE - 4)
        line.setSpacing(8)
        self.save_original = button(texts.SAVE_ORIGINAL, self.original.emit, 'line')
        self.save_copy = button(texts.SAVE_COPY, self.copy.emit, 'main')
        if not save.TO_ORIGINALS:
            self.save_original.hide()
        line.addWidget(self.save_original)
        line.addStretch(1)
        line.addWidget(self.save_copy)
        return line

    # ----- filling it -----
    def fill(self, opened, draft: dict | None = None):
        """The file's details, with what was typed before (``draft``) in their place."""
        self._filling, self._several = True, 0
        details, draft, kind = opened.details, draft or {}, {'mp4': 'MP4', 'mov': 'MOV', 'mkv': 'MKV', 'webm': 'WebM',
                                                             'avi': 'AVI', '': ''}[opened.kind]
        for name, box in self.boxes.items():
            value = getattr(details, name)
            self._first[name] = '' if value is None else str(value)[:10 if name == 'year' else None]
            box.setMaxLength(10 if name == 'year' and len(self._first[name]) > 4 else 4 if name in ('season', 'episode', 'year') else 1000)
            box.setText(draft.get(name, self._first[name]))
            box.setCursorPosition(0)
            box.setPlaceholderText('')
            can = name in opened.holds
            box.setEnabled(can)
            box.setToolTip('' if can else texts.CANNOT_HOLD.format(kind=kind))
        self._cover, self._cover_changed = details.cover, 'cover' in draft
        self._new_cover = draft.get('cover', details.cover)
        self._shown_cover, self._pictures = opened.cover, opened.pictures
        self.choose.setEnabled('cover' in opened.holds)
        self.choose.setToolTip('' if 'cover' in opened.holds else texts.CANNOT_HOLD.format(kind=kind))
        self.note.setVisible(len(opened.holds) < len(tags.FIELDS))
        self.note.setText(texts.ONLY_SOME.format(kind=kind, fields=', '.join(
            texts.FIELDS[name].lower() for name in ('title', 'year', 'show', 'season', 'episode', 'cover') if name in opened.holds)))
        self._filled()

    def fill_several(self, videos, left_out: int, draft: dict | None = None):
        """For the same show, season and year in all of these. A box says what they share, or that they differ; what is not changed
        stays as it is in each of them."""
        self._filling, self._several = True, len(videos)
        draft = draft or {}
        for name, box in self.boxes.items():
            can = name in TOGETHER
            values = {'' if (value := getattr(video, name)) is None else str(value) for video in videos} if can else {''}
            self._first[name] = values.pop()[:10 if name == 'year' else None] if len(values) == 1 else ''
            box.setMaxLength(1000 if name in ('title', 'show') else max(4, len(self._first[name])))
            box.setPlaceholderText(texts.DIFFERENT if values else '')
            box.setText(draft.get(name, self._first[name]))
            box.setCursorPosition(0)
            box.setEnabled(can)
            box.setToolTip('' if can else texts.ONE_AT_A_TIME)
        self._cover = self._new_cover = self._shown_cover = None
        self._cover_changed, self._pictures = False, 0
        self.choose.setEnabled(False)
        self.choose.setToolTip(texts.ONE_AT_A_TIME)
        self.note.setText(' '.join([texts.SEVERAL_NOTE.format(count=len(videos)),
                                    *([texts.LEFT_OUT.format(count=left_out)] if left_out else [])]))
        self.note.show()
        self._filled()

    def _filled(self):
        self._show_cover()
        self.say('')
        self.wrong['cover'].hide()
        self.save_copy.setText(texts.SAVE_COPIES.format(count=self._several) if self._several else texts.SAVE_COPY)
        self.save_original.setText(texts.SAVE_ORIGINALS if self._several else texts.SAVE_ORIGINAL)
        self._filling = False
        self.check()

    def _typed(self, name: str):
        if not self._filling:
            self._mark({field: why for field, why in self._mistakes().items() if self.boxes[field].property('error')})
            self._pause.start()
            self.say('')
            self.changed.emit()

    def choose_cover(self):
        chosen, _ = QFileDialog.getOpenFileName(self, texts.CHOOSE_PICTURE_TITLE, '', f'{texts.PICTURES} (*.jpg *.jpeg *.png)')
        if chosen:
            self.take_cover(chosen)

    def take_cover(self, path):
        try:
            cover = tags.read_cover(path)
        except OSError as error:
            self._say_under('cover', str(any_file_problem(error)))
        except MultitoolError as error:
            self._say_under('cover', str(error))
        else:
            self.set_cover(cover)

    def set_cover(self, cover):
        self._new_cover = cover
        self._cover_changed = cover != self._cover
        self._show_cover()
        self.say('')
        self.wrong['cover'].hide()
        self.changed.emit()

    def _show_cover(self):
        unchanged = self._new_cover is self._cover
        self.cover.show_image(self._shown_cover if unchanged else fitted(self._new_cover, COVER_SIDE * 2),
                              texts.FIELDS['cover'] if self._new_cover else texts.NO_COVER_YET)
        self.take_out.setVisible(self._new_cover is not None and self.choose.isEnabled())
        several = self._cover_changed and self._pictures > 1            # a wide or small one would still show the old picture
        self.heed.setVisible(several)
        if several:
            self.heed.say((texts.COVERS_REPLACED if self._new_cover else texts.COVERS_OUT).format(count=self._pictures), 'info')

    # ----- what it holds -----
    def draft(self) -> dict:
        """What differs from the file: {name: words typed}, and the cover."""
        found = {name: box.text() for name, box in self.boxes.items()
                 if box.isEnabled() and box.text().strip() != self._first[name].strip()}
        if self._cover_changed:
            found['cover'] = self._new_cover
        return found

    def _mistakes(self) -> dict[str, str]:
        """What was typed that cannot be stored: {name: why}."""
        found = {}
        for name, value in self.draft().items():
            try:
                tags.checked({name: value})
            except tags.BadDetail as error:
                found[name] = str(error)
        return found

    def changes(self) -> dict | None:
        """The draft as ``core.tags`` takes it; None when something typed cannot be stored, which the form then says."""
        return None if self.check() else tags.checked(self.draft())

    def check(self) -> bool:
        """Say what cannot be stored, each under its box. Whether there is any."""
        self._pause.stop()
        mistakes = self._mistakes()
        self._mark(mistakes)
        return bool(mistakes)

    def _mark(self, mistakes: dict[str, str]):
        for name, box in self.boxes.items():
            bad = name in mistakes
            if bool(box.property('error')) != bad:
                box.setProperty('error', bad)
                box.style().unpolish(box)
                box.style().polish(box)
        for line in {self.wrong[name] for name in self.boxes}:
            said = next((why for name, why in mistakes.items() if self.wrong[name] is line), '')
            if said and line.isHidden():
                self._say_under(next(name for name in mistakes if self.wrong[name] is line), said)
            elif said:
                line.say(said, 'warning', 'warning')
            else:
                line.hide()

    def _say_under(self, name: str, problem: str):
        line = self.wrong[name]
        line.say(problem, 'warning', 'warning')
        line.show()
        QTimer.singleShot(0, line, lambda: self.area.ensureWidgetVisible(line, 0, 8))       # it has its place only then

    def say(self, problem: str, sign: str = 'warning', colour: str = 'warning'):
        self.problem.setVisible(bool(problem))
        if problem:
            self.problem.say(problem, sign, colour)

    def set_keys(self, busy: bool):
        """Which buttons can be used, and why not."""
        why = texts.BUSY if busy else next(iter(self._mistakes().values()), '') if self.draft() else texts.CHANGE_FIRST
        tips = (texts.SAVE_COPIES_TIP, texts.SAVE_ORIGINALS_TIP) if self._several else (texts.SAVE_COPY_TIP, texts.SAVE_ORIGINAL_TIP)
        for key, tip in zip((self.save_copy, self.save_original), tips, strict=True):
            key.setEnabled(not why)
            key.setToolTip(why or tip)
