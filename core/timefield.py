"""The time of a mark: words one can click to type another time, such as 12:30.

    self.begins = TimeMark(texts.BEGINS, parent=self)           # what it is the time of, for tooltips and screen readers
    self.begins.typed.connect(self._begins_typed)               # seconds
    self.begins.set_seconds(part.start, most=clip.seconds)      # what it shows, and the latest time that can be typed

A click (or Tab and Enter) puts a field in its place. Enter, Tab, a click elsewhere or a change of the page takes what was typed; what cannot
be the time stays in its field, in the colour of a mistake and with the reason, until it is put right or Esc leaves the time as it was. The page
moves its mark and shows the time that came of it with ``set_seconds``. ``mark.check = lambda seconds: ...``: why the page cannot use that time,
or ''. Before it saves, a page asks for what still stands in a field:

    if problem := timefield.unsettled(self):                    # the field has the keyboard then, and nothing is saved
        self.ctx.bus.message.emit(problem)
        return
"""
from __future__ import annotations

import math
import re

from PySide6.QtCore import QEvent, QPoint, Qt, Signal
from PySide6.QtGui import QFontMetrics, QFontMetricsF
from PySide6.QtWidgets import QLineEdit, QPushButton, QToolTip, QWidget

from shiboken6 import isValid

from . import motion, moves, theme, timefield_texts as texts, words
from .widgets import on_keyboard, set_role, tab_focus

LINE = 20               # px: as high as the words beside it
_AROUND = 26            # px: the field's edge and the space beside its figures
_BEFORE = 9             # px: its edge and the space before its figures, which then stand where the words stood
_NEARLY = 0.05          # s: "4:05" for a video that ends at 4:04.98 is its end
_TIME = re.compile(r'(?:(?:([0-9]{1,3}):)?([0-9]{0,4}):)?([0-9]{0,6}(?:[.,][0-9]{0,6})?)')


def read(text: str) -> float | None:
    """Seconds for "12:30", "1:02:03.5", "90" or "0:04,25"; None when it is no time."""
    found = _TIME.fullmatch(re.sub(r'\s', '', text))
    if found is None or not any(figure.isdigit() for figure in found[3]):
        return None
    hours, minutes, seconds = int(found[1] or 0), int(found[2] or 0), float(found[3].replace(',', '.'))
    if ':' in text and seconds >= 60 or found[1] and minutes >= 60:
        return None                             # "12:75" is a slip, not 13:15
    return hours * 3600 + minutes * 60 + seconds


def unsettled(page: QWidget) -> str:
    """Take what stands in the fields of this page; '' or why one of them cannot be the time."""
    for mark in page.findChildren(TimeMark):
        if mark.editing and not mark.field.take():
            mark.field.ask_again()
            return mark.field.accessibleDescription()
    return ''


