"""Finished pictures for the page, drawn in the background: the large one that is seen now, small ones for the strip."""
from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import QObject, Qt, Signal

from core.errors import Cancelled, MultitoolError
from core.playback.errands import Errands

from . import pictures
from .logic import Look, Source

SMALL = 160                 # px: height of the small ones, enough for a sharp strip on a fine screen
_LARGE_KEPT = 4             # 8 MB each


class Drawer(QObject):
    """From the window's thread only. ``drawn``: something new is there. ``broken(source, words)``: it cannot be drawn."""
    drawn = Signal()
    broken = Signal(object, str)
    _one = Signal(object, object, object)       # (source, look), the large one or None, the small one

    def __init__(self, parent=None):
        super().__init__(parent)
        self.large: OrderedDict = OrderedDict()
        self.small: dict = {}
        self._shelf = pictures.Shelf()
        self._errands = Errands()
        self._asked: tuple = ()
        self._one.connect(self._keep, Qt.ConnectionType.QueuedConnection)

    def want(self, sources: list[Source], look: Look, now: int):
        """All of these small, and large the one at ``now`` and the one after it. Asking again for the same costs nothing."""
        if not sources:
            self._asked = ()
            self._errands.forget_all()
            return
        near = [(source, look) for source in dict.fromkeys((*sources[now:now + 2], *sources[:1]))][:2]
        todo = [key for key in near if key not in self.large]
        todo += [key for source in dict.fromkeys(sources) if (key := (source, look)) not in self.small and key not in todo]
        if tuple(todo) == self._asked:
            return
        self._asked = tuple(todo)
        if todo:
            self._errands.send('song-pictures', lambda cancel: self._draw(todo, set(near), cancel), self._over)
        else:
            self._errands.forget_all()

    def _draw(self, todo, near, cancel):
        for source, look in todo:
            cancel.check()
            try:
                frame = pictures.compose(self._shelf.get(source, cancel), look)
                small = frame.scaledToHeight(SMALL, Qt.TransformationMode.SmoothTransformation)
                answer = frame if (source, look) in near else None, small
            except Cancelled:
                raise
            except (MultitoolError, OSError) as error:
                answer = None, error
            try:
                self._one.emit((source, look), *answer)
            except RuntimeError:            # the window is gone
                return

    def _over(self, _nothing):
        self._asked = ()

    def _keep(self, key, frame, small):
        if isinstance(small, Exception):
            self.broken.emit(key[0], str(small))
            return
        self.small[key] = small
        if frame is not None:
            self.large[key] = frame
            self.large.move_to_end(key)
            while len(self.large) > _LARGE_KEPT:
                self.large.popitem(last=False)
        self.drawn.emit()

    def busy(self) -> bool:
        return self._errands.busy()

    def forget(self, used: set[Source]):
        """Songs were taken off the list: their pictures are not needed any more."""
        self.small = {key: value for key, value in self.small.items() if key[0] in used}
        for key in [key for key in self.large if key[0] not in used]:
            del self.large[key]

    def stop(self):
        self._errands.forget_all()
