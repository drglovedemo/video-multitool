"""What is seen of Settings. One of three things stands in the page's column:

- the overview: the search box and a row for each section, saying how things stand in it;
- one section, with "All settings" to go back (Esc does too);
- while something is typed: the real settings that have those words, from every section, ready to be changed right there.

The sections make the settings (``section.py``); nothing here knows what a setting does.
"""
from __future__ import annotations

import re
import unicodedata

from PySide6.QtCore import QCoreApplication, QEvent, QSize, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QAbstractButton, QApplication, QHBoxLayout, QLabel, QLineEdit, QScrollArea, QVBoxLayout, QWidget

from core import icons, motion, moves, theme
from core.widgets import FoldRow, SettingGroup, SettingRow, add_shortcut, button, label, on_keyboard, set_role, shortcut_text

from ..parts import StatusLabel, set_problem
from . import texts
from .section import Section

SPACING = 24                # px between the groups
ICON = 20                   # px: a section's picture
GLASS, CLEAR = 30, 32       # px: the places of the magnifying glass and of the × in the search box
FIND_KEYS = 'Ctrl+F'
WORD = re.compile(r'\w+')


def plain(text: str) -> str:
    """Small letters without accents, so "musica" finds "Música"."""
    return ''.join(letter for letter in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(letter))


class _Now(StatusLabel):
    """How things stand in a section, in one line. What has no room (a folder deep inside others) is shortened in the middle and whole in
    the tooltip."""

    def __init__(self):
        super().__init__()
        self.setTextFormat(Qt.TextFormat.PlainText)

    def shown_text(self) -> str:
        return self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideMiddle, self.contentsRect().width())

    def is_cut(self) -> bool:
        return self.shown_text() != self.text()

    def minimumSizeHint(self) -> QSize:     # noqa: N802 (Qt's name)
        return QSize(40, self.fontMetrics().height())

    def paintEvent(self, _event):           # noqa: N802
        painter = QPainter(self)
        self.style().drawItemText(painter, self.contentsRect(), int(self.alignment()), self.palette(), True, self.shown_text(), self.foregroundRole())
        painter.end()
        self.paint_icon()


class SectionRow(SettingRow):
    """A section in the overview: click anywhere on it, or Tab to its › and press Space."""
    opened = Signal()

    def __init__(self, section: Section):
        self.now = _Now()
        super().__init__(section.title, self.now)
        self.now.setWordWrap(False)
        self.setProperty('fold', True)                      # the hover look of a row that can be clicked
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        picture = QLabel()
        picture.setFixedWidth(ICON + 8)
        theme.bind(picture, lambda: picture.setPixmap(icons.line_icon(section.icon, theme.PALETTE['text'], ICON)))
        self.line.insertWidget(0, picture)
        for part in (self.title, self.now, picture):
            part.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)        # a click opens, not selects
        self.go = button('', self.opened.emit, 'icon', icon='chevron_right')
        self.go.setAccessibleName(section.title)
        self.add(self.go)

    def say(self, text: str, role: str):
        if (text, role) == (self.now.text(), self.now.property('role')):
            return
        self.now.setText(text)
        self.setToolTip(text if self.now.is_cut() else '')
        set_role(self.now, role)
        self.go.setAccessibleDescription(text)
        set_problem(self, role == 'error')

    def resizeEvent(self, event):           # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self.setToolTip(self.now.text() if self.now.is_cut() else '')

    def mousePressEvent(self, event):       # noqa: N802
        event.accept()                      # so the release comes here

    def mouseReleaseEvent(self, event):     # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.opened.emit()
        event.accept()


