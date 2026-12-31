"""The line after saving: what was made, and everything one wants to do with it next, the same on every page.

    self.result = ResultRow(ctx.bus, 'trim')
    self.result.say('Saved beach.mp4.', [path])                     # check mark, words, Show file, Play, Copy, Send to
    self.result.say(problem, sign='warning')                        # no buttons without files
    self.result.say('Mark a part first.', role='dim')
    self.result.say('3 videos done.', paths, newest=path, means='all')   # under a list: "Send all to… (3)", the newest one's folder

With room the buttons stand beside the words, else under them, in as many lines as they need. ``add_result_actions`` offers the same in
the right-click menu of a finished row.
"""
from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtWidgets import QBoxLayout, QHBoxLayout, QLabel, QLayout, QSizePolicy, QWidget

from . import clipboard, icons, motion, moves, page_texts as texts, sendto, theme
from .bus import missing_note
from .widgets import MenuButton, button, label, set_role, show_file

SIGN = 16
GAP = 8                 # px from the sign to the words, and from them to the buttons
UNDER = 6               # px between the buttons, and under each other
WORDS = 220             # px the words want beside the buttons, if they are that long
COPIED_FOR = 1600       # ms: "Copied" in place of "Copy"


class Flow(QLayout):
    """Widgets side by side, in as many lines as the width asks for."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setContentsMargins(0, 0, 0, 0)
        self._items: list = []

    def addItem(self, item):                    # noqa: N802 (Qt's names)
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):                    # noqa: N802
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):                    # noqa: N802
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):              # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self):                # noqa: N802
        return True

    def heightForWidth(self, width):            # noqa: N802
        return self._place(QRect(0, 0, width, 0), only_measure=True)

    def setGeometry(self, rect):                # noqa: N802
        super().setGeometry(rect)
        self._place(rect)

    def _shown(self) -> list:
        return [item for item in self._items if not item.isEmpty()]

    def one_line(self) -> int:
        """The width with all of them in one line."""
        shown = self._shown()
        return sum(item.sizeHint().width() for item in shown) + UNDER * max(0, len(shown) - 1)

    def sizeHint(self):                         # noqa: N802
        return QSize(self.one_line(), max((item.sizeHint().height() for item in self._shown()), default=0))

    def minimumSize(self):                      # noqa: N802
        shown = self._shown()
        return QSize(max((item.sizeHint().width() for item in shown), default=0),
                     max((item.sizeHint().height() for item in shown), default=0))

    def lines(self, width: int, first_wider: int = 0) -> int:
        """How many lines it takes at this width, if the first one were so much wider."""
        lines, x = 0, 0
        for number, item in enumerate(self._shown()):
            wide = item.sizeHint().width() + (0 if number else first_wider)
            if not x or x + wide > width:
                lines, x = lines + 1, 0
            x += wide + UNDER
        return lines

    def _place(self, rect: QRect, only_measure: bool = False) -> int:
        x = y = high = 0
        for item in self._shown():
            size = item.sizeHint()
            if x and x + size.width() > rect.width():
                x, y, high = 0, y + high + UNDER, 0
            if not only_measure:
                item.setGeometry(QRect(rect.topLeft() + QPoint(x, y), size))
            x, high = x + size.width() + UNDER, max(high, size.height())
        return y + high


class ResultRow(QWidget):
    def __init__(self, bus, here: str, parent=None, *, room: int = 0):
        """``room``: px of height it keeps also while it says nothing, so what stands above it does not move."""
        super().__init__(parent)
        self._room = room
        self.setMinimumHeight(room)
        self.bus, self.here = bus, here
        self.paths: list[Path] = []
        self._newest: Path | None = None
        self._means: str | None = None
        self._sign = self._said = self._tip = ''
        self._names = texts.SHOW_FILE, texts.SHOW_SHORT
        self.sign = QLabel()
        self.sign.setFixedWidth(SIGN)
        self.words = label('', wrap=True)
        self.words.setTextFormat(Qt.TextFormat.PlainText)
        self.words.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.show_button = button(texts.SHOW_FILE, self.show_made, 'outlined')
        self.play_button = button(texts.PLAY, self.play, 'outlined', tip=texts.PLAY_TIP)
        self.copy_button = button(texts.COPY, self.copy, 'outlined', tip=texts.COPY_TIP.format(keys=clipboard.keys()))
        self.send_button = MenuButton(texts.SEND_TO, role='outlined')
        self.buttons = (self.show_button, self.play_button, self.copy_button, self.send_button)
        self._again = QTimer(self)
        self._again.setSingleShot(True)
        self._again.setInterval(COPIED_FOR)
        self._again.timeout.connect(lambda: self._name_copy(texts.COPY))
        said = QHBoxLayout()
        said.setSpacing(GAP)
        said.addWidget(self.sign)
        said.addWidget(self.words, 1)
        self.keys = QWidget()
        self.flow = Flow(self.keys)
        for key in self.buttons:
            self.flow.addWidget(key)
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.keys.setSizePolicy(policy)
        self.line = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self.line.setContentsMargins(0, 0, 0, 0)
        self.line.setSpacing(GAP)
        self.line.addLayout(said, 1)
        self.line.addWidget(self.keys)
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        theme.bind(self, self._draw_sign)
        self.say()

    # ----- what it says -----
    def say(self, words: str = '', paths=(), *, sign: str | None = None, role: str | None = None, tip: str = '',
            newest=None, means: str | None = None):
        """``paths``: the files that were made; with them comes a check mark, unless ``sign`` names another ('warning', ''). Under a list:
        ``newest``: the one whose folder is opened (else the first one's); ``means``: 'all' or 'chosen': "Send to" says that it hands on all
        results of the list, or those of the selected rows, and how many."""
        paths, self._newest = [Path(path) for path in paths], Path(newest) if newest is not None else None
        self._sign = sign if sign is not None else 'check' if paths else ''
        self._said, self._tip = words, tip
        self.words.setVisible(bool(words))
        set_role(self.words, 'warning' if self._sign == 'warning' and role is None else role)
        self._draw_sign()
        if paths != self.paths or means != self._means:
            self.paths, self._means = paths, means
            self._offer()
        self.keys.setVisible(bool(paths))
        self._arrange()
        self._appear()

    def _appear(self):
        """Not before it stands in its page: shown on its own it would be a window for a moment."""
        wanted = bool(self._room or self._said or self.paths)
        if self.parentWidget() is not None or not wanted:
            self.setVisible(wanted)

    def text(self) -> str:
        return self._said

    def _offer(self):
        self._again.stop()
        self._name_copy(texts.COPY)
        whole, short = (texts.SHOW_FILE, texts.SHOW_SHORT) if len(self.paths) < 2 else (texts.OPEN_FOLDER, texts.FOLDER_SHORT)
        self._names = whole, short
        self.show_button.setText(whole)
        self.show_button.setAccessibleName(whole)
        self.play_button.setVisible(sendto.can_play(self.bus, self.here, self.paths))
        self.send_button.menu.clear()
        others = sendto.targets(self.bus, self.here, sendto.kinds_of(self.paths)) if self.paths else []
        for spec in others:
            self.send_button.add_action(spec.title, lambda _checked=False, target=spec.id: self.send(target))
        self.send_button.setVisible(bool(others))
        several = {'all': texts.SEND_ALL, 'chosen': texts.SEND_CHOSEN}.get(self._means) if len(self.paths) > 1 else None
        self.send_button.setText(several.format(count=len(self.paths)) if several else texts.SEND_TO)
        self.send_button.setAccessibleName(self.send_button.text())

    def _draw_sign(self):
        self.sign.setVisible(bool(self._sign))
        if self._sign:
            self.sign.setPixmap(icons.line_icon(self._sign, theme.PALETTE['warning' if self._sign == 'warning' else 'text'], SIGN))

    def _name_copy(self, words: str):
        if self.copy_button.text() == words:
            return
        with moves.change(self, self.buttons, duration=motion.MENU, pressed=True):
            self.copy_button.setText(words)
            self.copy_button.setAccessibleName(words)

    # ----- beside each other, or under each other -----
    def _arrange(self):
        said, font = self._said, self.words.fontMetrics()
        sign, long = SIGN + GAP if self._sign else 0, font.horizontalAdvance(said) + 4
        keys = 0 if self.keys.isHidden() else GAP + self.flow.one_line() + self._longer()
        wide = not said or self.width() >= sign + min(WORDS, long) + keys
        one_line = '\n' not in said and self.width() >= sign + long + (keys if wide else 0)
        self.sign.setAlignment(Qt.AlignmentFlag.AlignHCenter | (Qt.AlignmentFlag.AlignVCenter if one_line else Qt.AlignmentFlag.AlignTop))
        self._fit(self.width() - sign - (keys if wide else 0) - 2)
        if not keys:
            return
        self._name_show(short=not wide and self._saves_a_line())
        way = QBoxLayout.Direction.LeftToRight if wide else QBoxLayout.Direction.TopToBottom
        if way != self.line.direction():
            self.line.setDirection(way)
            self.line.setSpacing(GAP if wide else UNDER)
        self.line.setAlignment(self.keys, Qt.AlignmentFlag.AlignVCenter if wide else Qt.AlignmentFlag(0))

    def _longer(self) -> int:
        """px the first button is wider with its whole name than with the one it has now."""
        font = self.show_button.fontMetrics()
        return font.horizontalAdvance(self._names[0]) - font.horizontalAdvance(self.show_button.text())

    def _saves_a_line(self) -> bool:
        font, longer = self.show_button.fontMetrics(), self._longer()
        shorter = longer - font.horizontalAdvance(self._names[0]) + font.horizontalAdvance(self._names[1])
        return self.flow.lines(self.width(), shorter) < self.flow.lines(self.width(), longer)

    def _name_show(self, short: bool):
        words = self._names[short]
        if self.show_button.text() != words:
            self.show_button.setText(words)
            self.show_button.setToolTip(self._names[0] if short else '')

    def _fit(self, room: int):
        """A name without a gap may be longer than the line: shortened in the middle, whole in the tooltip."""
        font = self.words.fontMetrics()
        fits = ''.join(part if part.isspace() or font.horizontalAdvance(part) <= room else
                       font.elidedText(part, Qt.TextElideMode.ElideMiddle, room) for part in re.split(r'(\s+)', self._said))
        if self.words.text() != fits:
            self.words.setText(fits)
        self.words.setToolTip(self._tip if fits == self._said else self._said)

    def resizeEvent(self, event):               # noqa: N802
        super().resizeEvent(event)
        self._arrange()

    def changeEvent(self, event):               # noqa: N802
        super().changeEvent(event)
        if event.type() == QEvent.Type.StyleChange and hasattr(self, 'line'):
            self._arrange()

    def event(self, event):
        done = super().event(event)
        if event.type() == QEvent.Type.ParentChange and hasattr(self, 'line'):
            self._appear()
        return done

    # ----- what one does with it -----
    def _tell(self, words: str):
        if words:
            self.bus.message.emit(words)

    def show_made(self):
        if self.paths:
            show_file(self._newest or self.paths[0], self)      # (in its folder: with several, one of them is marked there)

    def play(self):
        self._tell(sendto.play_files(self.bus, self.paths))

    def copy(self):
        self._tell(copy_and_say(self.paths))
        if any(path.exists() for path in self.paths):
            self.copy_button.setMinimumWidth(self.copy_button.width())          # the buttons beside it stay where they are
            self._name_copy(texts.COPIED)
            self._again.start()

    def send(self, target: str):
        self._tell(sendto.send_files(self.bus, target, self.paths))


def copy_and_say(paths) -> str:
    """Copy the files, and the sentence for the bottom bar."""
    count = clipboard.copy_files(paths)
    return texts.COPIED_SAID.format(count=count, keys=clipboard.keys()) if count else missing_note([str(path) for path in paths])


def add_result_actions(menu, bus, here: str, paths, parent: QWidget, *, newest=None):
    """Show file, Play, Copy and "Send to ▸" in the right-click menu of a finished row, or of several (``newest``: as in ``say``)."""
    paths = list(paths)

    def tell(words: str):
        if words:
            bus.message.emit(words)
    menu.addAction(texts.SHOW_FILE if len(paths) < 2 else texts.OPEN_FOLDER, lambda: show_file(newest or paths[0], parent))
    if sendto.can_play(bus, here, paths):
        menu.addAction(texts.PLAY, lambda: tell(sendto.play_files(bus, paths)))
    menu.addAction(texts.COPY, lambda: tell(copy_and_say(paths)))
    for kind in sorted(sendto.kinds_of(paths))[:1]:
        sendto.add_send_menu(menu, bus, here, lambda target: tell(sendto.send_files(bus, target, paths)), kind=kind)
