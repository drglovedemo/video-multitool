"""'Send to' between tools. Tools never import each other; they exchange file lists here."""
from __future__ import annotations

import os

from PySide6.QtCore import QObject, Signal

from . import texts
from .folders import in_order


class Bus(QObject):
    files = Signal(str, list)      # (target tool id, [paths]): files a tool has taken (for observers and tests)
    show_tool = Signal(str)        # ask the window to switch to a tool's tab
    message = Signal(str)          # one sentence for the bottom bar (what was sent, why nothing was added)
    status = Signal(str, str)      # (tool id, words): the page's own line in the bottom bar while it works; '' = none
    saves = Signal(str, str)       # (tool id, words): the page saves somewhere else than in the output folder; '' = there

    def __init__(self, parent=None):
        super().__init__(parent)
        # The window's ``route_files(target, paths)``: hands the files to the tool and returns None when it took them,
        # or the tool's plain reason why not (it is busy). Without a window (tests) every send counts as taken.
        self.receiver = None
        # The window's answer to "is this tool there to send files to?" (it does not build a page that waits).
        self.offers = lambda target: True
        self.tools = []                 # every page's ToolSpec, in menu order (the window fills it)
        self.rest = False               # while files are handed on: do they belong to the selection handed on just before?

    def send(self, target: str, paths, *, show: bool = True, play: bool = False, arranged: bool = False,
             rest: bool = False) -> str | None:
        """Hand files to another tool ("Send to …"). Returns None when the tool took them (and then switches to it if
        ``show``), or a sentence for the person saying why not ("Convert is busy. No files were added…"): the sending
        tool shows it, so a refused transfer never looks like a success. ``play``: they were opened with the app and
        should play at once, where the tool can do that. Files that were dropped, pasted or opened together come in the order of
        their names (a drop begins with the one the mouse held); ``arranged``: they come out of a list and keep its order.
        ``rest``: the late ones of a selection whose first were handed on already (a page asks ``bus.rest``, and puts them
        among those with ``folders.put_among``)."""
        paths = [str(p) for p in (paths if arranged else in_order(paths))]
        if not paths:
            return None
        self.rest = rest
        try:
            refusal = self.receiver(target, paths, *([True] if play else [])) if self.receiver is not None else None
        finally:
            self.rest = False
        if refusal:
            return refusal
        self.files.emit(target, paths)
        if show:
            self.show_tool.emit(target)
        return None


def busy_note(tool: str) -> str:
    """What a busy page answers when files are handed or dropped to it. Nothing is queued for later."""
    return texts.BUSY.format(tool=tool)


def intake_note(added: int, already: int, skipped: int) -> str:
    """The line after adding files, telling apart: some added, all already in the list, none usable, nothing found.
    ``already``: files that were in the list before; ``skipped``: files that are not media or could not be read."""
    if added:
        text = texts.ADDED.format(count=added)
        if already:
            text += ' ' + texts.ALREADY_IN_LIST.format(count=already)
        if skipped:
            text += ' ' + texts.SKIPPED_UNUSABLE.format(count=skipped)
        return text
    if already and not skipped:
        return texts.ALL_ALREADY.format(count=already)
    if skipped:
        return (texts.NOTHING_USABLE.format(count=skipped)
                + (' ' + texts.ALREADY_IN_LIST.format(count=already) if already else ''))
    return texts.NOTHING_FOUND


def missing_note(missing) -> str:
    """Which files could not be found ('' for none)."""
    names = ', '.join(os.path.basename(str(p).rstrip('/\\')) for p in missing[:3])
    return (texts.FILES_MISSING_MORE if len(missing) > 3 else texts.FILES_MISSING).format(names=names) if missing else ''
