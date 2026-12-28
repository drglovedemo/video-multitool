"""The time of a mark: words one can click to type another time, such as 12:30.

    self.begins = TimeMark(texts.BEGINS, parent=self)           # what it is the time of, for tooltips and screen readers
    self.begins.typed.connect(self._begins_typed)               # seconds
    self.begins.set_seconds(part.start, most=clip.seconds)      # what it shows, and the latest time that can be typed

A click (or Tab and Enter) puts a field in its place. Enter or a click elsewhere takes what was typed, Esc leaves the time as it was. The page
moves its mark and shows the time that came of it with ``set_seconds``.
"""
from __future__ import annotations

import math
import re

from PySide6.QtCore import QEvent, QPoint, Qt, Signal
from PySide6.QtGui import QFontMetrics, QFontMetricsF
from PySide6.QtWidgets import QApplication, QLineEdit, QPushButton, QToolTip, QWidget

from . import motion, moves, theme, timefield_texts as texts, words
from .widgets import on_keyboard, set_role, tab_focus

LINE = 20               # px: as high as the words beside it
_AROUND = 26            # px: the field's edge and the space beside its figures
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


class TimeMark(QPushButton):
    """``typed(seconds)``: another time was typed. ``digits``: how many the seconds have behind the point."""
    typed = Signal(float)

    def __init__(self, name: str = '', parent: QWidget | None = None, *, digits: int = 2):
        super().__init__(parent)
        self.setProperty('role', 'words')
        self.setProperty('low', True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        tab_focus(self)
        self.digits, self.seconds, self.most = digits, 0.0, None
        self.name = name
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
        return self.field is not None and self.field.isVisible()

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
        self.field.open(around, self.mapTo(around, QPoint(0, 0)) if around is not self else QPoint(0, 0),
                        QFontMetrics(self.font()).horizontalAdvance(longest) + _AROUND)

    def close_field(self):
        """Leave the time as it was (another video was opened, say)."""
        if self.editing:
            self.field.leave()

    def hideEvent(self, event):             # noqa: N802 (Qt's name)
        super().hideEvent(event)
        self.close_field()

    def problem_with(self, text: str) -> str:
        """Why this cannot be the time, or ''."""
        seconds = read(text)
        if seconds is None:
            return texts.WRONG
        if self.most is not None and seconds > self.most + _NEARLY:
            return texts.TOO_LATE.format(time=words.clock(self.most, self.digits))
        return ''


class _Field(QLineEdit):
    def __init__(self, mark: TimeMark):
        super().__init__()
        self.mark = mark
        self._keys = False                      # it was opened with the keyboard
        self._open = False
        self.setProperty('role', 'figures')
        self.setMaxLength(16)
        self.returnPressed.connect(lambda: self.take(True))
        self.textEdited.connect(lambda _text: self._show_error(''))

    def open(self, around: QWidget, corner: QPoint, width: int):
        self._keys, self._open = on_keyboard() and self.mark.hasFocus(), True
        self.setText(self.mark.text())
        self.setAccessibleName(self.mark.name)
        self._show_error('')
        height = self.sizeHint().height()
        left = max(0, min(corner.x() - 9, around.width() - width))
        top = max(0, min(corner.y() - (height - self.mark.height()) // 2, around.height() - height))
        self.setGeometry(left, top, width, height)
        moves.show(self, True, duration=motion.MENU)
        self.raise_()
        self.setFocus(Qt.FocusReason.OtherFocusReason)
        self.selectAll()
        QApplication.instance().installEventFilter(self)

    def eventFilter(self, watched, event):      # noqa: N802 (Qt's name)
        """A click elsewhere takes what was typed before it does its own work: buttons and pictures never take the keyboard from here, and
        Save would save the time from before."""
        if (event.type() == QEvent.Type.MouseButtonPress and self._open and isinstance(watched, QWidget) and watched is not self
                and watched.window() is self.window()):
            self.take(False)
        return False

    def _show_error(self, words_: str):
        self.setToolTip(words_ or texts.WRONG)
        self.setAccessibleDescription(words_)
        if bool(self.property('error')) != bool(words_):
            self.setProperty('error', bool(words_))
            set_role(self, 'figures')

    def take(self, entered: bool):
        """Enter: a wrong time stays, with the reason. Elsewhere clicked: a wrong one is forgotten."""
        if not self._open:
            return
        problem = '' if self.text() == self.mark.text() else self.mark.problem_with(self.text())
        if problem and entered:
            self._show_error(problem)
            QToolTip.showText(self.mapToGlobal(QPoint(0, self.height())), problem, self)
            return
        changed = not problem and self.text() != self.mark.text()
        seconds = read(self.text())
        self.leave()
        if changed:
            self.mark.typed.emit(seconds if self.mark.most is None else min(seconds, self.mark.most))

    def leave(self):
        if not self._open:
            return
        self._open = False
        QApplication.instance().removeEventFilter(self)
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
            self.take(False)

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
