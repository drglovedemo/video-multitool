"""The command line of Convert: one sentence that says what is made, the one action at its end, and "More options" under it."""
from __future__ import annotations

import threading
from contextlib import nullcontext

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QSpacerItem, QVBoxLayout, QWidget

from core import encode, motion, moves, theme
from core.encode import limits
from core.errors import MultitoolError
from core.flow import FlowRow
from core.widgets import MenuButton, Segmented, Switch, button, label, set_role

from . import logic, texts


class Pick(MenuButton):
    """A button with a list of choices that shows the chosen one."""
    picked = Signal(str)

    def __init__(self, names: dict, name: str, *, tips: dict | None = None, data: bool = False):
        super().__init__('', role='menu')
        self.setProperty('words', 'false' if data else 'true')
        self.name = name
        self.setToolTip(name)
        self.actions_: dict[str, object] = {}
        self._tips = tips or {}
        self._value = ''
        self.set_names(names)

    def set_names(self, names: dict, tips: dict | None = None):
        self._tips = self._tips if tips is None else tips
        self.menu.clear()
        self.actions_ = {}
        for key, text in names.items():
            action = self.add_action(text, lambda _checked=False, key=key: self._pick(key), self._tips.get(key, ''))
            action.setCheckable(True)
            self.actions_[key] = action
        self.names = names
        if self._value:
            self.set_value(self._value)

    def _pick(self, key: str):
        self.set_value(key)
        self.picked.emit(key)

    def set_value(self, key: str):
        key = key if key in self.names else next(iter(self.names))
        self._value = key
        self.setText(self.names[key].replace('&', '&&'))
        self.setAccessibleName(f'{self.name}: {self.names[key]}')
        for other, action in self.actions_.items():
            action.setChecked(other == key)

    def value(self) -> str:
        return self._value

    def offer(self, key: str, possible: bool, why: str = ''):
        """Switch one choice off, saying why."""
        action = self.actions_[key]
        action.setEnabled(possible)
        action.setToolTip(self._tips.get(key, '') if possible else why)


