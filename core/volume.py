"""How loud the app is heard: one volume and one mute for all pages that play something, and the control for it.

It is only for listening. What a page saves never asks for it."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QComboBox, QHBoxLayout, QLineEdit, QPlainTextEdit, QSlider, QStyle,
                               QStyleOptionSlider, QTextEdit, QWidget)

from . import loudness, motion, moves, page_texts, theme
from .settings import PLAYER
from .widgets import add_shortcut, key_button, label, set_icon

_SAVED_AFTER = 600                  # ms: a slider that is dragged writes the settings once
WIDTH = 80                          # px: the line
_BY_KEY = (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason, Qt.FocusReason.ShortcutFocusReason)


class Listening(QObject):
    """The app's volume (0 to 100) and mute. ``of(ctx)`` gives the one all pages share."""
    changed = Signal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self.volume, self.muted = loudness.read(settings.section(PLAYER, loudness.DEFAULTS))
        self._save_soon = QTimer(self, singleShot=True, interval=_SAVED_AFTER, timeout=self.save)

    @property
    def loudness(self) -> float:
        """0 to 1, as the ear hears the steps of the volume."""
        return loudness.loudness(self.volume)

    def set_volume(self, percent: float):
        """Touching the volume also ends the silence."""
        self._set(min(100, max(0, round(percent))), False)

    def set_muted(self, muted: bool):
        self._set(self.volume, muted)

    def louder(self, way: int):
        self.set_volume(self.volume + way * loudness.LOUDER)

    def toggle(self):
        self.set_muted(not self.muted)

    def _set(self, volume: int, muted: bool):
        self.volume, self.muted = volume, muted
        self._save_soon.start()
        self.changed.emit()

    def save(self):
        self._save_soon.stop()
        self._settings.update_section(PLAYER, **loudness.to_save(self.volume, self.muted))

    def keep(self):
        """A change that is not saved yet is saved now: a page closes."""
        if self._save_soon.isActive():
            self.save()


def of(ctx) -> Listening:
    """The one of this app: made for the first page that asks, and gone with the window's bus."""
    return ctx.bus.findChild(Listening) or Listening(ctx.settings, ctx.bus)


class VolumeLine(QSlider):
    """A click anywhere on it goes straight there, dragging follows the mouse, and the whole height takes clicks, not only the line."""

    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)
        self.setFixedHeight(theme.KEY)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def value_at(self, x: float) -> int:
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        knob = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderHandle, self).width()
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), round(x - knob / 2), max(1, self.width() - knob))

    def mousePressEvent(self, event):           # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(True)
            self.setValue(self.value_at(event.position().x()))

    def mouseMoveEvent(self, event):            # noqa: N802
        if self.isSliderDown():
            self.setValue(self.value_at(event.position().x()))

    def mouseReleaseEvent(self, event):         # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(False)


class Volume(QWidget):
    """The speaker (a click: sound off and on) and the line, for the Player."""

    def __init__(self, listening: Listening, *, name: str = '', note: str = '', figure: bool = True, key: int = 34):
        """``note``: what the tooltips add. ``figure``: the percentage stands beside the line. ``key``: px, the speaker's width."""
        super().__init__()
        name = name or page_texts.VOLUME
        self.listening = listening
        self.possible = True                    # there is something to hear (``set_possible``)
        self._tips: dict = {}                   # what the tooltips say when there is
        self.speaker = key_button('speaker-high', page_texts.MUTE, listening.toggle, width=key)
        self.slider = VolumeLine()
        self.slider.setRange(0, 100)
        self.slider.setPageStep(loudness.LOUDER)
        self.slider.setFixedWidth(WIDTH)
        self.slider.setAccessibleName(name)
        self.slider.setToolTip(name)
        self.slider.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        if note:
            for part in (self.speaker, self.slider):
                part.setToolTip(f'{part.toolTip()}\n{note}')
                part.setAccessibleDescription(note)
        self.value = label('', 'data')
        self.value.setFixedWidth(42)
        if not figure:                          # (never setVisible(True): before it has a parent that shows a window of its own)
            self.value.hide()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        for part in (self.speaker, self.slider, self.value):
            layout.addWidget(part)
        self.slider.valueChanged.connect(listening.set_volume)
        listening.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        volume, muted = self.listening.volume, self.listening.muted
        self.slider.blockSignals(True)
        self.slider.setValue(0 if muted else volume)
        self.slider.blockSignals(False)
        self.value.setText(page_texts.MUTED if muted else f'{volume}%')
        name, before = page_texts.UNMUTE if muted else page_texts.MUTE, self.speaker.accessibleName()
        if name != before:
            if self.possible:
                self.speaker.setToolTip(self.speaker.toolTip().replace(before, name, 1))
            else:
                self._tips[self.speaker] = self._tips[self.speaker].replace(before, name, 1)
            self.speaker.setAccessibleName(name)
            set_icon(self.speaker, 'speaker-x' if muted else 'speaker-high', theme.ICON)

    def set_possible(self, possible: bool):
        """False: what is open makes no sound. Dimmed, and the tooltip says why."""
        if possible == self.possible:
            return
        self.possible = possible
        self.setEnabled(possible)
        for part in (self.speaker, self.slider):
            if possible:
                part.setToolTip(self._tips.pop(part))
            else:
                self._tips[part] = part.toolTip()
                part.setToolTip(page_texts.NOTHING_TO_HEAR)


