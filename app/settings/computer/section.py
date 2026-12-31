"""Settings, Windows or Mac. What Windows itself keeps (``app/fileassoc.py``, ``app/autostart.py``) is read each time the page is opened."""
from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

from core import system
from core.settings import TELL_WHEN_DONE
from core.widgets import SettingRow, button, set_role

from ... import autostart, fileassoc, focus, tray
from ...parts import StatusLabel
from .. import texts as shared
from ..section import Section, joined, row_of
from . import texts


class Computer(Section):
    key, icon = 'computer', 'monitor'
    texts = (texts,)

    def name(self) -> str:
        return shared.WINDOWS if system.IS_WINDOWS else shared.MAC if system.IS_MAC else shared.COMPUTER

    def build(self):
        group = self.group()
        # Opening video files from Explorer / Finder
        self.open_with_note = StatusLabel()
        self.open_with_remove = button(texts.BUTTON_REMOVE, self.remove_open_with, 'outlined', texts.REMOVE_TIP)
        self.open_with_remove.setAccessibleName(texts.REMOVE_NAME)
        self.open_with_setup = button(texts.BUTTON_SET_UP, self.set_up_open_with, 'outlined')
        self.open_with_setup.setAccessibleName(texts.SET_UP_NAME)
        self.open_with_row = self.add(group, SettingRow(texts.OPEN_WITH, self.open_with_note, self.open_with_remove, self.open_with_setup),
                                      texts.OPEN_WITH_WORDS, here=system.IS_WINDOWS or system.IS_MAC)
        self.open_with_remove.setVisible(system.IS_WINDOWS)
        self.open_with_state = 'off'
        self._show_open_with_state()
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
                                           (texts.NOW_START_MOVED, starts and self.start_note.text() == texts.START_MOVED),
                                           (texts.NOW_START_OFF, starts and self.start_note.text() == texts.START_SWITCHED_OFF)) if here]
        if wrong:
            return joined(wrong), 'warning'
        on = [words for words, here in ((texts.NOW_OPEN_WITH, self.open_with_state == 'on'), (texts.NOW_BRING_FORWARD, self.bring_forward.isChecked()),
                                        (texts.NOW_TRAY, self.close_to_tray.isChecked() and self.close_to_tray.isEnabled()),
                                        (texts.NOW_START, starts), (texts.NOW_TELL_WHEN_DONE, self.tell_when_done.isChecked())) if here]
        return joined(on) or shared.NOTHING_ON, 'dim'

    def shown(self):
        """All of it may have been changed outside the app meanwhile."""
        if self.open_with_setup.isEnabled():        # else it is just being set up
            self._show_open_with_state()
        self._show_start_state()
        self.start_note.setVisible(bool(self.start_note.text()))

    # ----- opening video files -----
    def _say_open_with(self, text: str, role: str = 'dim'):
        self.open_with_note.setText(text)
        set_role(self.open_with_note, role)
        self.changed.emit()

    def _show_open_with_state(self):
        """Windows: say whether it is set up for this folder. (A Mac has nothing to read back: what was done since the start.)"""
        if system.IS_MAC:
            self._say_open_with(texts.OPEN_WITH_MAC_DONE if self.open_with_state == 'on' else texts.OPEN_WITH_MAC_ABOUT)
        elif system.IS_WINDOWS:
            try:
                self.open_with_state = fileassoc.windows_state()
            except OSError:
                self.open_with_state = 'off'
            self._say_open_with({'off': texts.OPEN_WITH_WINDOWS_ABOUT, 'on': texts.OPEN_WITH_WINDOWS_DONE,
                                 'moved': texts.OPEN_WITH_MOVED}[self.open_with_state], 'warning' if self.open_with_state == 'moved' else 'dim')

    def set_up_open_with(self):
        self.open_with_setup.setEnabled(False)
        self._say_open_with(texts.OPEN_WITH_SETTING_UP)
        work = fileassoc.set_up_mac if system.IS_MAC else fileassoc.set_up_windows
        self.ctx.jobs.submit(texts.OPEN_WITH_JOB, 'settings', lambda job: work() or True,
                             on_done=self._open_with_set_up, on_failed=self._open_with_failed,
                             ask_before_close=False)

    def _open_with_set_up(self, result):
        self.open_with_setup.setEnabled(True)
        if result is None:                       # it failed (``_open_with_failed`` says why) or was cancelled
            return
        self.open_with_state = 'on'
        if system.IS_MAC:
            self._say_open_with(texts.OPEN_WITH_MAC_DONE, 'ok')
            return
        self._say_open_with(texts.OPEN_WITH_WINDOWS_DONE, 'ok')
        QDesktopServices.openUrl(QUrl(fileassoc.default_apps_link()))

    def _open_with_failed(self, error):
        self.open_with_setup.setEnabled(True)
        self._say_open_with(texts.OPEN_WITH_FAILED.format(error=error), 'error')

    def remove_open_with(self):
        try:
            fileassoc.remove_windows()
        except OSError as error:
            self._say_open_with(texts.OPEN_WITH_FAILED.format(error=error), 'error')
            return
        self.open_with_state = 'off'
        self._say_open_with(texts.OPEN_WITH_REMOVED)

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
        self.start_with_windows.blockSignals(True)          # only shown, not chosen
        self.start_with_windows.setChecked(state != 'off')
        self.start_with_windows.blockSignals(False)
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