class Overview(QWidget):
    def __init__(self, scroll: QScrollArea):
        super().__init__()
        self.scroll = scroll
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.sections: dict[str, Section] = {}
        self.rows: dict[str, SectionRow] = {}
        self.bodies: dict[str, QWidget] = {}
        self.open_key: str | None = None            # the section that is open (None: the overview, or a search)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING)
        self.back = button(texts.ALL_SETTINGS, self.home, icon='caret-left')
        self.back_line = QWidget()
        line = QHBoxLayout(self.back_line)
        line.setContentsMargins(0, 0, 0, 0)
        line.addWidget(self.back)
        line.addStretch()
        layout.addWidget(self.back_line)
        self.box = QLineEdit()
        self.box.setPlaceholderText(texts.FIND)
        self.box.setAccessibleName(texts.FIND)
        self.box.setToolTip(texts.FIND_TIP.format(keys=shortcut_text(FIND_KEYS)))
        self.box.setTextMargins(GLASS - 8, 0, CLEAR - 8, 0)
        self.box.textChanged.connect(self._typed)
        self.box.installEventFilter(self)
        glass = QLabel(self.box)                # (a picture: Qt's own icon in a text box is a button without a name)
        glass.setGeometry(10, 0, 16, theme.SMALL_KEY)
        glass.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        theme.bind(glass, lambda: glass.setPixmap(icons.line_icon('search', theme.PALETTE['muted'], 16)))
        self.clear = button('', self.box.clear, 'icon', texts.FIND_CLEAR, icon='close')
        self.clear.setAccessibleName(texts.FIND_CLEAR)
        inside = QHBoxLayout(self.box)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.addStretch()
        inside.addWidget(self.clear)
        layout.addWidget(self.box)
        self.nothing = label('', 'dim', True)
        self.nothing.setTextFormat(Qt.TextFormat.PlainText)         # it repeats what was typed
        layout.addWidget(self.nothing)
        self.list = SettingGroup('')
        self.list.heading.setVisible(False)
        layout.addWidget(self.list)
        layout.addStretch(1)

    # ----- filling it (the page does, once) -----
    def add(self, section: Section):
        self.sections[section.key] = section
        self.rows[section.key] = row = SectionRow(section)
        row.opened.connect(lambda key=section.key: self.open(key))
        self.list.add(row)
        self.bodies[section.key] = body = QWidget()
        inside = QVBoxLayout(body)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(SPACING)
        for group in section.groups:
            inside.addWidget(group)
        self.layout().insertWidget(self.layout().count() - 1, body)
        section.changed.connect(self.refresh)

    def finish(self):
        """Every section is there."""
        self._arrange()
        self.refresh()
        add_shortcut(self, FIND_KEYS, self.find, what=texts.FIND)

    # ----- what is shown -----
    def refresh(self):
        """How things stand, in every section's row."""
        for key, section in self.sections.items():
            self.rows[key].say(*section.now())

    def home(self):
        """The overview, without a search."""
        self._show(None)

    def open(self, key: str):
        self._show(key)

    def go_to(self, widget: QWidget):
        """Open the section this widget is in and scroll to it."""
        self.open(next(key for key, body in self.bodies.items() if body.isAncestorOf(widget)))
        self._lay_out()
        self.scroll.ensureWidgetVisible(widget)

    def find(self):
        self.home()
        self.box.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.box.selectAll()

    def _show(self, key: str | None):
        if key == self.open_key and not self.box.text():
            return
        before, self.open_key = self.open_key, key
        with moves.change(self.scroll, duration=motion.PAGE):       # as from one page to another
            self.box.blockSignals(True)
            self.box.clear()
            self.box.blockSignals(False)
            self._arrange()
            self.refresh()
            self._lay_out()
            self.scroll.verticalScrollBar().setValue(0)
        # The keyboard goes on from where it was. Who uses the mouse sees no ring; Esc works for them too.
        here = self if not on_keyboard() else self.back if key is not None else self.rows[before].go if before is not None else self.box
        here.setFocus(Qt.FocusReason.OtherFocusReason)

    def _lay_out(self):
        """Now: Qt takes several turns to give a page its new height, too late for the picture of it."""
        self.layout().activate()
        content = self.parentWidget()
        if content is not None and content.layout() is not None:
            content.layout().activate()
        QCoreApplication.sendEvent(self.scroll, QEvent(QEvent.Type.LayoutRequest))

    def _arrange(self):
        """Show and hide the parts for the open section, the search or the overview."""
        words = WORD.findall(plain(self.box.text()))
        self.back_line.setVisible(self.open_key is not None)
        self.box.setVisible(self.open_key is None)
        self.clear.setVisible(bool(self.box.text()))
        self.list.setVisible(self.open_key is None and not words)
        found = False
        for key, section in self.sections.items():
            inside = False
            for group in section.groups:
                shown = [row for row in group.rows if row not in section.absent and (not words or self._has(row, words, section, group))]
                for row in group.rows:
                    row.setVisible(row in shown)
                    if isinstance(row, FoldRow):
                        row.body.setVisible(row in shown and row.is_open())
                group.setVisible(bool(shown))
                inside = inside or bool(shown)
            self.bodies[key].setVisible(inside if words else key == self.open_key)
            found = found or inside
        self.nothing.setText(texts.FIND_NONE.format(text=self.box.text().strip()[:60]) if words and not found else '')
        self.nothing.setVisible(bool(words) and not found)

    # ----- the search -----
    def _typed(self, _text: str):
        self.open_key = None
        self._arrange()
        if not self.box.text():
            self.refresh()
        self.scroll.verticalScrollBar().setValue(0)

    def _has(self, row: SettingRow, words: list[str], section: Section, group: SettingGroup) -> bool:
        """Does this setting have every word (or a word that begins with it) in its name, its notes, the names of what folds
        out of it, its other words, the words on its buttons, or the headings over it?"""
        inside = row.body.findChildren(SettingRow) if isinstance(row, FoldRow) else []
        parts = [section.title, group.heading.text(), row.title.text(), section.found_by(row),
                 *(note.text() for note in row.note_labels), *(one.title.text() for one in inside),
                 *(key.text() for key in row.findChildren(QAbstractButton) if key.isVisibleTo(row))]
        text = WORD.findall(plain(' '.join(parts)))
        return all(any(own.startswith(word) for own in text) for word in words)

    def eventFilter(self, part, event):     # noqa: N802 (Qt's name)
        if part is self.box and event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape and self.box.text():
            self.box.clear()
            return True
        return False

    def keyPressEvent(self, event):         # noqa: N802
        """Esc, one step at a time: what was just typed into a box is taken back, then a search ends, then a section."""
        if event.key() == Qt.Key.Key_Escape:
            if any(section.take_back(QApplication.focusWidget()) for section in self.sections.values()):
                return
            if self.box.text():
                self.box.clear()
                self.box.setFocus(Qt.FocusReason.OtherFocusReason)
                return
            if self.open_key is not None:
                self.home()
                return
        super().keyPressEvent(event)
