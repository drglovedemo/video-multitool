"""The lines of the chosen subtitles, and the picture at the chosen one."""
from __future__ import annotations

import re

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

from core import theme

from . import texts


def clock(seconds: float) -> str:
    """0:01:02.5"""
    tenths = int(seconds * 10 + 1e-6)
    return f'{tenths // 36000}:{tenths // 600 % 60:02}:{tenths // 10 % 60:02}.{tenths % 10}'


class Lines(QAbstractTableModel):
    """``said``: (row, new words) after a line was corrected in its place."""
    said = Signal(int, str)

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
        return 0 if parent.isValid() else 2

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):       # noqa: N802
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return (texts.WHEN, texts.CORRECT_HERE if self.cues else texts.SAID)[section]
        if section == 1 and role == Qt.ItemDataRole.ToolTipRole:
            return texts.EDIT_TIP
        return None

    def flags(self, index):
        flags = super().flags(index)
        return flags | Qt.ItemFlag.ItemIsEditable if index.column() == 1 and not self.locked else flags

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole):     # noqa: N802
        if role != Qt.ItemDataRole.EditRole or index.column() != 1:
            return False
        self.said.emit(index.row(), re.sub(r'\s+/\s+', '\n', str(value).strip()))
        return True

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        cue = self.cues[index.row()]
        words = re.sub(r'</?[ibu]>', '', cue.text)
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return clock(cue.start) if index.column() == 0 else ' / '.join(words.split('\n'))
        if role == Qt.ItemDataRole.ToolTipRole:
            return f'{clock(cue.start)} – {clock(cue.end)}\n{words}'
        if role == Qt.ItemDataRole.FontRole and index.column() == 0:
            return theme.font(mono=True)
        return None


class Still(QWidget):
    """One picture, as large as fits, at the top left of its place."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(170)
        self.setAccessibleName(texts.STILL)
        self.shape = 16, 9
        self.image: QImage | None = None
        self._small: QImage | None = None

    def fit(self, shape: tuple[int, int], most: float):
        """Take the width this shape needs at the height there is, up to ``most``."""
        self.shape = shape
        self.setFixedWidth(round(max(100, min(most, self.height() * shape[0] / shape[1]))))
        self.update()

    def show_picture(self, picture):
        """A ``frames.Picture``, or None."""
        self.image = self._small = None
        if picture is not None:
            self.image = QImage(picture.rgb, picture.width, picture.height, 3 * picture.width, QImage.Format.Format_RGB888).copy()
        self.update()

    def place(self) -> QRectF:
        scale = min(self.width() / self.shape[0], self.height() / self.shape[1])
        return QRectF(0, 0, self.shape[0] * scale, self.shape[1] * scale)

    def paintEvent(self, _event):       # noqa: N802 (Qt's name)
        painter, place = QPainter(self), self.place()
        if self.image is None:
            painter.fillRect(place, QColor(theme.PALETTE['raised']))
            return
        ratio = self.devicePixelRatioF()
        size = QSize(round(place.width() * ratio), round(place.height() * ratio))
        if self._small is None or self._small.size() != size:
            self._small = self.image.scaled(size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        painter.drawImage(place, self._small)
