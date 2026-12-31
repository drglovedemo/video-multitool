"""Settings, Windows or Mac. What Windows itself keeps (``app/fileassoc.py``, ``app/rightclick.py``, ``app/startmenu.py``,
``app/autostart.py``) is read each time the page is opened."""
from __future__ import annotations

import threading
import traceback

from PySide6.QtCore import Signal

from core import applog, system
from core.errors import MultitoolError
from core.settings import TELL_WHEN_DONE
from core.widgets import SettingRow, button, set_role

from ... import autostart, fileassoc, focus, rightclick, startmenu, tray
from ...moving import texts as moving_texts
from ...moving.panel import MoveRow
from ...openwith import standard
from ...parts import StatusLabel
from .. import texts as shared
from ..section import Section, joined, row_of
from . import texts


class Computer(Section):
    mac_looked = Signal(object)
    key, icon = 'computer', 'monitor'
    texts = (texts, moving_texts)

    def name(self) -> str:
        return shared.WINDOWS if system.IS_WINDOWS else shared.MAC if system.IS_MAC else shared.COMPUTER

    def build(self):
        group = self.group()
        # Where the app itself is: only while it is not where programs belong
        mover = self.page.mover
        self.move_row = self.add(group, MoveRow(mover), moving_texts.ROW_WORDS, here=mover.offered)
        # Opening video files from Explorer / Finder
        self.open_with_note = StatusLabel()
        self.open_with_remove = button(texts.BUTTON_REMOVE, self.remove_open_with, 'outlined', texts.REMOVE_TIP)
        self.open_with_remove.setAccessibleName(texts.REMOVE_NAME)
        self.open_with_setup = button(texts.BUTTON_SET_UP, self.set_up_open_with, 'outlined')
        self.open_with_setup.setAccessibleName(texts.SET_UP_NAME)
        self.open_with_row = self.add(group, SettingRow(texts.OPEN_WITH, self.open_with_note, self.open_with_remove, self.open_with_setup),
                                      texts.OPEN_WITH_WORDS, here=system.IS_WINDOWS or system.IS_MAC)
        self.open_with_remove.setVisible(system.IS_WINDOWS)
        self.open_with_state, self.open_with_now = 'off', None          # (``standard.Now``)
        self.mac_looked.connect(self._mac_says)
        if system.IS_WINDOWS:
            self._show_open_with_state()
        else:
            self._say_open_with(texts.OPEN_WITH_MAC_ABOUT)
        # Explorer's right-click menu, and the Start menu with it Windows search (Windows only)
        self.right_click = self.switch(group, texts.RIGHT_CLICK, False, self.set_right_click, words=texts.RIGHT_CLICK_WORDS,
                                       here=system.IS_WINDOWS)
        self.right_click_note = row_of(self.right_click).add_note(StatusLabel())
        self.start_menu = self.switch(group, texts.START_MENU, False, self.set_start_menu, words=texts.START_MENU_WORDS,
                                      here=system.IS_WINDOWS)
        self.start_menu_note = row_of(self.start_menu).add_note(StatusLabel())
        self._show_right_click_state()
        self._show_start_menu_state()
        self.bring_forward = self.switch(group, texts.BRING_FORWARD, focus.enabled(self.settings),
                                         lambda on: self.settings.set(focus.SETTING, on), words=texts.BRING_FORWARD_WORDS)
        self.close_to_tray = self.saved_switch(group, texts.TRAY, tray.SETTING, texts.TRAY_NOTE, texts.TRAY_WORDS, usual=False)
        self.close_to_tray.setEnabled(tray.available())
        self.start_with_windows = self.switch(group, texts.START_WITH_WINDOWS, False, self.set_start_with_windows,
                                              texts.START_WITH_WINDOWS_NOTE, texts.START_WITH_WINDOWS_WORDS, here=system.IS_WINDOWS)
        self.start_note = row_of(self.start_with_windows if system.IS_WINDOWS else self.close_to_tray).add_note(StatusLabel())
        self._show_start_state()
        self.start_note.setVisible(bool(self.start_note.text()))
        self.tell_when_done = self.saved_switch(group, texts.TELL_WHEN_DONE, TELL_WHEN_DONE, texts.TELL_WHEN_DONE_NOTE, texts.TELL_WHEN_DONE_WORDS)

    def now(self) -> tuple[str, str]:
        starts = self.start_with_windows.isChecked()
        wrong = [words for words, here in ((texts.NOW_OPEN_WITH_MOVED, self.open_with_state == 'moved'),
                                           (texts.NOW_RIGHT_CLICK_MOVED, self.right_click_state == 'moved'),
                                           (texts.NOW_START_MENU_MOVED, self.start_menu_state == 'moved'),
                                           (texts.NOW_START_MOVED, starts and self.start_note.text() == texts.START_MOVED),
                                           (texts.NOW_START_OFF, starts and self.start_note.text() == texts.START_SWITCHED_OFF)) if here]
        if wrong:
            return joined(wrong), 'warning'
        on = [words for words, here in ((texts.NOW_OPENS, self.opens > 0), (texts.NOW_OPEN_WITH, self.open_with_state == 'on' and not self.opens),
                                        (texts.NOW_RIGHT_CLICK, self.right_click.isChecked()),
                                        (texts.NOW_START_MENU, self.start_menu.isChecked()),
                                        (texts.NOW_BRING_FORWARD, self.bring_forward.isChecked()),
                                        (texts.NOW_TRAY, self.close_to_tray.isChecked() and self.close_to_tray.isEnabled()),
                                        (texts.NOW_START, starts), (texts.NOW_TELL_WHEN_DONE, self.tell_when_done.isChecked())) if here]
        return joined(on) or shared.NOTHING_ON, 'dim'

    def shown(self):
        self.move_row.shown()
        self.read_again()                          # it may have been changed outside this page meanwhile: setup, Task Manager

    def read_again(self):
        """Every row as things are now."""
        for switch, key, usual in ((self.close_to_tray, tray.SETTING, False), (self.tell_when_done, TELL_WHEN_DONE, True),
                                   (self.bring_forward, focus.SETTING, True)):
            chosen = self.settings.get(key)
            _show(switch, chosen if isinstance(chosen, bool) else usual)
        if self.open_with_setup.isEnabled():       # not while it is being set up
            self._show_open_with_state()
        self._show_right_click_state()
        if self.start_menu.isEnabled():
            self._show_start_menu_state()
        self._show_start_state()
        self.start_note.setVisible(bool(self.start_note.text()))
        self.changed.emit()

    # ----- opening video files -----
    @property
    def opens(self) -> int:
        """How many types open with the app, as it was looked at last."""
        return len(self.open_with_now.ours) if self.open_with_now is not None else 0

    def _say_open_with(self, text: str, role: str = 'dim'):
        self.open_with_note.setText(text)
        set_role(self.open_with_note, role)
        self.changed.emit()

    def _show_open_with_state(self):
        """How things really are: which types open with the app now. (A Mac needs a moment to answer: beside the window.)"""
        if system.IS_MAC:
            if self.open_with_now is None:
                self._say_open_with(texts.OPEN_WITH_MAC_ABOUT)
            self._look_on_a_mac()
        elif system.IS_WINDOWS:
            try:
                self.open_with_state = fileassoc.windows_state()
                self.open_with_now = standard.now() if self.open_with_state == 'on' else None
            except OSError:
                self.open_with_state, self.open_with_now = 'off', None
            if self.open_with_state == 'moved':
                self._say_open_with(texts.OPEN_WITH_MOVED, 'warning')
            else:
                self._say_open_with(standard.sentence(self.open_with_now) if self.open_with_now is not None else texts.OPEN_WITH_WINDOWS_ABOUT)

    def _look_on_a_mac(self):
        def look():
            try:
                found = standard.now()
            except Exception:                       # it only costs the sentence
                applog.write('macOS did not say which app opens videos:\n' + traceback.format_exc())
                return
            try:
                self.mac_looked.emit(found)
            except RuntimeError:                    # the window closed meanwhile
                pass
        threading.Thread(target=look, name='open-with-look', daemon=True).start()

    def _mac_says(self, now):
        self.open_with_now = now
        self.open_with_state = 'on' if now.ours else 'off'
        if self.open_with_setup.isEnabled():        # not over what is being said about a press
            self._say_open_with(standard.sentence(now) if now.ours else texts.OPEN_WITH_MAC_ABOUT)

    def set_up_open_with(self):
        self.open_with_setup.setEnabled(False)
        self._say_open_with(texts.OPEN_WITH_SETTING_UP)
        self.ctx.jobs.submit(texts.OPEN_WITH_JOB, 'settings', _open_videos,
                             on_done=self._open_with_set_up, on_failed=self._open_with_failed,
                             ask_before_close=False)

    def _open_with_set_up(self, result):
        self.open_with_setup.setEnabled(True)
        if result is None:                       # it failed (``_open_with_failed`` says why) or was cancelled
            return
        self.open_with_state = 'on'
        self._show_open_with_state()
        if system.IS_WINDOWS:
            self.choose_in_windows()

    def choose_in_windows(self):
        """Windows' own page, where only the person can choose, and the small window beside it that counts along. Not when nothing is left to choose."""
        if system.IS_WINDOWS and self.open_with_state == 'on' and (self.open_with_now is None or not self.open_with_now.all):
            from ...openwith import beside
            window = beside.show()
            window.finished.connect(self._show_open_with_state)

    def _open_with_failed(self, error):
        self.open_with_setup.setEnabled(True)
        self._say_open_with(texts.OPEN_WITH_FAILED.format(error=error), 'error')

    def remove_open_with(self):
        try:
            fileassoc.remove_windows()
        except OSError as error:
            self._say_open_with(texts.OPEN_WITH_FAILED.format(error=error), 'error')
            return
        self.open_with_state, self.open_with_now = 'off', None
        self._say_open_with(texts.OPEN_WITH_REMOVED)

    # ----- the right-click menu and the Start menu -----
    def _say(self, note: StatusLabel, text: str, role: str = 'warning'):
        note.setText(text)
        set_role(note, role)
        note.setVisible(bool(text))
        self.changed.emit()

    def _show_right_click_state(self):
        self.right_click_state = 'off'
        if system.IS_WINDOWS:
            try:
                self.right_click_state = rightclick.state()
            except OSError as error:
                self._say(self.right_click_note, texts.START_READ_FAILED.format(error=error), 'error')
                return
        _show(self.right_click, self.right_click_state != 'off')
        self._say(self.right_click_note, texts.START_MOVED if self.right_click_state == 'moved' else '')

    def set_right_click(self, on: bool):
        try:
            rightclick.turn_on(texts.RIGHT_CLICK_LABEL) if on else rightclick.turn_off()
        except (OSError, RuntimeError) as error:
            _show(self.right_click, not on)
            self._say(self.right_click_note, texts.START_CHANGE_FAILED.format(error=error), 'error')
            return
        self.right_click_state = 'on' if on else 'off'
        self._say(self.right_click_note, '')

    def _show_start_menu_state(self):
        self.start_menu_state = 'off'
        if system.IS_WINDOWS:
            try:
                self.start_menu_state = startmenu.state()
            except OSError as error:
                self._say(self.start_menu_note, texts.START_READ_FAILED.format(error=error), 'error')
                return
        _show(self.start_menu, self.start_menu_state != 'off')
        self._say(self.start_menu_note, texts.START_MOVED if self.start_menu_state == 'moved' else '')

    def set_start_menu(self, on: bool):
        if not on:
            try:
                startmenu.turn_off()
            except OSError as error:
                self._start_menu_failed(error)
                _show(self.start_menu, True)
                return
            self.start_menu_state = 'off'
            self._say(self.start_menu_note, '')
            return
        if startmenu.foreign():
            _show(self.start_menu, False)
            self._say(self.start_menu_note, texts.START_MENU_OTHER)
            return
        self.start_menu.setEnabled(False)           # Windows takes a moment to write the shortcut: not on this thread
        self.ctx.jobs.submit(texts.START_MENU_JOB, 'settings', _make_shortcut, on_done=self._start_menu_made,
                             on_failed=self._start_menu_failed, ask_before_close=False)

    def _start_menu_made(self, result):
        self.start_menu.setEnabled(True)
        if result is None:                       # it failed (``_start_menu_failed`` says why) or was cancelled
            _show(self.start_menu, False)
            self.changed.emit()
            return
        self._show_start_menu_state()

    def _start_menu_failed(self, error):
        self._say(self.start_menu_note, texts.START_CHANGE_FAILED.format(error=error), 'error')

    # ----- start and close -----
    def _show_start_state(self):
        self.start_note.setText('' if tray.available() else texts.NO_TRAY)
        set_role(self.start_note, 'dim')
        if not system.IS_WINDOWS:
            return
        try:
            state = autostart.state()
        except OSError as error:
            state = 'off'
            self.start_note.setText(texts.START_READ_FAILED.format(error=error))
        _show(self.start_with_windows, state != 'off')
        if state == 'moved':
            self.start_note.setText(texts.START_MOVED)
        self._show_switched_off()

    def _show_switched_off(self):
        """Says so when Windows itself has the start switched off (Task Manager). Never changes that."""
        try:
            off = self.start_with_windows.isChecked() and autostart.switched_off_in_windows()
        except OSError:
            return                              # nothing to say: the list itself is read, and reported, separately
        set_role(self.start_note, 'warning' if off or self.start_note.text() == texts.START_MOVED else 'dim')
        if off:
            self.start_note.setText(texts.START_SWITCHED_OFF)
        elif self.start_note.text() == texts.START_SWITCHED_OFF:
            self.start_note.setText('')

    def set_start_with_windows(self, on: bool):
        try:
            autostart.turn_on() if on else autostart.turn_off()
        except OSError as error:
            self.start_with_windows.blockSignals(True)          # it says how things are, not what was wanted
            self.start_with_windows.setChecked(not on)
            self.start_with_windows.blockSignals(False)
            self.start_note.setText(texts.START_CHANGE_FAILED.format(error=error))
            set_role(self.start_note, 'error')
            self.start_note.setVisible(True)
            self.changed.emit()
            return
        self.start_note.setText('')
        self._show_switched_off()
        self.start_note.setVisible(bool(self.start_note.text()))
        self.changed.emit()

def _open_videos(job):
    if system.IS_MAC:
        fileassoc.make_standard_mac(lambda: job.token.cancelled)
    else:
        fileassoc.set_up_windows()
    return True


def _make_shortcut(job):
    try:
        startmenu.turn_on()
    except OSError as error:                        # Windows' own words are no use to anybody
        raise MultitoolError(texts.SHORTCUT_REFUSED) from error
    return True


def _show(switch, on: bool):
    """Only shown, not chosen."""
    switch.blockSignals(True)
    switch.setChecked(on)
    switch.blockSignals(False)
