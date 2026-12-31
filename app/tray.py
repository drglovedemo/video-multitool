"""The tray icon: the app keeps running there when the window is closed with "Close button keeps the app
running in the tray" on (Settings), or when it was started hidden at sign-in (``app.autostart``). Clicking the icon
shows the window; its menu has Show, Quit and, while something is in the Player's queue, "Small window". Windows: the notification
area; Mac: the menu bar."""
from __future__ import annotations

import json

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from core.identity import APP_NAME
from core.settings import PLAYER, PLAYER_LIST, REOPEN_LIST
from core.theme import app_icon

from . import texts

SETTING = 'close_to_tray'           # settings.json: True = the close button hides the window to the tray
PAGE = 'player'                     # the page whose small window the menu offers


def available() -> bool:
    """False where the desktop has no tray (some Linux desktops, the hidden test display)."""
    return QSystemTrayIcon.isSystemTrayAvailable()


def _list_kept(path) -> bool:
    """Is there anything in the list the Player saved (tools/player/remember.py)?"""
    try:
        return bool(json.loads(path.read_bytes())['files'])
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return False


class Tray:
    """The icon and its menu. ``window`` needs ``bring_forward()`` and ``quit_app()``; for "Small window" also ``settings``,
    ``tool_widgets`` and ``tool_widget()``."""

    def __init__(self, window):
        self.window = window
        self.icon = QSystemTrayIcon(app_icon(), window)
        self.icon.setToolTip(APP_NAME)
        self.menu = QMenu(window)
        show = self.menu.addAction(texts.TRAY_SHOW, window.bring_forward)
        self.menu.setDefaultAction(show)        # in bold, like a Windows tray menu's main entry (a look only)
        self.line = self.menu.addSeparator()
        self.menu.addAction(texts.TRAY_QUIT, window.quit_app)
        self.small = QAction(texts.TRAY_SMALL, self.menu)       # in the menu only while there is something to play
        self.small.triggered.connect(self.show_small_window)
        self.menu.aboutToShow.connect(self.offer_small_window)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(self._activated)
        self.icon.show()
        QApplication.instance().setQuitOnLastWindowClosed(False)     # a hidden window must not end the app

    def _activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.window.bring_forward()

    def offer_small_window(self):
        """As the menu opens: "Small window" is there when something is in the Player's queue."""
        there, wanted = self.small in self.menu.actions(), self._queued()
        if wanted and not there:
            self.menu.insertAction(self.line, self.small)
        elif there and not wanted:
            self.menu.removeAction(self.small)

    def _queued(self) -> bool:
        page = getattr(self.window, 'tool_widgets', {}).get(PAGE)
        if page is not None:
            session = getattr(page, 'session', None)       # none: the page could not be made
            return session is not None and len(session.queue) > 0
        settings = getattr(self.window, 'settings', None)  # not made yet (a start in the tray): what it will reopen
        if settings is None or settings.get(REOPEN_LIST) is False:
            return False
        return bool(settings.section(PLAYER).get('queue')) or _list_kept(settings.path.with_name(PLAYER_LIST))

    def show_small_window(self):
        """The Player's small window, with the file of the last time standing ready; the main window stays where it is."""
        page = self.window.tool_widget(PAGE)
        session = getattr(page, 'session', None)
        if session is None:
            return
        if page.small is None:
            session.restore()
            if session.current is None and len(session.queue):
                session.open(session.queue.entries[0])
            if page.big is not None:
                page.big.close()
            session.in_sight(True)
            page.toggle_small()
        if page.small is not None:
            page.small.show()
            page.small.raise_()
            page.small.activateWindow()

    def remove(self):
        self.icon.hide()
        self.icon.deleteLater()
        self.menu.deleteLater()
        QApplication.instance().setQuitOnLastWindowClosed(True)
