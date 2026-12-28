"""Files on the clipboard: copied here and pasted into a chat, an e-mail or a folder; copied elsewhere and pasted into the app.

    copy_files([path])                      # True when there was something to copy
    paste_key(window, window.take_files, window.show_message)       # Ctrl+V: as if the files had been dropped
"""
from __future__ import annotations

import os

from PySide6.QtCore import QMimeData, QUrl
from PySide6.QtGui import QGuiApplication, QKeySequence
from PySide6.QtWidgets import QWidget

from . import page_texts as texts

PASTE = 'Ctrl+V'                    # (on a Mac Qt makes it ⌘V)


def keys() -> str:
    return QKeySequence(PASTE).toString(QKeySequence.SequenceFormat.NativeText)


def copy_files(paths) -> int:
    """Put those that are still there on the clipboard, as Explorer and Finder do. How many; with none it stays as it was."""
    there = [os.path.abspath(path) for path in paths if os.path.exists(path)]
    if there:
        data = QMimeData()
        data.setUrls([QUrl.fromLocalFile(path) for path in there])      # no text: a chat would paste that in place of the file
        QGuiApplication.clipboard().setMimeData(data)
    return len(there)


def files() -> list[str]:
    """The files and folders on the clipboard; addresses from the web are none."""
    data = QGuiApplication.clipboard().mimeData()
    return [url.toLocalFile() for url in data.urls() if url.isLocalFile()] if data is not None else []


def paste_key(window: QWidget, take, say):
    """Ctrl+V in this window: ``take(paths)``, or ``say(words)`` when no file was copied. A box one writes in keeps its own Ctrl+V."""
    from .widgets import add_shortcut, file_manager_name

    def paste():
        if found := files():
            take(found)
        else:
            say(texts.NOTHING_TO_PASTE.format(manager=file_manager_name()))
    return add_shortcut(window, PASTE, paste, what=texts.PASTE)
