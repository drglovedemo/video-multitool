"""The question about a copy that does not answer. It stands alone on the screen: this copy has no window yet."""
from __future__ import annotations

import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from core import applog

from .. import handover
from . import texts
from .silent import Silent

AGAIN_S = 30                    # after "Keep waiting": until it is asked once more
LOOK_MS = 100


def settle(other: Silent) -> bool:
    """True: the other copy is gone, and this one starts (with its own files). False: it answered after all and has the files: nothing to do."""
    while True:                                         # (it is known by now that it does not react)
        said = _ask(other)
        if said == 'answered':
            return False
        if said == 'ended':
            return True
        if said == 'close':
            if other.answered():                        # in the last moment
                return False
            if other.pid and other.end():
                applog.write('A copy that did not answer was closed, as asked.')
                return True
            if other.pid:
                _tell(texts.NOT_CLOSED)
            handover.give_up()
            return False
        said = _quietly(other, time.monotonic() + AGAIN_S) or other.wait()
        if said != 'frozen':
            return said == 'ended'


def _quietly(other: Silent, until: float) -> str:
    while time.monotonic() < until:
        if other.answered():
            return 'answered'
        if other.ended():
            return 'ended'
        time.sleep(LOOK_MS / 1000)
    return ''


def _ask(other: Silent) -> str:
    """'close', 'wait', or what happened meanwhile: then the question goes by itself."""
    box = QMessageBox(QMessageBox.Icon.NoIcon, texts.TITLE, texts.QUESTION)
    box.setInformativeText(texts.WHAT_THEN if other.pid else texts.CANNOT_CLOSE)
    wait = box.addButton(texts.BUTTON_WAIT, QMessageBox.ButtonRole.RejectRole)
    close = box.addButton(texts.BUTTON_CLOSE if other.pid else texts.BUTTON_OK, QMessageBox.ButtonRole.DestructiveRole)
    box.setDefaultButton(wait)                          # Enter, Esc and the X all wait
    box.setEscapeButton(wait)
    happened: list[str] = []

    def look():
        said = 'answered' if other.answered() else 'ended' if other.ended() else ''
        if said:
            happened.append(said)
            box.reject()
    timer = QTimer(box, interval=LOOK_MS, timeout=look)
    timer.start()
    box.exec()
    timer.stop()
    QApplication.processEvents()
    return happened[0] if happened else 'close' if box.clickedButton() is close else 'wait'


def _tell(words: str):
    box = QMessageBox(QMessageBox.Icon.NoIcon, texts.TITLE, words)
    box.addButton(texts.BUTTON_OK, QMessageBox.ButtonRole.AcceptRole)
    box.exec()
