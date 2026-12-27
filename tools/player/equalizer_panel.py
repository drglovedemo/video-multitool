"""The equalizer: ten bands, ready-made settings, and a switch."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QSlider, QVBoxLayout, QWidget

from core import theme
from core.playback import equalizer
from core.widgets import MenuButton, Switch, button, label

from . import logic, texts
from .session import Session

LIMIT = int(equalizer.MAX_GAIN)
HANDLE = QRectF(0, 0, 18, 8)


class Band(QSlider):
    """One upright slider. Up and Down, the wheel or the mouse move it; a double click puts it back in the middle."""

    def __init__(self, hertz: int):
        super().__init__(Qt.Orientation.Vertical)
        self.setRange(-LIMIT, LIMIT)
        self.setPageStep(3)
        self.setAccessibleName(texts.BAND.format(hertz=hertz))
        self.setToolTip(texts.BAND.format(hertz=hertz))
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setMinimumSize(20, 120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def y_of(self, gain: float) -> float:
        room = self.height() - HANDLE.height()
        return HANDLE.height() / 2 + room * (LIMIT - gain) / (2 * LIMIT)

    def _go(self, event):
        room = max(1.0, self.height() - HANDLE.height())
        self.setValue(round(LIMIT - (event.position().y() - HANDLE.height() / 2) / room * 2 * LIMIT))

    def mousePressEvent(self, event):       # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(True)
            self._go(event)

    def mouseMoveEvent(self, event):        # noqa: N802
        if self.isSliderDown():
            self._go(event)

    def mouseReleaseEvent(self, _event):    # noqa: N802
        self.setSliderDown(False)

    def mouseDoubleClickEvent(self, _event):    # noqa: N802
        self.setValue(0)

    def paintEvent(self, _event):           # noqa: N802
        painter, colours = QPainter(self), theme.PALETTE
        middle, y = self.width() / 2, self.y_of(self.value())
        painter.fillRect(QRectF(middle - 1, 4, 2, self.height() - 8), QColor(colours['line']))
        zero = self.y_of(0)
        painter.fillRect(QRectF(middle - 5, zero - 0.5, 10, 1), QColor(colours['edge']))
        ink = QColor(colours['text' if self.isEnabled() else 'muted'])
        painter.fillRect(QRectF(middle - 1, min(y, zero), 2, abs(y - zero)), ink)
        theme.fill(painter, HANDLE.translated(middle - HANDLE.width() / 2, y - HANDLE.height() / 2), ink.name(),
                   min(HANDLE.height() / 2, theme.look().corner))
        if self.hasFocus():
            painter.setPen(QPen(QColor(colours['text']), 1))
            theme.box(painter, self.rect().adjusted(0, 0, -1, -1))


class EqualizerPanel(QWidget):
    def __init__(self, session: Session, back):
        super().__init__()
        self.session = session
        there = equalizer.available()
        self.switch = Switch(texts.EQUALIZER, session.equalizing)
        self.switch.toggled.connect(lambda on: session.set_equalizer(on))
        self.preset = MenuButton('', 'menu', texts.PRESET)
        self.preset.setProperty('words', True)
        for name in logic.PRESETS:
            self.preset.add_action(texts.PRESETS[name], lambda _checked=False, name=name: session.set_equalizer(True, logic.PRESETS[name]))
        self.bands, self.values = [], []
        row = QHBoxLayout()
        row.setSpacing(2)
        for number, hertz in enumerate(equalizer.BANDS):
            band, value = Band(hertz), label('', 'data')
            below = label(str(hertz) if hertz < 1000 else f'{hertz // 1000}k', 'data')
            column = QVBoxLayout()
            column.setSpacing(4)
            for part in (value, band, below):
                if part is not band:
                    part.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    part.setMinimumWidth(26)
                column.addWidget(part, 1 if part is band else 0)
            row.addLayout(column, 1)
            band.valueChanged.connect(lambda gain, number=number: self._moved(number, gain))
            self.bands.append(band)
            self.values.append(value)
        note = label(texts.EQUALIZER_NOTE if there else texts.NO_EQUALIZER, 'dim', wrap=True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        top = QHBoxLayout()
        top.addWidget(self.switch)
        top.addStretch(1)
        self.back = button(texts.BACK_TO_QUEUE, back)
        top.addWidget(self.back)
        layout.addLayout(top)
        layout.addWidget(self.preset)
        layout.addLayout(row, 1)
        layout.addWidget(note)
        for part in (self.switch, self.preset, *self.bands):
            part.setEnabled(there)
        session.changed.connect(self.refresh)
        self.refresh()

    def _moved(self, number: int, gain: int):
        """Moving a band switches the equalizer on: who does that wants to hear it."""
        gains = list(self.session.gains)
        gains[number] = float(gain)
        self.session.set_equalizer(True, gains)

    def refresh(self):
        self.switch.blockSignals(True)
        if self.switch.isChecked() != self.session.equalizing:
            self.switch.setChecked(self.session.equalizing)
        self.switch.blockSignals(False)
        self.preset.setText(texts.PRESETS[logic.preset_of(self.session.gains)])
        for band, value, gain in zip(self.bands, self.values, self.session.gains):
            band.blockSignals(True)
            band.setValue(round(gain))
            band.blockSignals(False)
            value.setText(f'{round(gain):+d}' if round(gain) else '0')
            band.update()