class CommandLine(QWidget):
    """``changed``: another choice was made (``choice`` has all of them). ``pressed``: Convert or Stop."""
    changed = Signal()
    pressed = Signal()
    _engine_known = Signal(object, object)

    def __init__(self, choice: dict, parent=None):
        super().__init__(parent)
        self.choice = dict(choice)
        self._engine = None                 # core.encode.Engine once it is known (asked in the background)
        self._asking = False
        self.preset = Segmented(list(texts.PRESETS.items()), choice['preset'], big=True)
        for key, item in self.preset.buttons.items():
            item.setToolTip(texts.PRESET_TIPS[key])
        self.preset.on_change(lambda key: self._set('preset', key))

        self.fit = QLineEdit()
        self.fit.setProperty('big', True)
        self.fit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.fit.setFixedWidth(84)
        self.fit.setAccessibleName(texts.FIT_NAME)
        self.fit.setToolTip(texts.FIT_NAME)
        self.fit.editingFinished.connect(self._fit_typed)
        self.fit.textEdited.connect(lambda _text: self._fit_wrong(False))
        self.discord = Pick({key: texts.DISCORD_NAMES[key].format(size=logic.megabytes_words(limit.megabytes))
                             for key, limit in limits.DISCORD.items()}, texts.FIT_UNDER)
        self.discord.setToolTip(texts.DISCORD_TIP.format(date=limits.LOOKED_UP))
        self.quality = Pick(texts.QUALITIES, texts.QUALITY)
        self.format = Pick(texts.FORMATS, texts.FORMAT, tips=texts.FORMAT_TIPS, data=True)
        self.fixed = label('', 'dim')
        self.words_fit, self.words_quality, self.words_as = (label(text, 'dim') for text in (
            texts.FIT_UNDER, texts.QUALITY, texts.AS))
        self.more = button(texts.MORE_OPTIONS, self.toggle_more)
        self.main = button(texts.CONVERT, self.pressed.emit, 'main')
        line = QHBoxLayout()
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(0)
        line.addWidget(self.preset)
        line.addSpacing(18)
        self._gaps = {}
        for widget, space in ((self.words_fit, 8), (self.fit, 14), (self.discord, 8), (self.words_quality, 8),
                              (self.quality, 14), (self.words_as, 8), (self.format, 8), (self.fixed, 8)):
            line.addWidget(widget)
            self._gaps[widget] = space, QSpacerItem(space, 1)
            line.addItem(self._gaps[widget][1])
        line.addWidget(self.more)
        line.addStretch(1)
        line.addWidget(self.main)
        self.line = line

        self.size = Pick(texts.SIZES, texts.SIZE)
        self.rate = Pick(texts.RATES, texts.RATE)
        self.codec = Pick(texts.CODECS, texts.CODEC, tips=texts.CODEC_TIPS)
        self.sound = Pick(texts.SOUNDS, texts.SOUND)
        self.graphics_card = Switch(texts.GRAPHICS_CARD, choice['graphics_card'])
        self.graphics_card.toggled.connect(lambda on: self._set('graphics_card', on))
        self.beside = Switch(texts.BESIDE, choice['beside'])
        self.beside.setToolTip(texts.BESIDE_TIP)
        self.beside.toggled.connect(lambda on: self._set('beside', on))
        self.options: dict[str, QWidget] = {}
        self.under = QWidget()
        under = FlowRow(self.under, spacing=18)
        for key, name in (('size', texts.SIZE), ('rate', texts.RATE), ('codec', texts.CODEC), ('sound', texts.SOUND),
                          ('graphics_card', ''), ('beside', '')):
            pair = QWidget()
            row = QHBoxLayout(pair)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(8)
            if name:                            # a switch says its own name
                row.addWidget(label(name, 'dim'))
            row.addWidget(getattr(self, key))
            under.addWidget(pair)
            self.options[key] = pair
        self.under.setVisible(False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(theme.SIDE, 16, theme.SIDE, 8)
        layout.setSpacing(8)
        layout.addLayout(line)
        layout.addWidget(self.under)

        for key in ('discord', 'quality', 'format', 'size', 'rate', 'codec', 'sound'):
            getattr(self, key).picked.connect(lambda value, key=key: self._set(key, value))
        self._engine_known.connect(self._learn)
        self._show()

    # ----- choices -----
    def _set(self, key: str, value):
        self.choice[key] = value
        if key in ('format', 'codec'):
            self.choice['codec'] = logic.codec_for(self.choice['format'], self.choice['codec'])
        with moves.around(self):
            self._show()
        self.changed.emit()

    def _fit_typed(self):
        number = logic.read_megabytes(self.fit.text())
        self._fit_wrong(number is None)
        if number is not None and number != self.choice['megabytes']:
            self._set('megabytes', number)
        elif number is not None:
            self.fit.setText(logic.megabytes_words(number))

    def _fit_wrong(self, wrong: bool):
        if bool(self.fit.property('error')) != wrong:
            self.fit.setProperty('error', wrong)
            self.fit.style().unpolish(self.fit)
            self.fit.style().polish(self.fit)
        self.fit.setToolTip(texts.FIT_WRONG if wrong else texts.FIT_NAME)

    def ready(self) -> bool:
        """False while the size box holds something that is no size (its outline is amber, its tooltip says so)."""
        if self.choice['preset'] == logic.SMALLER:
            self._fit_typed()
            if self.fit.property('error'):
                self.fit.setFocus()
                return False
        return True

    def _show(self):
        """Put the chosen values on the controls and show those that belong to the preset."""
        choice, preset = self.choice, self.choice['preset']
        self.fit.setText(logic.megabytes_words(choice['megabytes']))
        self._fit_wrong(False)
        for key in ('discord', 'quality', 'format', 'size', 'rate', 'codec'):
            getattr(self, key).set_value(choice[key])
        fixed_kind = preset in (logic.PHONE, logic.TV)
        names = texts.SOUND_NAMES[preset]
        if self.sound.names is not names:
            self.sound.set_names(names, texts.SOUND_SMALLER_TIPS if preset == logic.SMALLER else {})
        self.sound.set_value(choice['sound'])
        own = preset in (logic.SMALLER, logic.CUSTOM)
        for widget, shown in ((self.words_fit, preset in (logic.SMALLER, logic.DISCORD_)), (self.fit, preset == logic.SMALLER),
                              (self.discord, preset == logic.DISCORD_), (self.words_quality, preset == logic.CUSTOM),
                              (self.quality, preset == logic.CUSTOM), (self.words_as, own), (self.format, own),
                              (self.fixed, fixed_kind)):
            widget.setVisible(shown)
            space, gap = self._gaps[widget]
            gap.changeSize(space if shown else 0, 1)
        self.line.invalidate()
        self.fixed.setText(texts.PHONE_WORDS if preset == logic.PHONE else texts.TV_WORDS)
        for key, pair in self.options.items():
            pair.setVisible(key in logic.OPTIONS[preset])
        for key in logic.CODECS:
            fits = key in encode.settings.FORMATS[choice['format']]
            self.codec.actions_[key].setVisible(fits)
            made = self._engine is None or key in self._engine.formats().get(choice['format'], ())
            self.codec.offer(key, made, texts.CODEC_MISSING)
        self._show_graphics()

    def _show_graphics(self):
        codec = logic.settings_of({**self.choice, 'graphics_card': False}).codec
        known = self._engine is not None
        possible = known and self._engine.graphics(codec) is not None
        self.graphics_card.setEnabled(possible)
        self.graphics_card.blockSignals(True)
        self.graphics_card.setChecked(self.choice['graphics_card'] and possible)
        self.graphics_card.blockSignals(False)
        self.graphics_card.setToolTip(texts.GRAPHICS_CARD_TIP if possible else
                                      texts.GRAPHICS_CARD_NONE if known else texts.GRAPHICS_CARD_LOOKING)

    # ----- what this computer can do -----
    def ask_engine(self):
        """Once, in the background: which codecs ffmpeg has and whether the graphics card works. Missing: nothing is said here
        (the bottom bar and Settings do)."""
        if self._engine is not None or self._asking:
            return
        self._asking = True

        def ask():
            found = None
            try:
                found = encode.engine()
                for codec in ('h264', 'hevc'):
                    found.find_graphics(codec)
            except (MultitoolError, OSError):
                pass
            try:
                self._engine_known.emit(found, None)
            except RuntimeError:            # the window is gone
                pass
        threading.Thread(target=ask, name='ask-ffmpeg', daemon=True).start()

    def _learn(self, engine, _none):
        self._asking = False
        self._engine = engine
        self._show()

    # ----- the action -----
    def toggle_more(self):
        opened = self.under.isHidden()
        with moves.around(self):
            self.under.setVisible(opened)
            self.more.setText(texts.FEWER_OPTIONS if opened else texts.MORE_OPTIONS)
        self.more.setAccessibleName(self.more.text())
        if opened:
            self.ask_engine()

    def show_working(self, working: bool, stopping: bool = False, able: bool = True):
        """"Convert" (switched off when there is nothing to do), "Stop" in its place while it works."""
        says = texts.STOPPING if stopping else texts.STOP if working else texts.CONVERT
        with moves.change(self, lambda: [self.main], duration=motion.QUICK) if says != self.main.text() else nullcontext():
            set_role(self.main, 'line' if working else 'main')
            self.main.setFont(theme.font(theme.STRONG, 600))
            self.main.setText(says)
        self.main.setAccessibleName(self.main.text())
        self.main.setEnabled(not stopping if working else able)
        self.main.setToolTip('' if working or able else texts.NOTHING_TO_DO)
