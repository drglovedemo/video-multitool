"""The picture of the video as it will be saved, as large as fits. Without a picture it asks for one."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from core import theme
from core.widgets import label

from . import logic, texts

LARGEST_SHARE = 0.5             # of the page's width


class Preview(QWidget):
    resized = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(180)
        self.setAccessibleName(texts.PREVIEW)
        self.shape = logic.DEFAULTS['shape']
        self.image: QImage | None = None
        self._small: QImage | None = None               # ``image`` in the size it is painted
        self.ask = label(texts.ASK_PICTURE, wrap=True)
        self.ask.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.ask.setVisible(False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.addWidget(self.ask, 0, Qt.AlignmentFlag.AlignTop)

    def fit(self, shape: str, most: float):
        """Take the width this shape needs at the height there is, up to ``most``."""
        self.shape = shape
        wide, high = logic.SHAPES[shape]
        self.setFixedWidth(round(max(120, min(most, self.height() * wide / high))))
        self.update()

    def shows(self, image: QImage | None, asking: bool) -> bool:
        return image is self.image and asking is not self.ask.isHidden()

    def show_picture(self, image: QImage | None, asking: bool = False):
        if image is not self.image:
            self.image, self._small = image, None
        self.ask.setVisible(asking)
        self.update()

    def place(self) -> QRectF:
        wide, high = logic.SHAPES[self.shape]
        scale = min(self.width() / wide, self.height() / high)
        return QRectF(0, 0, wide * scale, high * scale)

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

    def resizeEvent(self, event):       # noqa: N802
        super().resizeEvent(event)
        if event.size().height() != event.oldSize().height():
            self.resized.emit()
