"""The rows of Settings that fold out: what lies below gives way as one movement (``core.moves``), and the page is laid out only once."""
from __future__ import annotations

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QScrollArea, QWidget

from core import moves
from core.widgets import FoldRow


class Fold(FoldRow):
    def set_open(self, open_: bool):
        show = bool(open_)
        area = self._area()
        if show == self.is_open() or area is None or not self.isVisible():
            super().set_open(show)
            return
        with moves.change(area, lambda: self._parts(area)):
            self._open = show
            self.chevron.set_open(show)
            if show:
                self.opening.emit()
            self.body.setVisible(show)
            self._lay_out(area)

    @staticmethod
    def _parts(area: QScrollArea) -> list[QWidget]:
        """What moves: every row on its own, or those below in the same group would jump."""
        found = []
        for part in moves.parts(area.widget()):
            rows = [row for row in part.children() if isinstance(row, QWidget) and not row.isHidden()] if part.objectName() == 'SettingGroup' else []
            found += rows or [part]
        return found

    def _lay_out(self, area: QScrollArea):
        """Now, from the row outwards: Qt takes several turns to give a page its new, lower height, too late for the picture of it."""
        over = self.body.parentWidget()
        while over is not None and over is not area.viewport():
            if over.layout() is not None:
                over.layout().activate()
            over = over.parentWidget()
        QCoreApplication.sendEvent(area, QEvent(QEvent.Type.LayoutRequest))

    def _area(self) -> QScrollArea | None:
        over: QWidget | None = self.parentWidget()
        while over is not None and not isinstance(over, QScrollArea):
            over = over.parentWidget()
        return over
