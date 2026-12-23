"""The right column's choices, one to a row: turn, crop, size, speed, sound."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from core.stepper import Stepper
from core.widgets import MenuButton, Segmented, button, label, set_role

from . import logic, texts


class Pick(MenuButton):
    """A button with a list of choices that shows the chosen one."""
    picked = Signal(str)

    def __init__(self, name: str):
        super().__init__('', role='menu', tip=name)
        self.setProperty('words', 'true')
        self.name = name
        self.names: dict[str, str] = {}
        self.choices: dict = {}
        self._value = ''

    def set_names(self, names: dict, chosen: str):
        if names != self.names:
            self.menu.clear()
            self.names = dict(names)
            self.choices = {}
            for key, text in names.items():
                action = self.add_action(text, lambda _checked=False, key=key: self.picked.emit(key))
                action.setCheckable(True)
                self.choices[key] = action
        self._value = chosen
        for key, action in self.choices.items():
            action.setChecked(key == chosen)
        self.setText(self.names[chosen].replace('&', '&&'))
        self.setAccessibleName(f'{self.name}: {self.names[chosen]}')

    def value(self) -> str:
        return self._value


class Name(QLabel):
    """A file's name on one line, shortened in its middle to what fits; all of it in the tooltip."""

    def __init__(self):
        super().__init__()
        set_role(self, 'name')
        self.full = ''
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def show_name(self, name: str):
        self.full = name
        self.setToolTip(name)
        self.setAccessibleName(name)
        self._fit()

    def _fit(self):
        self.setText(self.fontMetrics().elidedText(self.full, Qt.TextElideMode.ElideMiddle, max(0, self.width())))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()


def speed_names() -> dict[str, str]:
    return {f'{speed:g}': texts.SPEED_NORMAL if speed == 1 else f'{speed:g}×' for speed in logic.SPEEDS}


def size_names(sizes: list[int]) -> dict[str, str]:
    return {str(side): texts.SIZE_SAME if not side else f'{side}p' for side in sizes}


def shape_names() -> dict[str, str]:
    return {'off': texts.CROP_OFF, **{key: texts.CROP_ANY if key == 'free' else key for key in logic.SHAPES}}


class Options(QWidget):
    """``changed(key, value)``: 'turn', 'shape', 'size', 'speed', 'sound', 'volume' or 'choose_sound'."""
    changed = Signal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.turn = Segmented([(str(turn), f'{turn}°') for turn in logic.TURNS], '0')
        for key, item in self.turn.buttons.items():
            item.setToolTip(texts.TURN_TIPS[int(key)])
            item.setAccessibleName(texts.TURN_TIPS[int(key)])
        self.turn.setAccessibleName(texts.TURN)
        self.turn.on_change(lambda key: self.changed.emit('turn', int(key)))
        self.shape, self.size, self.speed, self.sound = (Pick(texts.CROP), Pick(texts.SIZE), Pick(texts.SPEED),
                                                         Pick(texts.SOUND))
        self.shape.setToolTip(texts.CROP_HELP)
        self.shape.picked.connect(lambda key: self.changed.emit('shape', key))
        self.size.picked.connect(lambda key: self.changed.emit('size', int(key)))
        self.speed.picked.connect(lambda key: self.changed.emit('speed', float(key)))
        self.sound.picked.connect(lambda key: self.changed.emit('sound', key))
        self.volume = Stepper()
        self.volume.setRange(*logic.VOLUME_RANGE)
        self.volume.setSuffix(' %')
        self.volume.box.setSingleStep(10)
        self.volume.setAccessibleName(texts.VOLUME)
        self.volume.setValue(100)
        self.volume.valueChanged.connect(lambda value: self.changed.emit('volume', value))
        self.choose_sound = button(texts.CHOOSE_SOUND, lambda: self.changed.emit('choose_sound', None), 'line')
        self.sound_name = Name()
        self.note = label('', 'dim', wrap=True)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(1, 1)
        for number, (words, control) in enumerate(((texts.TURN, self.turn), (texts.CROP, self.shape), (texts.SIZE, self.size),
                                                   (texts.SPEED, self.speed), (texts.SOUND, self.sound))):
            grid.addWidget(label(words, 'dim'), number, 0, Qt.AlignmentFlag.AlignVCenter)
            # AlignAbsolute: the buttons with a menu read right to left (their sign comes last), which would turn "left" around.
            grid.addWidget(control, number, 1, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignAbsolute)

        self.volume_row = QWidget()
        row = QHBoxLayout(self.volume_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.volume)
        row.addStretch(1)

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(6)
        column.addLayout(grid)
        column.addWidget(self.volume_row)
        column.addWidget(self.choose_sound, 0, Qt.AlignmentFlag.AlignLeft)
        column.addWidget(self.sound_name)
        column.addWidget(self.note)

    def show_choices(self, choices: logic.Choices, shape: str, sizes: list[int], has_sound: bool):
        if self.turn.value() != str(choices.turn):
            self.turn.set_value(str(choices.turn))
        self.shape.set_names(shape_names(), shape)
        self.size.set_names(size_names(sizes), str(choices.short_side if choices.short_side in sizes else 0))
        self.speed.set_names(speed_names(), f'{choices.speed:g}')
        sounds = texts.SOUNDS if has_sound else {key: texts.SOUNDS[key] for key in ('keep', 'replace')}
        self.sound.set_names(dict(sounds), choices.sound if choices.sound in sounds else 'keep')
        if self.volume.value() != choices.volume:
            self.volume.setValue(choices.volume)
        self.volume_row.setVisible(choices.sound == 'volume' and has_sound)
        replace = choices.sound == 'replace'
        self.choose_sound.setVisible(replace)
        self.sound_name.setVisible(replace and choices.new_sound is not None)
        self.sound_name.show_name(choices.new_sound.name if choices.new_sound else '')
        note = ('' if has_sound or replace else texts.NO_SOUND_HERE)
        if has_sound and choices.sound == 'level':
            note = texts.LEVEL_NOTE
        elif has_sound and choices.sound == 'volume' and choices.volume > 100:
            note = texts.LOUDER_NOTE
        self.note.setText(note)
        self.note.setVisible(bool(note))
