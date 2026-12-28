"""Where a file can go from here: another page, or the Player.

The "Send to ▸" submenu of a list's right-click menu: the same words and the same behaviour on every
page that has it. A page only says which files it means; what the other tool answers comes back as one sentence.

    menu = QMenu(self)
    ...
    add_send_menu(menu, self.ctx.bus, 'convert', self.send_selected)

    def send_selected(self, target):
        self.status.setText(send_files(self.ctx.bus, target, [entry.path for entry in chosen]))

For files that were made here there is more in one go: ``core.result.ResultRow`` under them, ``add_result_actions`` in a menu.
"""
from __future__ import annotations

import os

from PySide6.QtWidgets import QMenu

from . import intake, texts
from .bus import missing_note

PLAYER = 'player'           # the page that plays; without its folder nothing offers to play


def targets(bus, here: str, kinds=('video',)) -> list:
    """The pages that take all of these ``kinds``, as ``ToolSpec``: not ``here``, and none that did not load."""
    return [spec for spec in bus.tools if spec.id != here and set(kinds) <= set(spec.accepts) and bus.offers(spec.id)]


def kinds_of(paths) -> set[str]:
    """A type nobody knows is tried as a video."""
    return {intake.kind_of(path) or 'video' for path in paths}


def can_play(bus, here: str, paths) -> bool:
    return bool(paths) and any(spec.id == PLAYER for spec in targets(bus, here, kinds_of(paths)))


def play_files(bus, paths) -> str:
    """Watch them in the Player, which opens. '' when it took them, else why not."""
    there = [str(path) for path in paths if os.path.exists(path)]
    return (bus.send(PLAYER, there, play=True, arranged=True) or '') if there else missing_note([str(path) for path in paths])


def add_send_menu(menu: QMenu, bus, here: str, send, *, kind: str = 'video', enabled: bool = True) -> QMenu | None:
    """Add "Send to ▸" to ``menu``; ``send(target)`` is called with the tool that was chosen. ``here`` is the page's own
    id, which is left out, as is a page that did not load or does not take this ``kind`` of file (``ToolSpec.accepts``).
    None when there is no other page to send to."""
    found = targets(bus, here, (kind,))
    if not found:
        return None
    submenu = menu.addMenu(texts.SEND_TO)
    for spec in found:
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
    refusal = bus.send(target, there, arranged=True)
    if refusal:
        return refusal
    title = next((spec.title for spec in bus.tools if spec.id == target), target)
    said = texts.SEND_SENT.format(count=len(there), tool=title)
    return ' '.join(filter(None, (said, lost, note)))
