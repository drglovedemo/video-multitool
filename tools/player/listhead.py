"""The line above the queue: how many files, how long they are together, and how much of that is left to play."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer

from core.shortlabel import ShortLabel

from . import logic, texts
from .session import Session

SOON = 250                      # ms: lengths that arrive one after the other are told together


class Times(ShortLabel):
    def __init__(self, session: Session):
        super().__init__('data', Qt.TextElideMode.ElideRight)
        self.session = session
        self._soon = QTimer(self, singleShot=True, interval=SOON, timeout=self.refresh)
        session.queue_changed.connect(self.refresh)
        session.changed.connect(self.refresh)
        session.moved.connect(self.refresh)
        session.entry_changed.connect(lambda _entry: self._soon.isActive() or self._soon.start())
        self.refresh()

    def refresh(self, *_):
        words = said(self.session)
        if words != self.text():
            self.set_words(words)


def said(session: Session) -> str:
    """"12 files · 2 h 45 min · 1 h 10 min left". A "+" stands for files whose length is not known yet."""
    count = len(session.queue)
    if not count:
        return ''
    times, parts = session.times, [texts.FILES.format(count=count)]
    more = '' if times.complete else '+'
    if times.whole:
        parts.append(logic.long(times.whole) + more)
    if times.after is not None and session.current is not None and not session.current.bad:
        left = (times.after + max(0.0, session.seconds - session.position)) / session.speed
        if times.whole and left >= 1:
            parts.append(texts.LEFT.format(time=logic.long(left) + more))
    return ' · '.join(parts)
