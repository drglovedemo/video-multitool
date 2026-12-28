"""The size calculator page: what is asked on the left, the answer for each quality in large figures on the right.

It reads no file, writes none and starts nothing: every figure changes as soon as a choice does.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from core import moves, theme, words
from core.encode.limits import DISCORD, LOOKED_UP
from core.stepper import Stepper
from core.widgets import MenuButton, Segmented, Switch, label, page, set_role

from . import logic, texts

DEFAULTS = {'mode': 'fits', 'target': 'free', 'custom_mb': 100, 'seconds': 300, 'picture': '1080', 'rate': '30',
            'codec': 'h264', 'sound': True}
FORM_NARROW, FORM_WIDE = 420, 520
LONGEST_HOURS = 99
NOTHING = '—'
MOST = 'most'                   # the extra line in "how long fits"


def usable(saved: dict) -> dict:
    """The saved choices, with the standard one in place of any that is not one of ours."""
    values = dict(DEFAULTS, **saved)
    allowed = {'mode': ('fits', 'size'), 'target': logic.TARGETS, 'picture': tuple(logic.PICTURES), 'rate': logic.RATES,
               'codec': tuple(logic.CODECS)}
    for key, choices in allowed.items():
        if values[key] not in choices:
            values[key] = DEFAULTS[key]
    for key, least, most in (('custom_mb', 1, logic.CUSTOM_MOST), ('seconds', 0, LONGEST_HOURS * 3600 + 3599)):
        if type(values[key]) is not int or not least <= values[key] <= most:
            values[key] = DEFAULTS[key]
    values['sound'] = bool(values['sound'])
    return values


def target_words(target: str) -> str:
    if target == logic.CUSTOM:
        return texts.TARGETS[target]
    return texts.TARGETS[target].format(size=words.size(DISCORD[target].megabytes * 1_000_000))


def _named(title: str, widget: QWidget, beside: QWidget | None = None) -> QVBoxLayout:
    """A control with its name above it."""
    box = QVBoxLayout()
    box.setSpacing(4)
    box.addWidget(label(title, 'dim'))
    line = QHBoxLayout()
    line.setSpacing(12)
    line.addWidget(widget)
    if beside is not None:
        line.addWidget(beside)
    line.addStretch(1)
    box.addLayout(line)
    return box


def _rule() -> QFrame:
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setProperty('role', 'divider')
    line.setFixedHeight(1)
    return line


class Answer(QWidget):
    """One line of the result: the quality's name, and its figure large on the right."""

    def __init__(self, name: str, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 8, 0, 8)
        row.setSpacing(12)
        self.name = label(name, 'heading')
        self.figure = label(NOTHING)
        self.figure.setProperty('kind', 'percent')
        self.figure.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.name)
        row.addStretch(1)
        row.addWidget(self.figure)

    def say(self, figure: str):
        self.figure.setText(figure)
        self.setAccessibleName(f'{self.name.text()}: {figure}')


class SizeCalcPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        values = usable(ctx.settings.section('size_calc', DEFAULTS))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        command = QHBoxLayout()
        command.setContentsMargins(theme.SIDE, 16, theme.SIDE, 8)
        self.modes = Segmented(list(texts.MODES.items()), values['mode'], big=True)
        command.addWidget(self.modes)
        command.addStretch(1)
        layout.addLayout(command)

        body = QHBoxLayout()
        body.setContentsMargins(theme.SIDE, 8, theme.SIDE, 14)
        body.setSpacing(48)
        body.addWidget(self._form(values), 1)
        body.addWidget(self._answers(), 1)
        body.addStretch(0)                  # on a wide window both stay at the left
        layout.addLayout(body, 1)
        self.modes.on_change(lambda mode: self._chose('mode', mode))
        self._refresh()

    # ----- the parts -----
    def _form(self, values: dict) -> QWidget:
        form = QWidget()
        form.setMinimumWidth(FORM_NARROW)
        form.setMaximumWidth(FORM_WIDE)
        box = QVBoxLayout(form)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(10)

        self.target = values['target']
        self.target_button = MenuButton(target_words(self.target), role='menu',
                                        tip=texts.TARGET_TIP.format(date=LOOKED_UP))
        self.target_button.setProperty('words', 'true')
        for target in logic.TARGETS:
            action = self.target_button.add_action(target_words(target),
                                                   lambda _checked=False, target=target: self.choose_target(target))
            action.setCheckable(True)
            action.setChecked(target == self.target)
        self.custom = Stepper()
        self.custom.setRange(1, logic.CUSTOM_MOST)
        self.custom.setSuffix(' MB')
        self.custom.box.setMinimumWidth(120)
        self.custom.setValue(values['custom_mb'])
        self.custom.setAccessibleName(texts.CUSTOM_NAME)
        self.custom.valueChanged.connect(lambda number: self._chose('custom_mb', number))

        fits = QWidget()
        fits_box = QVBoxLayout(fits)
        fits_box.setContentsMargins(0, 0, 0, 0)
        fits_box.setSpacing(10)
        fits_box.addLayout(_named(texts.LARGEST, self.target_button))
        fits_box.addWidget(self.custom, 0, Qt.AlignmentFlag.AlignLeft)
        fits_box.addStretch(1)

        length = QWidget()
        length_box = QVBoxLayout(length)
        length_box.setContentsMargins(0, 0, 0, 0)
        length_box.setSpacing(4)
        length_box.addWidget(label(texts.LENGTH, 'strong'))
        line = QHBoxLayout()
        line.setSpacing(18)
        total = values['seconds']
        self.hours, self.minutes, self.secs = Stepper(), Stepper(), Stepper()
        for stepper, name, most, value in ((self.hours, texts.HOURS, LONGEST_HOURS, total // 3600),
                                           (self.minutes, texts.MINUTES, 59, total // 60 % 60),
                                           (self.secs, texts.SECONDS, 59, total % 60)):
            stepper.setRange(0, most)
            stepper.setValue(value)
            stepper.setAccessibleName(name)
            stepper.valueChanged.connect(lambda _number: self._chose('seconds', self.seconds()))
            line.addLayout(_named(name, stepper))
        line.addStretch(1)
        length_box.addLayout(line)
        length_box.addStretch(1)

        self.asked = QStackedWidget()
        self.asked.addWidget(fits)
        self.asked.addWidget(length)
        self.asked.setFixedHeight(max(fits.sizeHint().height(), length.sizeHint().height()))
        box.addWidget(self.asked)

        self.picture = Segmented([(key, texts.FOUR_K if key == '2160' else f'{key}p') for key in logic.PICTURES], values['picture'])
        self.rate = Segmented([(rate, rate) for rate in logic.RATES], values['rate'])
        self.codec = Segmented(list(logic.CODECS.items()), values['codec'])
        for key, item in self.codec.buttons.items():
            item.setToolTip(texts.CODEC_TIPS[key])
        self.sound = Switch(texts.SOUND, values['sound'])
        box.addLayout(_named(texts.PICTURE, self.picture))
        box.addLayout(_named(texts.RATE, self.rate))
        box.addLayout(_named(texts.CODEC, self.codec))
        box.addSpacing(4)
        box.addWidget(self.sound, 0, Qt.AlignmentFlag.AlignLeft)
        box.addStretch(1)
        for name, control in (('picture', self.picture), ('rate', self.rate), ('codec', self.codec)):
            control.on_change(lambda value, name=name: self._chose(name, value))
        self.sound.toggled.connect(lambda on: self._chose('sound', on))
        return form

    def _answers(self) -> QWidget:
        side = QWidget()
        side.setMaximumWidth(FORM_WIDE)
        box = QVBoxLayout(side)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        self.about = label('', 'dim', wrap=True)
        box.addWidget(self.about)
        box.addSpacing(6)
        self.answers = {key: Answer(texts.QUALITIES[key]) for key in logic.QUALITIES}
        self.answers[MOST] = Answer(texts.MOST)
        for answer in self.answers.values():
            box.addWidget(_rule())
            box.addWidget(answer)
        self.most_words = label(texts.MOST_WORDS, 'dim', wrap=True)
        box.addWidget(self.most_words)
        box.addSpacing(16)
        self.note = label('', 'dim', wrap=True)
        box.addWidget(self.note)
        box.addStretch(1)
        return side

    # ----- choices -----
    def choose_target(self, target: str):
        self.target = target
        self.target_button.setText(target_words(target))
        self.target_button.setAccessibleName(target_words(target))
        for action, key in zip(self.target_button.menu.actions(), logic.TARGETS):
            action.setChecked(key == target)
        self._chose('target', target)

    def seconds(self) -> int:
        return self.hours.value() * 3600 + self.minutes.value() * 60 + self.secs.value()

    def _chose(self, name: str, value):
        self.ctx.settings.update_section('size_calc', **{name: value})
        self._refresh()

    # ----- the answers -----
    @moves.gliding(lambda self: [self])
    def _refresh(self):
        how_long = self.modes.value() == 'fits'
        self.asked.setCurrentIndex(0 if how_long else 1)
        self.custom.setVisible(self.target == logic.CUSTOM)
        choice = (self.picture.value(), self.rate.value(), self.codec.value(), self.sound.isChecked())
        self.answers[MOST].setVisible(how_long)
        self.most_words.setVisible(how_long)
        self.about.setText(texts.ABOUT_LONG if how_long else texts.ABOUT_BIG)
        note = texts.ROUGH
        if how_long:
            limit = logic.target_bytes(self.target, self.custom.value())
            for quality in logic.QUALITIES:
                self.answers[quality].say(self._time(logic.seconds_under(limit, quality, *choice)))
            most = logic.longest(limit, *choice)
            self.answers[MOST].say(words.clock(most) if most else NOTHING)
            if not most:
                note = texts.NOT_ONE_SECOND
        else:
            length = self.seconds()
            for quality in logic.QUALITIES:
                self.answers[quality].say(words.size(logic.bytes_for(length, quality, *choice)) if length else NOTHING)
            if not length:
                note = texts.NO_LENGTH
        warn = note == texts.NOT_ONE_SECOND
        set_role(self.note, 'warning' if warn else 'dim')
        self.note.setText(note)

    @staticmethod
    def _time(seconds: float) -> str:
        return words.clock(seconds) if seconds >= 1 else texts.UNDER_A_SECOND
