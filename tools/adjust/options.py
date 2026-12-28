"""The right column's choices, one to a row: turn, mirror, crop, size, speed, sound."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSlider, QVBoxLayout, QWidget

from core import theme
from core.stepper import Stepper
from core.widgets import MenuButton, Segmented, Switch, label, set_role, tab_focus

from . import logic, texts

ROWS, ROWS_CLOSE = 8, 4         # px between the rows, and in a low window
_SIDE = 17                      # px beside the words in a button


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


class FileKey(QPushButton):
    """The button that chooses a file, with the name of the chosen one, shortened in its middle to what fits."""

    def __init__(self, slot):
        super().__init__()
        self.setProperty('role', 'line')
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        tab_focus(self)
        self.clicked.connect(slot)
        self.full = ''

    def show_file(self, ask: str, name: str):
        self.full = name or ask
        self.setToolTip(f'{name}\n{ask}' if name else ask)
        self.setAccessibleName(f'{ask} {name}'.strip())
        self._fit()

    def _fit(self):
        words = self.fontMetrics().elidedText(self.full, Qt.TextElideMode.ElideMiddle, max(0, self.width() - 2 * _SIDE))
        self.setText(words.replace('&', '&&'))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()


class Options(QWidget):
    """``changed(key, value)``: 'turn', 'mirror', 'shape', 'size', 'speed', 'sound', 'volume', 'music' or 'choose_sound'.

    The names stand at the left; every box begins at the same place, ends at the right edge and has the height of a menu."""
    changed = Signal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.turn = Segmented([(str(turn), f'{turn}°') for turn in logic.TURNS], '0')
        for key, item in self.turn.buttons.items():
            item.setToolTip(texts.TURN_TIPS[int(key)])
            item.setAccessibleName(texts.TURN_TIPS[int(key)])
            item.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.MinimumExpanding)
        self.turn.setAccessibleName(texts.TURN)
        self.turn.on_change(lambda key: self.changed.emit('turn', int(key)))
        self.mirror = Switch(tip=texts.MIRROR_TIP)
        self.mirror.setAccessibleName(texts.MIRROR)
        self.mirror.toggled.connect(lambda on: self.changed.emit('mirror', on))
        self.shape, self.size, self.speed, self.sound = (Pick(texts.CROP), Pick(texts.SIZE), Pick(texts.SPEED),
                                                         Pick(texts.SOUND))
        self.shape.setToolTip(texts.CROP_HELP)
        self.shape.picked.connect(lambda key: self.changed.emit('shape', key))
        self.size.picked.connect(lambda key: self.changed.emit('size', int(key)))
        self.speed.picked.connect(lambda key: self.changed.emit('speed', float(key)))
        self.sound.picked.connect(lambda key: self.changed.emit('sound', key))
        self.choose_sound = FileKey(lambda: self.changed.emit('choose_sound', None))
        self.volume = Stepper()
        self.volume.setRange(*logic.VOLUME_RANGE)
        self.volume.setSuffix(' %')
        self.volume.box.setSingleStep(10)
        self.volume.setAccessibleName(texts.VOLUME)
        self.volume.setValue(100)
        self.volume.valueChanged.connect(lambda value: self.changed.emit('volume', value))
        self.music = QSlider(Qt.Orientation.Horizontal)
        self.music.setRange(0, 100)
        self.music.setPageStep(10)
        self.music.setAccessibleName(texts.MUSIC_LOUD)
        self.music.setToolTip(texts.MUSIC_TIP)
        self.music.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.music.valueChanged.connect(lambda value: self.changed.emit('music', value))
        self.music_place = label('', 'data')
        self.music_place.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.music_place.setFixedWidth(self.music_place.fontMetrics().horizontalAdvance('100 %') + 8)
        self.note = label('', 'dim', wrap=True)

        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(0)
        self.grid.setVerticalSpacing(ROWS)
        # The names, a gap, the room a switch keeps for its focus ring (so that its track begins where the boxes do), and the boxes.
        self.grid.setColumnMinimumWidth(1, 10 - Switch.MARGIN)
        self.grid.setColumnMinimumWidth(2, Switch.MARGIN)
        self.grid.setColumnStretch(3, 1)
        mirror_row = _row(self.mirror, None)
        self.volume_row, self.music_row = _row(self.volume, None), _row(self.music, self.music_place)
        for number, (words, control) in enumerate(((texts.TURN, self.turn), (texts.MIRROR, mirror_row), (texts.CROP, self.shape),
                                                   (texts.SIZE, self.size), (texts.SPEED, self.speed), (texts.SOUND, self.sound),
                                                   ('', self.choose_sound), ('', self.volume_row), (texts.MUSIC, self.music_row))):
            if words:
                self.music_name = label(words, 'dim')       # the last one: it comes and goes with its row
                self.grid.addWidget(self.music_name, number, 0, Qt.AlignmentFlag.AlignVCenter)
            if not isinstance(control, (FileKey, QSlider)) and control not in (self.volume_row, self.music_row):
                control.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            first = 2 if control is mirror_row else 3
            self.grid.addWidget(control, number, first, 1, 4 - first)
        self.turn.setFixedHeight(theme.KEY)

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(ROWS)
        column.addLayout(self.grid)
        column.addWidget(self.note)

    def be_close(self, close: bool):
        """In a low window the rows stand closer together."""
        gap = ROWS_CLOSE if close else ROWS
        if self.grid.verticalSpacing() != gap:
            self.grid.setVerticalSpacing(gap)
            self.layout().setSpacing(gap)

    def show_choices(self, choices: logic.Choices, shape: str, sizes: list[int], has_sound: bool):
        if self.turn.value() != str(choices.turn):
            self.turn.set_value(str(choices.turn))
        if self.mirror.isChecked() != choices.mirror:
            self.mirror.setChecked(choices.mirror)
        self.shape.set_names(shape_names(), shape)
        self.size.set_names(size_names(sizes), str(choices.short_side if choices.short_side in sizes else 0))
        self.speed.set_names(speed_names(), f'{choices.speed:g}')
        sounds = texts.SOUNDS if has_sound else {key: texts.SOUNDS[key] for key in ('keep', *logic.WITH_FILE)}
        self.sound.set_names(dict(sounds), choices.sound if choices.sound in sounds else 'keep')
        if self.volume.value() != choices.volume:
            self.volume.setValue(choices.volume)
        if self.music.value() != choices.music:
            self.music.setValue(choices.music)
        self.music_place.setText(f'{choices.music} %')
        self.volume_row.setVisible(choices.sound == 'volume' and has_sound)
        music, with_file = choices.sound == 'music', choices.sound in logic.WITH_FILE
        self.choose_sound.setVisible(with_file)
        self.choose_sound.show_file(texts.CHOOSE_SONG if music else texts.CHOOSE_SOUND, choices.new_sound.name if choices.new_sound else '')
        for part in (self.music_row, self.music_name):
            part.setVisible(music and choices.new_sound is not None)
        note = ('' if has_sound or with_file else texts.NO_SOUND_HERE)
        if has_sound and choices.sound == 'level':
            note = texts.LEVEL_NOTE
        elif has_sound and choices.sound == 'volume' and choices.volume > 100:
            note = texts.LOUDER_NOTE
        self.note.setText(note)
        self.note.setVisible(bool(note))


def _row(first: QWidget, last: QWidget | None) -> QWidget:
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(4)
    if last is None:
        layout.addWidget(first)
        layout.addStretch(1)
    else:
        layout.addWidget(first, 1)
        layout.addWidget(last)
    return row
