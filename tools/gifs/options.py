"""The right column's choices: what to make, and the few things that belong to it, one to a row."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QLineEdit, QSizePolicy, QVBoxLayout, QWidget

from core import theme
from core.stepper import Stepper
from core.widgets import MenuButton, Segmented, label

from . import logic, texts

ROW, GAP = theme.KEY, 8                             # px: every row's box is this high, and all of them are as wide as the widest
ROW_LOW, GAP_LOW = theme.SMALL_KEY + 2, 6           # in a low window, where a long result has to fit under them
TWO_LINES = 32                                      # "Frames per second" beside a scroll bar
BOX = 124                    # px: at least so wide


class Pick(MenuButton):
    """A button with a list of choices that shows the chosen one."""
    picked = Signal(str)

    def __init__(self, name: str):
        super().__init__('', role='menu', tip=name)
        self.setProperty('low', True)
        self.name = name
        self.names: dict[str, str] = {}
        self._value = ''

    def set_names(self, names: dict, chosen: str):
        if names != self.names:
            self.menu.clear()
            self.names = dict(names)
            self.actions_ = {}
            for key, text in names.items():
                action = self.add_action(text, lambda _checked=False, key=key: self.picked.emit(key))
                action.setCheckable(True)
                self.actions_[key] = action
        self._value = chosen
        for key, action in self.actions_.items():
            action.setChecked(key == chosen)
        self.setText(self.names[chosen].replace('&', '&&'))
        self.setAccessibleName(f'{self.name}: {self.names[chosen]}')

    def value(self) -> str:
        return self._value


class Options(QWidget):
    """``changed(key, value)``: a choice was made; the page keeps the choices and calls ``show_choice`` again."""
    changed = Signal(str, object)

    def __init__(self, choice: dict, parent=None):
        super().__init__(parent)
        self.mode = Segmented(list(texts.MODES.items()), choice['mode'])
        for key, item in self.mode.buttons.items():
            item.setToolTip(texts.MODE_TIPS[key])
        self.mode.setAccessibleName(texts.MODE_NAME)
        self.mode.on_change(lambda key: self.changed.emit('mode', key))
        self.format = Segmented(list(logic.FORMAT_NAMES.items()), choice['format'])
        for key, item in self.format.buttons.items():
            item.setToolTip(texts.FORMAT_TIPS[key])
        self.format.setAccessibleName(texts.FORMAT)
        self.format.on_change(lambda key: self.changed.emit('format', key))
        self.size = Pick(texts.SIZE)
        self.size.setToolTip(texts.SIZE_TIP)
        self.size.picked.connect(lambda key: self.changed.emit('size', int(key)))
        self.rate = Pick(texts.FPS)
        self.rate.setToolTip(texts.FPS_TIP)
        self.rate.picked.connect(lambda key: self.changed.emit('rate', float(key)))
        self.loop = Pick(texts.LOOP)
        self.loop.picked.connect(lambda key: self.changed.emit('loop', key))
        self.limit = QLineEdit(choice['limit'])
        self.limit.setPlaceholderText(texts.LIMIT_HINT)
        self.limit.setAccessibleName(texts.LIMIT)
        self.limit.setToolTip(texts.LIMIT_TIP)
        self.limit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.limit.textChanged.connect(self._typed)
        self.which = Segmented(list(texts.WHICHES.items()), choice['which'])
        for key, item in self.which.buttons.items():
            item.setToolTip(texts.WHICH_TIPS[key])
        self.which.setAccessibleName(texts.WHICH)
        self.which.on_change(lambda key: self.changed.emit('which', key))
        self.every = self._stepper(choice, 'every', 1, 3600, texts.EVERY)
        self.every.setSuffix(f' {texts.SECONDS_UNIT}')
        self.across = self._stepper(choice, 'across', *logic.ACROSS, texts.ACROSS)
        self.down = self._stepper(choice, 'down', *logic.DOWN, texts.DOWN)
        self.picture = Segmented(list(texts.TYPES.items()), choice['picture'])
        self.picture.setAccessibleName(texts.TYPE)
        self.picture.on_change(lambda key: self.changed.emit('picture', key))

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setColumnStretch(0, 1)
        grid.setColumnMinimumWidth(1, BOX)
        self.rows: dict[str, tuple] = {}
        for place, (key, name) in enumerate((('format', texts.FORMAT), ('size', texts.SIZE), ('rate', texts.FPS),
                                             ('loop', texts.LOOP), ('limit', texts.LIMIT), ('which', texts.WHICH),
                                             ('every', texts.EVERY), ('across', texts.ACROSS), ('down', texts.DOWN),
                                             ('picture', texts.TYPE))):
            words = label(name, 'dim', wrap=True)
            control = getattr(self, key)
            words.setBuddy(control)
            wide = QSizePolicy.Policy.Ignored if control is self.limit else QSizePolicy.Policy.Expanding       # (Qt wants 140 px for any text box)
            control.setSizePolicy(wide, QSizePolicy.Policy.Expanding)
            grid.addWidget(words, place, 0)
            grid.addWidget(control, place, 1)
            self.rows[key] = words, control
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.mode.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)          # as wide as the choices below it
        layout.addWidget(self.mode)
        layout.addLayout(grid)
        for tray in (self.format, self.which, self.picture):
            for item in tray.buttons.values():
                item.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.MinimumExpanding)
        self.every.box.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        self.across.box.setSizePolicy(self.every.box.sizePolicy())
        self.down.box.setSizePolicy(self.every.box.sizePolicy())
        self.grid, self._close = grid, None
        self.be_close(False)

    def be_close(self, close: bool):
        """In a low window the rows are lower and stand closer together."""
        if close == self._close:
            return
        self._close = close
        self.grid.setVerticalSpacing(GAP_LOW if close else GAP)
        for key, (words, control) in self.rows.items():
            words.setMinimumHeight((TWO_LINES if key == 'rate' else ROW_LOW) if close else ROW)       # (it gives the row its height: a box alone could be lower)
            control.setMaximumHeight(ROW_LOW if close else ROW)

    def _stepper(self, choice: dict, key: str, low: int, high: int, name: str) -> Stepper:
        box = Stepper()
        box.setRange(low, high)
        box.setValue(choice[key])
        box.setAccessibleName(name)
        box.valueChanged.connect(lambda value: self.changed.emit(key, value))
        return box

    def _typed(self, text: str):
        wrong = logic.read_limit(text) is False
        if bool(self.limit.property('error')) != wrong:
            self.limit.setProperty('error', wrong)
            self.limit.style().unpolish(self.limit)
            self.limit.style().polish(self.limit)
        self.limit.setToolTip(texts.LIMIT_WRONG if wrong else texts.LIMIT_TIP)
        self.changed.emit('limit', text)

    def show_choice(self, choice: dict, clip, webp: bool):
        """The rows that belong to the chosen job, with the values that fit this video."""
        mode = choice['mode']
        several = choice['which'] == logic.EVERY
        shown = {logic.ANIMATION: ('format', 'size', 'rate', 'loop', 'limit'),
                 logic.STILLS: ('which', *(('every',) if several else ()), 'picture'),
                 logic.SHEET: ('across', 'down', 'picture')}[mode]
        for key, (words, control) in self.rows.items():
            words.setVisible(key in shown)
            control.setVisible(key in shown)
        item = self.format.buttons[logic.WEBP]
        item.setEnabled(webp)
        item.setToolTip(texts.FORMAT_TIPS[logic.WEBP] if webp else texts.NO_WEBP)
        kind = choice['format'] if webp else logic.GIF
        self.format.set_value(kind)
        self.loop.set_names(dict(texts.LOOPS), choice['loop'])
        longest = max(clip.video.width, clip.video.height) if clip is not None else 10 ** 6
        sizes = {str(box): f'{box} px' for box in logic.SIZES if box and box < longest}
        sizes['0'] = texts.SIZE_ORIGINAL
        wanted = str(choice['size'])
        self.size.set_names(sizes, wanted if wanted in sizes else '0')
        rates = logic.offered_rates(kind, clip) if clip is not None else logic.RATES[kind]
        current = logic.rate_for(kind, choice['rate'], clip) if clip is not None else choice['rate']
        self.rate.set_names({logic.rate_words(rate): logic.rate_words(rate) for rate in rates},
                            logic.rate_words(current if current in rates else rates[-1]))
