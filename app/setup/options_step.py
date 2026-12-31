"""The setup window's third step: what most people look for in Settings, in one place. Every switch shows how things are now (on a new
installation "Start menu" starts on); nothing changes until Continue. What could not be done is said in one line, and the next
Continue goes on."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from core import applog, system
from core.settings import REOPEN_LIST
from core.widgets import SettingGroup, SettingRow, Switch, button, label

from .. import autostart, fileassoc, rightclick, startmenu, tray
from ..moving import texts as moving_texts
from ..moving.mover import SAID_KEY, named
from ..openwith import standard
from . import texts


MOVE = 'move'                           # done first and on its own: the app restarts, and the new copy does the others


@dataclass
class Option:
    key: str
    title: str
    state: str                          # 'on', 'off', or 'moved' (on for the app where it was before)
    change: Callable[[bool], object]
    note: str = ''
    wanted: bool | None = None          # how the switch starts, when that is not how things are
    outside: bool = True                # it writes outside the app's own settings: not on the window's thread

    @property
    def starts(self) -> bool:
        return self.state != 'off' if self.wanted is None else self.wanted

    def needs(self, on: bool) -> bool:
        return self.state != ('on' if on else 'off')


def _state(read) -> str:
    try:
        return read()
    except OSError as error:            # it cannot be read: shown as off; switching it on then says why
        applog.write(f'Setup could not read an option: {error}')
        return 'off'


def _saved(settings, name: str, key: str, title: str, usual: bool) -> Option:
    """One that is only a setting of the app: ``key`` in the settings file."""
    value = settings.get(key)
    on = value if isinstance(value, bool) else usual
    return Option(name, title, 'on' if on else 'off', lambda now: settings.set(key, now), outside=False)


def _open_with(on: bool, stop=lambda: False):
    if system.IS_MAC:
        if on:                          # a Mac has nothing to take back
            fileassoc.make_standard_mac(stop)
    else:
        fileassoc.set_up_windows() if on else fileassoc.remove_windows()


def _opens_now() -> str:
    """Windows: how things really are, once the app is registered: "MP4, MKV and 5 more open with it"."""
    try:
        if system.IS_WINDOWS and fileassoc.windows_state() == 'on':
            return standard.sentence(standard.now())
    except OSError:
        pass
    return ''


def options(settings, new: bool, mover=None) -> list[Option]:
    """What this computer has, in the order it is shown. ``new``: the first start of a new installation. ``mover``: the app can move itself
    (``app.moving.mover``); not offered where it is in its place."""
    found = []
    if mover is not None and mover.offered:
        found.append(Option(MOVE, named(texts.OPTION_MOVE), 'off', lambda on: None, note=named(texts.OPTION_MOVE_NOTE), wanted=new and mover.usual))
    if system.IS_WINDOWS:
        state = _state(startmenu.state)
        found.append(Option('start_menu', texts.OPTION_START_MENU, state, lambda on: startmenu.turn_on() if on else startmenu.turn_off(),
                            wanted=True if new and not startmenu.foreign() else None))
    if tray.available():
        found.append(_saved(settings, 'tray', tray.SETTING, texts.OPTION_TRAY, False))
    if system.IS_WINDOWS:
        found.append(Option('start', texts.OPTION_START, _state(autostart.state), lambda on: autostart.turn_on() if on else autostart.turn_off()))
    if system.IS_WINDOWS or system.IS_MAC:
        found.append(Option('open_with', texts.OPTION_OPEN_WITH, _state(fileassoc.windows_state) if system.IS_WINDOWS else 'off', _open_with,
                            note=_opens_now() or (texts.OPEN_WITH_THEN if system.IS_WINDOWS else texts.OPEN_WITH_THEN_MAC)))
    if system.IS_WINDOWS:
        line = texts.RIGHT_CLICK_LABEL          # read now, in the language setup speaks: the change runs later
        found.append(Option('right_click', texts.OPTION_RIGHT_CLICK, _state(lambda: rightclick.state(entry=rightclick.QUEUE_ID)),
                            lambda on: rightclick.turn_on(line, entry=rightclick.QUEUE_ID) if on else rightclick.turn_off(entry=rightclick.QUEUE_ID),
                            note=texts.RIGHT_CLICK_MORE))
    found.append(_saved(settings, 'reopen_list', REOPEN_LIST, texts.OPTION_REOPEN, True))
    return found


class OptionsStep(QWidget):
    def __init__(self, ctx, new: bool, back, go_on, where: str, mover=None):
        super().__init__()
        self.ctx, self._go_on, self.mover = ctx, go_on, mover
        self.options = options(ctx.settings, new, mover)
        self.opens_videos = False           # "Open video files" was switched on: Windows' own page follows at the end of setup
        self.switches: dict[str, Switch] = {}
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(16)
        column.addWidget(label(texts.OPTIONS_TITLE, 'title'))
        group = SettingGroup('')
        group.heading.setVisible(False)
        for option in self.options:
            switch = Switch(checked=option.starts)
            switch.setAccessibleName(option.title)
            self.switches[option.key] = switch
            group.add(SettingRow(option.title, option.note, switch))
        column.addWidget(group)
        self.said = label(' ', 'warning', wrap=True)        # its line is there from the start, so nothing moves
        column.addWidget(self.said)
        column.addWidget(label(texts.OPTIONS_LATER, 'small', wrap=True))
        column.addStretch()
        buttons = QHBoxLayout()
        self.back = button(texts.BUTTON_BACK, back, 'outlined')
        buttons.addWidget(self.back)
        buttons.addSpacing(8)
        buttons.addWidget(label(where, 'small'))
        buttons.addStretch()
        self.go_on = button(texts.BUTTON_CONTINUE, self.apply, 'primary')
        buttons.addWidget(self.go_on)
        column.addLayout(buttons)

    def apply(self):
        """Continue: what differs from how things are is done, the rest is left alone."""
        changes = [(option, self.switches[option.key].isChecked()) for option in self.options]
        changes = [(option, on) for option, on in changes if option.needs(on)]
        for option, on in changes:
            if not option.outside:
                option.change(on)
                option.state = 'on' if on else 'off'
        outside = [(option, on) for option, on in changes if option.outside]
        self.opens_videos = any(option.key == 'open_with' and on for option, on in outside)
        if self.mover is not None and self.mover.offered:
            self.ctx.settings.set(SAID_KEY, True)       # asked: the window does not ask again
        if any(option.key == MOVE for option, _on in outside):
            self._move({option.key: on for option, on in outside if option.key != MOVE})
            return
        if not outside:
            self._go_on()
            return
        self._busy(True)
        self.said.setText(texts.OPTIONS_WORKING)
        self.ctx.jobs.submit(texts.OPTIONS_JOB, 'settings', lambda job: _carry_out(outside, lambda: job.token.cancelled), on_done=self._done, ask_before_close=False)

    # ----- moving -----
    def _move(self, others: dict):
        """The other choices go along: the new copy carries them out, so that they lead to its place."""
        self._busy(True)
        self.said.setText(texts.OPTIONS_WORKING)
        self.mover.changed.connect(self._moving)
        self.mover.failed.connect(self._stays)
        self.mover.start({'setup': True, 'options': others})

    def _moving(self):
        job = self.mover.job
        if job is not None and job.message:
            self.said.setText(job.message)

    def _stays(self, why: str):
        self.mover.changed.disconnect(self._moving)
        self.mover.failed.disconnect(self._stays)
        self._busy(False)
        self.say_why(why)

    def say_why(self, why: str):
        """It could not be moved: said once, and the next Continue goes on without it."""
        if MOVE in self.switches:
            self.switches[MOVE].setChecked(False)
        self.said.setText(moving_texts.STAYS.format(reason=why).strip() if why else ' ')

    def _busy(self, busy: bool):
        for widget in (self.back, self.go_on, *self.switches.values()):
            widget.setEnabled(not busy)

    def _done(self, failed):
        self._busy(False)
        if not failed:
            self._go_on()
            return
        now = {option.key: option.state for option in options(self.ctx.settings, new=False)}
        for option in self.options:
            switch = self.switches[option.key]
            if option.outside and not (option.key == 'open_with' and system.IS_MAC):
                switch.setChecked(now.get(option.key, 'off') != 'off')
            option.state = 'on' if switch.isChecked() else 'off'        # said once: the next Continue goes on
        self.said.setText(texts.OPTIONS_FAILED.format(what=', '.join(texts.NOT_DONE[key] for key in failed)))


def carry(settings, choices: dict, stop=lambda: False) -> list[str]:
    """In a job of the copy that has just moved: what was chosen before. The names of what could not be done, in words."""
    there = {option.key: option for option in options(settings, new=False)}
    changes = [(there[key], on) for key, on in choices.items() if key in there and isinstance(on, bool) and there[key].needs(on)]
    return [texts.NOT_DONE[key] for key in _carry_out(changes, stop)]


def _carry_out(changes, stop=lambda: False) -> list[str]:
    """In a job. ``stop()``: the app closes, so an answer of the person's is not waited for any more. One that fails does not stop the others; the keys of those that failed come back."""
    failed = []
    for option, on in changes:
        try:
            option.change(on, stop) if option.key == 'open_with' else option.change(on)
        except Exception as error:      # any of them: it is said in the step, the technician's words go to the log
            applog.write(f'Setup could not change "{option.key}": {type(error).__name__}: {error}')
            failed.append(option.key)
    return failed
