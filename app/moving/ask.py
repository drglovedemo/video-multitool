"""An older copy of the app is open while this one starts (``meet.py``): may it close? A question of its own, before there is a window."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from core import __version__

from .. import handover
from . import meet, texts


def _box(text: str, *buttons) -> tuple[QMessageBox, list]:
    box = QMessageBox(QMessageBox.Icon.NoIcon, texts.OLDER_TITLE, text)
    return box, [box.addButton(words, role) for words, role in buttons]


def go_on(other: meet.Other) -> bool:
    """True: the other copy has closed, and this one starts. False: the other one stays, and is in front."""
    roles = QMessageBox.ButtonRole
    box, (close, _keep) = _box(texts.OLDER_QUESTION.format(old=other.version, new=__version__), (texts.OLDER_CLOSE, roles.AcceptRole),
                               (texts.OLDER_KEEP.format(old=other.version), roles.RejectRole))
    box.setDefaultButton(close)
    box.exec()
    if box.clickedButton() is not close:
        handover.send([])
        return False
    if not meet.ask_to_leave(other):
        _tell(texts.OLDER_BUSY.format(old=other.version))
        return False
    if _wait(other):
        return True
    _tell(texts.OLDER_STAYS.format(old=other.version))
    return False


def _wait(other: meet.Other) -> bool:
    waits, (cancel,) = _box(texts.OLDER_CLOSING.format(old=other.version), (texts.OLDER_CANCEL, QMessageBox.ButtonRole.RejectRole))
    waits.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)         # its own question about unsaved work comes in front
    enough = []
    cancel.clicked.connect(lambda: enough.append(True))
    waits.show()

    def between() -> bool:
        QApplication.processEvents()
        return not enough
    try:
        return meet.wait_until_gone(other, between)
    finally:
        waits.hide()
        waits.deleteLater()


def _tell(words: str):
    box, _ = _box(words, (texts.BUTTON_CLOSE, QMessageBox.ButtonRole.AcceptRole))
    box.exec()
