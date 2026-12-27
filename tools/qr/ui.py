"""The QR codes page: a command line, the form on the left, the code itself on the right.

The preview is made and read back on a thread while the person types; saving is a job. What is typed into the forms stays
in them: it is never written to the settings or a log.
"""
from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from core import moves, safety, theme
from core.errors import MultitoolError
from core.jobs import FAILED
from core.widgets import MenuButton, Segmented, add_shortcut, button, label, page, show_file

from . import content, draw, logic, texts
from .background import Latest
from .forms import make_forms
from .look import Colours, LogoRow, Preview, StateLine

DEFAULTS = {'kind': content.LINK, 'format': 'png', 'size': 1024, 'dark': logic.BLACK, 'light': logic.WHITE}
TYPING_PAUSE = 120          # ms without a key before the preview is made again
FORM_NARROW, FORM_WIDE = 420, 520
LINES_ROOM = 64             # px kept under the preview for its lines, so the code does not jump as they come and go


def usable(saved: dict) -> dict:
    """The saved choices, with the standard one in place of any that is not one of ours."""
    values = dict(DEFAULTS, **saved)
    allowed = {'kind': content.KINDS, 'format': logic.FORMATS, 'size': draw.SIZES}
    for key, choices in allowed.items():
        if values[key] not in choices:
            values[key] = DEFAULTS[key]
    for key in ('dark', 'light'):
        if not re.fullmatch(r'#[0-9a-f]{6}', str(values[key])):
            values[key] = DEFAULTS[key]
    return values


class SizeButton(MenuButton):
    """The PNG's size."""

    def __init__(self, size: int, chosen):
        super().__init__('', role='menu', tip=texts.SIZE_NAME)
        self.value = size
        self.actions_ = {}
        for one in draw.SIZES:
            action = self.add_action(texts.SIZE_CHOICE.format(size=one), lambda _checked=False, one=one: chosen(one))
            action.setCheckable(True)
            self.actions_[one] = action
        self.set_value(size)

    def set_value(self, size: int):
        self.value = size
        words = texts.SIZE_CHOICE.format(size=size)
        self.setText(words)
        self.setAccessibleName(f'{texts.SIZE_NAME}: {words}')
        for one, action in self.actions_.items():
            action.setChecked(one == size)


class QrPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        values = usable(ctx.settings.section('qr', DEFAULTS))
        self.content = content.EMPTY
        self.logo, self.logo_name, self.logo_number = None, '', 0       # the number tells one logo from the next
        self.made: tuple | None = None              # (what it was made from, logic.Preview), the newest
        self.saved: Path | None = None
        self.failure = ''
        self.job = None
        self.unanswered = False                     # a save whose end the page has not heard of yet
        self.previews = Latest(lambda asked: logic.preview(asked[1]), self._previewed, self)
        self.logos = Latest(draw.load_logo, self._logo_read, self)
        self.pause = QTimer(self)
        self.pause.setSingleShot(True)
        self.pause.setInterval(TYPING_PAUSE)
        self.pause.timeout.connect(self._make_preview)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._command(values))
        layout.addLayout(self._body(values), 1)
        self._changed()

    # ----- the parts -----
    def _command(self, values: dict) -> QWidget:
        line_widget = QWidget()
        line = QHBoxLayout(line_widget)
        line.setContentsMargins(theme.SIDE, 16, theme.SIDE, 8)
        line.setSpacing(0)
        self.kinds = Segmented(list(texts.KINDS.items()), values['kind'], big=True)
        for key, item in self.kinds.buttons.items():
            item.setToolTip(texts.KIND_TIPS[key])
        self.formats = Segmented(list(texts.FORMATS.items()), values['format'], big=True)
        for key, item in self.formats.buttons.items():
            item.setToolTip(texts.FORMAT_TIPS[key])
        self.size_button = SizeButton(values['size'], self._size_chosen)
        self.any_size = label(texts.ANY_SIZE, 'dim')
        self.main = button(texts.SAVE, self.save, 'main')
        line.addWidget(self.kinds)
        line.addSpacing(18)
        line.addWidget(self.formats)
        line.addSpacing(8)
        line.addWidget(self.size_button)
        line.addWidget(self.any_size)
        line.addStretch(1)
        line.addSpacing(12)
        line.addWidget(self.main)
        add_shortcut(self, 'Ctrl+S', self.save, shown_on=self.main)
        self.save_tip = self.main.toolTip()
        self.kinds.on_change(self._kind_chosen)
        self.formats.on_change(self._format_chosen)
        self._show_size(values['format'])
        return line_widget

    def _body(self, values: dict) -> QHBoxLayout:
        body = QHBoxLayout()
        body.setContentsMargins(theme.SIDE, 8, theme.SIDE, 14)
        body.setSpacing(28)
        self.forms = make_forms()
        self.form_stack = QStackedWidget()
        for form in self.forms.values():
            self.form_stack.addWidget(form)
            form.changed.connect(self._changed)
        self.form_stack.setCurrentWidget(self.forms[values['kind']])
        self.form_stack.setMinimumWidth(FORM_NARROW)
        self.form_stack.setMaximumWidth(FORM_WIDE)
        body.addWidget(self.form_stack, 1)
        right = QVBoxLayout()
        right.setSpacing(8)
        self.preview = Preview()
        self.colours = Colours(values['dark'], values['light'])
        self.colours.changed.connect(self._colours_chosen)
        self.logo_row = LogoRow(self.choose_logo, self.remove_logo)
        self.state = StateLine()
        self.state.show_file.clicked.connect(self._show_saved)
        self.advice = StateLine()
        self.warnings = StateLine()
        right.addWidget(self.preview, 1)
        right.addWidget(self.colours)
        right.addWidget(self.logo_row)
        lines = QWidget()
        lines.setMinimumHeight(LINES_ROOM)
        under = QVBoxLayout(lines)
        under.setContentsMargins(0, 0, 0, 0)
        under.setSpacing(8)
        for one in (self.state, self.advice, self.warnings):
            under.addWidget(one)
        under.addStretch(1)
        right.addWidget(lines)
        body.addLayout(right, 1)
        return body

    # ----- choices -----
    def kind(self) -> str:
        return self.kinds.value()

    def form(self):
        return self.forms[self.kind()]

    @moves.gliding(lambda self: [self])
    def _kind_chosen(self, kind: str):
        self.form_stack.setCurrentWidget(self.forms[kind])
        self.ctx.settings.update_section('qr', kind=kind)
        self._changed()

    @moves.gliding(lambda self: [self])
    def _format_chosen(self, format_: str):
        self.ctx.settings.update_section('qr', format=format_)
        self._show_size(format_)
        self._forget_outcome()

    def _size_chosen(self, size: int):
        self.size_button.set_value(size)
        self.ctx.settings.update_section('qr', size=size)
        self._forget_outcome()

    def _show_size(self, format_: str):
        self.size_button.setVisible(format_ == 'png')
        self.any_size.setVisible(format_ != 'png')

    def _colours_chosen(self):
        self.ctx.settings.update_section('qr', dark=self.colours.dark, light=self.colours.light)
        self._changed()

    def _forget_outcome(self):
        """Something is chosen anew: what was said about the last save is over."""
        self.saved, self.failure = None, ''
        self._refresh()

    # ----- the logo -----
    def choose_logo(self):
        chosen, _ = QFileDialog.getOpenFileName(
            self, texts.LOGO_TITLE, '',
            f'{texts.PICTURES} (*.png *.jpg *.jpeg *.webp *.gif *.bmp);;{texts.ALL_FILES} (*)')
        if chosen:
            self.set_logo(chosen)

    def set_logo(self, path):
        self.logos.ask(Path(path))
        self.logo_row.show_logo(self.logo_name, reading=True)
        self._forget_outcome()

    def _logo_read(self, path, answer):
        problem = ''
        if isinstance(answer, Exception):
            problem = str(answer) if isinstance(answer, MultitoolError) else texts.BAD_LOGO
        else:
            self.logo, self.logo_name = answer, path.name
            self.logo_number += 1
        self.logo_row.show_logo(self.logo_name)
        self._changed()
        if problem:                     # after _changed, which forgets old outcomes
            self.failure = problem
            self._refresh()

    def remove_logo(self):
        self.logos.forget()
        self.logo, self.logo_name = None, ''
        self.logo_number += 1
        self.logo_row.show_logo('')
        self._changed()

    # ----- the preview -----
    def _made_from(self) -> tuple:
        return self.content.payload, self.colours.dark, self.colours.light, self.logo_number

    def request(self) -> logic.Request:
        return logic.Request(payload=self.content.payload, kind=self.kind(), host=self.content.host,
                             dark=self.colours.dark, light=self.colours.light, logo=self.logo,
                             format=self.formats.value(), size=self.size_button.value)

    def _changed(self):
        self.content = content.build(self.kind(), self.form().data())
        self.form().show_content(self.content)
        self.saved, self.failure = None, ''
        if not self.content.ready:
            self.pause.stop()
            self.previews.forget()
            self.made = None
        elif self.current() is None:
            self.pause.start()
        self._refresh()

    def _make_preview(self):
        if self.content.ready:
            self.previews.ask((self._made_from(), self.request()))
            self._refresh()

    def _previewed(self, asked, answer):
        if isinstance(answer, Exception):
            self.ctx.log(f'QR preview failed: {type(answer).__name__}')         # its words could quote what was typed
            answer = logic.Preview(problem=texts.UNEXPECTED)
        self.made = (asked[0], answer)
        self._refresh()

    def current(self) -> logic.Preview | None:
        """The preview of exactly what is chosen now, if there is one yet."""
        return self.made[1] if self.made is not None and self.made[0] == self._made_from() else None

    # ----- saving -----
    def saving(self) -> bool:
        """Until the answer is here: a quick job ends before the page hears of it."""
        return self.unanswered

    def can_save(self) -> bool:
        current = self.current()
        return (self.content.ready and not self.saving() and not self.logos.busy
                and not (current is not None and current.problem))

    def save(self):
        if not self.can_save():
            return
        request, root = self.request(), safety.output_folder()
        self.saved, self.failure = None, ''

        def work(job):
            try:
                return logic.save(self.ctx.guard(root), request, job.token.check)
            except (MultitoolError, OSError):
                raise
            except Exception as error:          # its words could quote what was typed: only its kind is logged
                job.log(type(error).__name__)
                raise draw.QrError(texts.UNEXPECTED) from None
        self.unanswered = True
        self.job = self.ctx.jobs.submit(texts.JOB_SAVE, texts.TITLE, work, on_done=self._save_over)
        self.ctx.bus.status.emit('qr', texts.STATUS_SAVING)
        self._refresh()

    def _save_over(self, path):
        self.unanswered = False
        self.ctx.bus.status.emit('qr', '')
        if path is not None:
            self.saved = path
        elif self.job.state == FAILED:
            self.failure = self.job.error
        self._refresh()

    def _show_saved(self):
        if self.saved is not None:
            show_file(self.saved, self)

    # ----- what is shown -----
    @moves.gliding(lambda self: [self.preview, self.main.parentWidget(), self.state.parentWidget()])
    def _refresh(self):
        current = self.current()
        if not self.content.ready:
            self.preview.say(self.content.problem or texts.EMPTY)
        elif current is not None and current.picture is None:
            self.preview.say(current.problem, problem=True)
        elif self.made is not None and self.made[1].picture is not None:         # the last one stays until the next
            self.preview.show_picture(self.made[1].picture)
        else:
            self.preview.say(texts.MAKING)
        self._refresh_lines(current)
        saving = self.saving()
        self.main.setText(texts.SAVING if saving else texts.SAVE)
        self.main.setAccessibleName(self.main.text())
        self.main.setEnabled(self.can_save())
        why = ''
        if not self.content.ready:
            why = self.content.problem or texts.NOTHING_YET
        elif current is not None:
            why = current.problem
        self.main.setToolTip(why or self.save_tip)

    def _refresh_lines(self, current):
        self.advice.say('')
        if self.saving():
            self.state.say('')                  # the button and the bottom bar say it
        elif self.failure:
            self.state.say(self.failure, 'warning', 'warning')
        elif self.saved is not None:
            self.state.say(texts.SAVED.format(name=self.saved.name), 'check', show_file=True)
            self.advice.say(texts.QUIET_ADVICE, role='dim')
        elif current is not None and current.picture is not None:
            if current.problem:
                self.state.say(current.problem, 'warning', 'warning')
            else:
                self.state.say(texts.READS_BACK, 'check')
        elif self.content.ready and current is None:
            self.state.say(texts.MAKING, role='dim')
        else:
            self.state.say('')                  # the empty preview says it
        cautions = current.warnings if current is not None and current.picture is not None else ()
        self.warnings.say('\n'.join(cautions), 'warning' if cautions else '', 'warning' if cautions else '')

    # ----- the page as a whole -----
    def shown(self):
        """Typing can start at once."""
        self.form().first.setFocus()

    def shutdown(self):
        self.pause.stop()
        self.previews.stop()
        self.logos.stop()
