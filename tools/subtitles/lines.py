"""The lines of the chosen subtitles as Qt's lists want them, and the picture at the chosen one."""
from __future__ import annotations

import re

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

from core import motion, theme

from . import texts


START, END, WORDS = range(3)            # the columns


def clock(seconds: float) -> str:
    """0:01:02.50"""
    parts = int(seconds * 100 + 1e-6)
    return f'{parts // 360000}:{parts // 6000 % 60:02}:{parts // 100 % 60:02}.{parts % 100:02}'


class Lines(QAbstractTableModel):
    """``said``: (row, new words) after a line was corrected in its place. ``timed``: (row, START or END, what was typed)."""
    said = Signal(int, str)
    timed = Signal(int, int, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cues = ()
        self.locked = False

    def show_cues(self, cues):
        self.beginResetModel()
        self.cues = tuple(cues)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):           # noqa: N802, B008 (Qt's way)
        return 0 if parent.isValid() else len(self.cues)

    def columnCount(self, parent=QModelIndex()):        # noqa: N802, B008
        return 0 if parent.isValid() else 3

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):       # noqa: N802
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return (texts.BEGINS, texts.ENDS, texts.CORRECT_HERE if self.cues else texts.SAID)[section]
        if role == Qt.ItemDataRole.ToolTipRole:
            return texts.EDIT_TIP
        return None

    def flags(self, index):
        flags = super().flags(index)
        return flags if self.locked else flags | Qt.ItemFlag.ItemIsEditable

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole):     # noqa: N802
        if role != Qt.ItemDataRole.EditRole:
            return False
        if index.column() != WORDS:
            if str(value).strip() != self.data(index):
                self.timed.emit(index.row(), index.column(), str(value))
            return True
        self.said.emit(index.row(), re.sub(r'\s+/\s+', '\n', str(value).strip()))
        return True

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        cue = self.cues[index.row()]
        words = re.sub(r'</?[ibu]>', '', cue.text)
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return (clock(cue.start), clock(cue.end), ' / '.join(words.split('\n')))[index.column()]
        if role == Qt.ItemDataRole.ToolTipRole:
            return f'{clock(cue.start)} – {clock(cue.end)}\n{words}'
        if role == Qt.ItemDataRole.FontRole and index.column() != WORDS:
            return theme.font(mono=True)
        return None


class Still(QWidget):
    """One picture, as large as fits, at the top left of its place."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(150)
        self.setAccessibleName(texts.STILL)
        self.shape = 16, 9
        self.image: QImage | None = None
        self._small: QImage | None = None
        self._before: QImage | None = None      # what was seen until now: the new one fades in over it
        self._part = 1.0

    def show_picture(self, picture):
        """A ``frames.Picture``, or None."""
        self._before = self._as_seen() if motion.enabled() and self.isVisible() else None
        self.image = self._small = None
        if picture is not None:
            self.image = QImage(picture.rgb, picture.width, picture.height, 3 * picture.width, QImage.Format.Format_RGB888).copy()
        motion.tween(self, 'comes', 0.0, 1.0, self._fade_in, duration=motion.QUICK, done=self._is_there)
        self.update()

    def _as_seen(self) -> QImage:
        seen = QImage(self.size() * self.devicePixelRatioF(), QImage.Format.Format_RGB32)
        seen.setDevicePixelRatio(self.devicePixelRatioF())
        seen.fill(QColor(theme.PALETTE['ground']))
        painter = QPainter(seen)
        self._paint(painter)
        painter.end()
        return seen

    def _fade_in(self, part: float):
        self._part = part
        self.update()

    def _is_there(self):
        self._before = None

    def resizeEvent(self, event):       # noqa: N802
        super().resizeEvent(event)
        self._before = None

    def place(self) -> QRectF:
        scale = min(self.width() / self.shape[0], self.height() / self.shape[1])
        return QRectF(0, 0, self.shape[0] * scale, self.shape[1] * scale)

    def paintEvent(self, _event):       # noqa: N802 (Qt's name)
        self._paint(QPainter(self))

    def _paint(self, painter: QPainter):
        place = self.place()
        if self._before is not None:
            painter.drawImage(0, 0, self._before)
            painter.setOpacity(self._part)
        if self.image is None:
            painter.fillRect(place, QColor(theme.PALETTE['raised']))
            return
        ratio = self.devicePixelRatioF()
        size = QSize(round(place.width() * ratio), round(place.height() * ratio))
        if self._small is None or self._small.size() != size:
            self._small = self.image.scaled(size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        painter.drawImage(place, self._small)