class TimeMark(QPushButton):
    """``typed(seconds)``: another time was typed. ``digits``: how many the seconds have behind the point. The field is wider than the
    words: ``before``: px it may reach over what stands on their left; ``after``: the same on the right (None: as far as it needs)."""
    typed = Signal(float)
    opened = Signal(bool)           # its field is there, or gone again: for a page that writes something close beside it

    def __init__(self, name: str = '', parent: QWidget | None = None, *, digits: int = 2):
        super().__init__(parent)
        self.setProperty('role', 'words')
        self.setProperty('low', True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        tab_focus(self)
        self.digits, self.seconds, self.most = digits, 0.0, None
        self.name = name
        self.check = lambda _seconds: ''
        self.before, self.after = _BEFORE, None
        self.setToolTip(texts.TIP)
        self.field: _Field | None = None            # made when it is first needed
        self.clicked.connect(self.edit)
        self.set_seconds(0.0)

    def set_seconds(self, seconds: float, most: float | None = None):
        self.seconds, self.most = seconds, most
        self._show()

    def _show(self):
        self.setText(words.clock(self.seconds, self.digits))
        self.setAccessibleName(f'{self.name}: {self.text()}' if self.name else self.text())
        font = theme.font(theme.SMALL, mono=True)
        self.setFont(font)
        self.setFixedSize(math.ceil(QFontMetricsF(font).horizontalAdvance(self.text())) + 2, LINE)

    @property
    def editing(self) -> bool:
        return self.field is not None and self.field.is_open

    def edit(self):
        """The field in place of the words; as wide as the longest time that can stand in it."""
        if self.editing or not self.isEnabled():
            return
        if self.field is None:
            self.field = _Field(self)
        around = self.parentWidget() or self
        if self.field.parentWidget() is not around:
            self.field.setParent(around)
        longest = max(self.text(), words.clock(self.most or 0.0, self.digits), key=len)
        self.field.open(around, QFontMetrics(self.font()).horizontalAdvance(longest) + _AROUND)

    def close_field(self):
        """Leave the time as it was (another video was opened, say)."""
        if self.editing:
            self.field.leave()

    def hideEvent(self, event):             # noqa: N802 (Qt's name)
        super().hideEvent(event)
        if self.isHidden():
            self.close_field()
        elif self.editing and not event.spontaneous():          # the page was changed: a time counts, anything else waits here
            self.field.take()

    def moveEvent(self, event):             # noqa: N802
        super().moveEvent(event)
        if self.editing:
            self.field.place()

    def problem_with(self, text: str) -> str:
        """Why this cannot be the time, or ''."""
        seconds = read(text)
        if seconds is None:
            return texts.WRONG
        if self.most is not None and seconds > self.most + _NEARLY:
            return texts.TOO_LATE.format(time=words.clock(self.most, self.digits))
        return self.check(self.meant(seconds))

    def meant(self, seconds: float) -> float:
        return seconds if self.most is None else min(seconds, self.most)


class _Field(QLineEdit):
    def __init__(self, mark: TimeMark):
        super().__init__()
        self.mark = mark
        self._keys = False                      # it was opened with the keyboard
        self._watched = None                    # the system's window it is in, while it is open
        self.is_open = False
        self.setProperty('role', 'figures')
        self.setMaxLength(16)
        self.returnPressed.connect(self._entered)
        self.textEdited.connect(lambda _text: self._show_error(''))

    def open(self, around: QWidget, width: int):
        self._keys, self.is_open = on_keyboard() and self.mark.hasFocus(), True
        self.setText(self.mark.text())
        self.setAccessibleName(self.mark.name)
        self._show_error('')
        self.resize(width, self.sizeHint().height())
        self.place()
        moves.show(self, True, duration=motion.MENU)
        self.raise_()
        self.setFocus(Qt.FocusReason.OtherFocusReason)
        self.selectAll()
        self._watched = self.window().windowHandle()        # only this window, never the whole app: docs/speed.md
        if self._watched is not None:
            self._watched.installEventFilter(self)
        self.mark.opened.emit(True)

    def place(self):
        """Over the words it stands for."""
        around, mark = self.parentWidget(), self.mark
        corner = mark.mapTo(around, QPoint(0, 0)) if around is not mark else QPoint(0, 0)
        left = corner.x() - mark.before
        if mark.after is not None:
            left = min(left, corner.x() + mark.width() + mark.after - self.width())
        self.move(max(0, min(left, around.width() - self.width())),
                  max(0, min(corner.y() - (self.height() - mark.height()) // 2, around.height() - self.height())))

    def eventFilter(self, watched, event):      # noqa: N802 (Qt's name)
        """A click elsewhere in the window takes what was typed before it does its own work: buttons and pictures never take the keyboard from
        here, and Save would save the time from before."""
        if (event.type() == QEvent.Type.MouseButtonPress and self.is_open
                and not self.rect().contains(self.mapFromGlobal(event.globalPosition().toPoint()))):
            self.take()
        return False

    def _show_error(self, words_: str):
        self.setToolTip(words_ or texts.WRONG)
        self.setAccessibleDescription(words_)
        if bool(self.property('error')) != bool(words_):
            self.setProperty('error', bool(words_))
            set_role(self, 'figures')

    def _say_why(self):
        QToolTip.showText(self.mapToGlobal(QPoint(0, self.height())), self.accessibleDescription(), self)

    def _entered(self):
        if not self.take():
            self._say_why()

    def ask_again(self):
        self.setFocus(Qt.FocusReason.OtherFocusReason)
        self.selectAll()
        self._say_why()

    def take(self) -> bool:
        """The typed time counts and the field goes. False: it cannot be the time; it stays, with the reason."""
        if not self.is_open:
            return True
        typed = self.text()
        changed = typed != self.mark.text()
        if changed and (problem := self.mark.problem_with(typed)):
            self._show_error(problem)
            return False
        self.leave()
        if changed:
            self.mark.typed.emit(self.mark.meant(read(typed)))
        return True

    def leave(self):
        if not self.is_open:
            return
        self.is_open = False
        if self._watched is not None and isValid(self._watched):
            self._watched.removeEventFilter(self)
        self._watched = None
        self.mark.opened.emit(False)
        seen = moves.picture_alone(self) if motion.enabled() else None      # with its frame, which goes with the focus
        QToolTip.hideText()
        if self.hasFocus():
            if self._keys and self.mark.isVisible():
                self.mark.setFocus(Qt.FocusReason.TabFocusReason)
            else:
                self.clearFocus()               # the page's keys (Space, I, O) work again at once
        moves.show(self, False, duration=motion.MENU, seen=seen)

    def focusOutEvent(self, event):         # noqa: N802
        super().focusOutEvent(event)
        if event.reason() not in (Qt.FocusReason.PopupFocusReason, Qt.FocusReason.ActiveWindowFocusReason):
            self.take()

    def event(self, event):
        # Every key without Ctrl is the field's own while it is open: the page's plain keys (Up, Down, Esc...) wait.
        if event.type() == QEvent.Type.ShortcutOverride and not event.modifiers() & (
                Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.MetaModifier):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event):         # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.leave()
        else:
            super().keyPressEvent(event)
