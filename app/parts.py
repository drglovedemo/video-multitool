"""Look-only parts of the app's own screens: a status line with its icon, the problem block,
the problem look of a settings row, and the window's questions with Phosphor icons. They change how things look, never
what they do; colours come from ``core.theme.PALETTE``, icons from ``core.icons``.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget

from core import icons, theme
from core.widgets import box_icon

ICON = 14                   # px: a status line's icon
GAP = 6                     # px between the icon and the words
# role → (icon, palette colour): a meaning is never colour alone, the icon goes with the coloured words
ROLE_ICONS = {'ok': ('check', 'text'), 'error': ('error', 'warning'), 'warning': ('warning', 'warning')}


class StatusLabel(QLabel):
    """Words that say how something stands, with a small icon before them chosen by their role ('ok' a check mark,
    'error' a circle with "!", 'warning' a triangle). ``idle`` = (role, icon key): that role shows that icon in the dim
    colour (e.g. ('dim', 'refresh') while checking); other roles show no icon. The text itself stays plain words, so
    screen readers and tests read it as before."""

    def __init__(self, text: str = '', role: str | None = 'dim', idle: tuple[str, str] | None = None):
        super().__init__(text)
        self._idle = idle
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.setProperty('role', role)

    def setProperty(self, name, value):             # noqa: N802 (Qt's name): core.widgets.set_role comes here
        result = super().setProperty(name, value)
        if name == 'role':
            self.setContentsMargins(ICON + GAP if self.icon_key() else 0, 0, 0, 0)
            self.update()
        return result

    def icon_key(self) -> str | None:
        role = self.property('role')
        found = ROLE_ICONS.get(role)
        idle = getattr(self, '_idle', None)
        return found[0] if found else idle[1] if idle and idle[0] == role else None

    def paintEvent(self, event):                    # noqa: N802 (Qt's name)
        super().paintEvent(event)
        self.paint_icon()

    def paint_icon(self):
        key = self.icon_key()
        if not key or not self.text():
            return
        found = ROLE_ICONS.get(self.property('role'))
        pixmap = icons.line_icon(key, theme.PALETTE[found[1] if found else 'muted'], ICON)
        if pixmap is None:
            return
        line = self.fontMetrics().height()
        painter = QPainter(self)
        painter.drawPixmap(QRectF(0, max(0, (line - ICON) / 2), ICON, ICON).toRect(), pixmap)
        painter.end()


class ProblemBlock(QFrame):
    """A problem in words beside a warning sign and, under them, what can be done about it (a fix button, details)."""

    def __init__(self, text: str, *below: QWidget):
        super().__init__()
        self.setObjectName('Problem')
        across = QHBoxLayout(self)
        across.setContentsMargins(12, 12, 12, 12)
        across.setSpacing(8)
        sign = QLabel()
        theme.bind(sign, lambda: sign.setPixmap(icons.line_icon('warning', theme.PALETTE['warning'], 16)))
        sign.setFixedSize(16, 18)
        across.addWidget(sign, 0, Qt.AlignmentFlag.AlignTop)
        column = QVBoxLayout()
        column.setSpacing(8)
        self.text = QLabel(text)
        self.text.setProperty('role', 'problem')
        self.text.setWordWrap(True)
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        column.addWidget(self.text)
        for widget in below:
            column.addWidget(widget)
        across.addLayout(column, 1)


class QuietStrip(QWidget):
    """A place for one line that can wait, above the window's bottom bar (contract: docs/contracts/window.md). Without a line it is not
    there. ``show_line`` takes a widget as wide as the window, and the one before it goes; ``clear`` takes it away."""

    def __init__(self):
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self.line: QWidget | None = None
        self.setVisible(False)

    def show_line(self, line: QWidget):
        self._drop()
        self.line = line
        self.layout().addWidget(line)
        self.setVisible(True)

    def clear(self):
        self._drop()
        self.setVisible(False)

    def _drop(self):
        line, self.line = self.line, None
        if line is not None:
            self.layout().removeWidget(line)
            line.hide()
            line.deleteLater()


def set_problem(row: QWidget, problem: bool):
    """Give a settings row (or a setup row) the problem look: a raised ground behind it."""
    if bool(row.property('problem')) != problem:
        row.setProperty('problem', problem)
        row.style().unpolish(row)
        row.style().polish(row)


def ask(parent, title: str, text: str, default_no: bool = True) -> bool:
    """Yes or No (as ``core.widgets.confirm``), with the warning sign in the palette's warning colour."""
    buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    box = QMessageBox(QMessageBox.Icon.NoIcon, title, text, buttons, parent)
    box.setDefaultButton(QMessageBox.StandardButton.No if default_no else QMessageBox.StandardButton.Yes)
    box_icon(box, 'warning', 'warning')
    return box.exec() == QMessageBox.StandardButton.Yes


def tell_error(parent, title: str, text: str):
    """A problem to read and close (as ``core.widgets.error``), with the error sign in the warning colour."""
    box = QMessageBox(QMessageBox.Icon.NoIcon, title, text, QMessageBox.StandardButton.Ok, parent)
    box_icon(box, 'error', 'warning')
    box.exec()
