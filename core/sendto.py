"""The "Send to ▸" submenu of a list's right-click menu: the same words and the same behaviour on every
page that has it. A page only says which files it means; what the other tool answers comes back as one sentence.

    menu = QMenu(self)
    ...
    add_send_menu(menu, self.ctx.bus, 'convert', self.send_selected)

    def send_selected(self, target):
        self.status.setText(send_files(self.ctx.bus, target, [entry.path for entry in chosen]))
"""
from __future__ import annotations

import os

from PySide6.QtWidgets import QMenu

from . import texts
from .bus import missing_note

def add_send_menu(menu: QMenu, bus, here: str, send, *, kind: str = 'video', enabled: bool = True) -> QMenu | None:
    """Add "Send to ▸" to ``menu``; ``send(target)`` is called with the tool that was chosen. ``here`` is the page's own
    id, which is left out, as is a page that did not load or does not take this ``kind`` of file (``ToolSpec.accepts``).
    None when there is no other page to send to."""
    targets = [spec for spec in bus.tools if spec.id != here and kind in spec.accepts and bus.offers(spec.id)]
    if not targets:
        return None
    submenu = menu.addMenu(texts.SEND_TO)
    for spec in targets:
        action = submenu.addAction(spec.title.replace('&', '&&'))       # "&" marks a letter otherwise
        action.triggered.connect(lambda _checked=False, target=spec.id: send(target))
    submenu.setEnabled(enabled)
    return submenu


def send_files(bus, target: str, paths, note: str = '') -> str:
    """Hand the files to ``target`` and switch to it. Returns the sentence for the sending page: what was sent, why the
    tool took nothing (busy), and which files are not there any more (they are left out). ``note``: what the page has to
    add when the files were taken."""
    paths = [str(path) for path in paths]
    missing = [path for path in paths if not os.path.exists(path)]
    there = [path for path in paths if path not in missing]
    lost = missing_note(missing)
    if not there:
        return lost or texts.SEND_NOTHING
    refusal = bus.send(target, there)
    if refusal:
        return refusal
    title = next((spec.title for spec in bus.tools if spec.id == target), target)
    said = texts.SEND_SENT.format(count=len(there), tool=title)
    return ' '.join(filter(None, (said, lost, note)))