class PageVolume(Volume):
    """The same beside the play buttons of a page that makes files: small, and it says that no file is changed by it. ``wide``: px, the line."""
    gives_way = False

    def __init__(self, ctx, *players, wide: int = WIDTH, gives_way: bool = False):
        """``players``: all that this page plays with; from now on they are as loud as the app's volume says. ``gives_way``: the window may
        become lower than it needs with this in a row of its own, because the page calls ``be_small`` then."""
        super().__init__(of(ctx), name=page_texts.LISTENING_VOLUME, note=page_texts.ONLY_HEARD, figure=False, key=30)
        self.slider.setFixedWidth(wide)
        self.freed = wide + self.layout().spacing()          # px that ``be_small`` gives free
        self.gives_way = gives_way
        self.small = False                      # only the speaker is here (``be_small``)
        self.over: _Over | None = None          # where the line is then
        for player in players:
            player.follow(self.listening)

    def add_keys(self, page: QWidget, *, up_down: bool):
        """The Player's keys for it. ``up_down``: Up and Down mean nothing else on this page."""
        _Keys(page, self, up_down)

    def minimumSizeHint(self) -> QSize:         # noqa: N802
        needs = super().minimumSizeHint()
        return QSize(needs.width(), 0) if self.gives_way else needs

    def be_small(self, small: bool, page: QWidget):
        """Only the speaker; the line opens above it, under the mouse or with the keyboard."""
        if small == self.small:
            return
        self.small = small
        if small:
            if self.over is None:
                self.over = _Over(self, page)
            self.over.take(self.slider)
        else:
            self.over.close_now()
            self.layout().insertWidget(1, self.slider)
        self.slider.show()
        self.layout().invalidate()              # else its old width counts until the next event
        self.updateGeometry()
        QWidget.setTabOrder(self.speaker, self.slider)


class _Over(QWidget):
    """The line in a small box over the page, there while the mouse or the keyboard is at the speaker or at the line."""
    STAYS = 400                 # ms after both have left

    def __init__(self, control: PageVolume, page: QWidget):
        super().__init__(page)
        self.control = control
        self._goes = QTimer(self, singleShot=True, interval=self.STAYS, timeout=self._leave)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        self.hide()
        control.speaker.installEventFilter(self)
        control.slider.installEventFilter(self)

    def take(self, slider: QSlider):
        self.layout().addWidget(slider)

    def close_now(self):
        self._goes.stop()
        self.hide()

    def eventFilter(self, part, event):         # noqa: N802
        """Of the speaker and the line alone."""
        if self.control.small:
            kind = event.type()
            if kind == QEvent.Type.Enter or kind == QEvent.Type.FocusIn and event.reason() in _BY_KEY:
                self.open()
            elif kind in (QEvent.Type.Leave, QEvent.Type.FocusOut):
                self._goes.start()
            elif kind == QEvent.Type.Hide and part is self.control.speaker:         # another page
                self.close_now()
        return False

    def enterEvent(self, _event):               # noqa: N802
        self._goes.stop()

    def leaveEvent(self, _event):               # noqa: N802
        self._goes.start()

    def open(self):
        self._goes.stop()
        if not self.control.possible:
            return
        speaker, page = self.control.speaker, self.parentWidget()
        size, spot = self.sizeHint(), speaker.mapTo(page, QPoint(0, 0))
        self.setGeometry(max(0, min(spot.x(), page.width() - size.width() - 8)), max(0, spot.y() - size.height()), size.width(), size.height())
        self.raise_()
        moves.show(self, True, duration=motion.MENU)

    def _leave(self):
        slider, speaker = self.control.slider, self.control.speaker
        by_key = self.window().testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange) and (slider.hasFocus() or speaker.hasFocus())
        if slider.isSliderDown():
            self._goes.start()
        elif not (by_key or self.underMouse() or speaker.underMouse()):
            moves.show(self, False)

    def paintEvent(self, _event):               # noqa: N802
        painter = QPainter(self)
        painter.setPen(QColor(theme.PALETTE['edge']))
        painter.setBrush(QColor(theme.PALETTE['raised']))
        theme.box(painter, QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), theme.MENU_CORNER)


class _Keys(QObject):
    """They rest while somebody types, and do nothing while the control is not there or there is nothing to hear."""

    def __init__(self, page: QWidget, control: PageVolume, up_down: bool):
        super().__init__(page)
        self.control, listening = control, control.listening
        rows = [('M', listening.toggle, page_texts.LISTEN_MUTE, control.speaker)]
        if up_down:
            rows += [('Up', lambda: listening.louder(1), page_texts.LISTEN_LOUDER, None),
                     ('Down', lambda: listening.louder(-1), page_texts.LISTEN_QUIETER, None)]
        self.shortcuts = [add_shortcut(page, keys, lambda act=act: self._pressed(act), shown_on=shown_on, what=what)
                          for keys, act, what, shown_on in rows]
        QApplication.instance().focusChanged.connect(self._focus_moved)

    def _pressed(self, act):
        if self.control.possible and self.control.isVisible():
            act()

    def _focus_moved(self, _was, now):
        for shortcut in self.shortcuts:
            shortcut.setEnabled(not _types(now))


def _types(widget) -> bool:
    return (isinstance(widget, (QLineEdit, QPlainTextEdit, QTextEdit, QAbstractSpinBox))
            or isinstance(widget, QComboBox) and widget.isEditable())
