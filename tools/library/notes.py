"""The page's side of ``recovery.py``: edits that are not saved are written down a moment after each change, and the line at the top offers
what a crash cut off. They only come back as edits; nothing is saved by itself."""
from __future__ import annotations

import threading

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QWidget

from core import theme
from core.shortlabel import ShortLabel
from core.widgets import button

from . import logic, recovery, texts
from .edits import normal, words_of

NOTED_AFTER = 800           # ms after the last change


class Notes(QWidget):
    """The line with the offer; hidden without one. ``videos()``: the list's lines by their keys; ``edits``: the page's; ``all_read()``: whether
    the folders have been looked through."""
    brought = Signal(object, object, object)    # {key: edit}, to be the page's edits again; what they were typed for; those whose file changed
    left_behind = Signal(int)           # so many could not come back

    def __init__(self, videos, edits, all_read, parent=None):
        super().__init__(parent)
        self._videos, self._edits, self._all_read = videos, edits, all_read
        self._kept, self.before = recovery.Kept(), recovery.found()
        self._waiting = {logic.key_of(entry.path): entry for entry in self.before.entries} if self.before else {}
        self._wanted, self._missed, self._last, self._closed = False, 0, None, False
        self._asked = 0                     # how often it was asked for
        self._answered: recovery.Before | None = None
        self._timer = QTimer(self, singleShot=True, interval=NOTED_AFTER)
        self._timer.timeout.connect(self.write)
        line = QHBoxLayout(self)
        line.setContentsMargins(theme.SIDE, 4, theme.SIDE - 9, 8)
        line.setSpacing(8)
        self.words = ShortLabel()
        self.words.set_words(texts.LEFT.format(count=len(self._waiting)))
        self.back = button(texts.BRING_BACK, self.bring_back, 'outlined', texts.BRING_BACK_TIP)
        self.forget = button(texts.DISCARD, self._forget)
        line.addWidget(self.words)
        line.addSpacing(8)
        line.addWidget(self.back)
        line.addWidget(self.forget)
        line.addStretch(1)

    @property
    def offers(self) -> bool:
        return bool(self._waiting)

    # ----- the answer -----
    def bring_back(self):
        """What has been read already comes back now, the rest when it has been (``take``)."""
        self._wanted, self._asked = True, self._asked + 1
        self.back.setEnabled(False)
        self.take(final=self._all_read())

    def _forget(self):
        self._waiting.clear()
        self._over()

    def take(self, final: bool):
        """After the answer: the edits whose files are in the list. ``final``: everything has been read, so what is missing now is gone."""
        if not self._wanted or not self._waiting:
            return
        videos, back, about, changed = self._videos(), {}, {}, set()
        for key, entry in list(self._waiting.items()):
            video = videos.get(key)
            if video is not None and video.copy_away and entry.stamp != (video.size, video.changed) and self._asked < 2:
                continue                    # they are for the copy, whose drive is not there: not now, unless it is asked for again
            same = video is not None and video.ready and not any(
                words_of(video.now, name) not in (was, entry.draft.get(name)) for name, was in entry.was.items())
            if same and (video.copy is None or video.copy.ready) or final and video is not None:
                draft = normal(video.now, {**entry.draft, **self._edits.of(key)})
                if draft:
                    back[key], about[key] = draft, entry.stamp
                    if not same:
                        changed.add(key)
            elif not final:
                continue
            else:
                self._missed += 1
            del self._waiting[key]
        if back:
            self.brought.emit(back, about, changed)
        if self._waiting:
            if final:                                       # the rest waits for its drive
                self._wanted = False
                self.back.setEnabled(True)
                self.words.set_words(texts.LEFT.format(count=len(self._waiting)))
        else:
            if self._missed:
                self.left_behind.emit(self._missed)
            self._over()

    def renamed(self, new: dict[str, str]):
        """Files of the list have other keys now: {old: new}."""
        self._waiting = {new.get(key, key): entry for key, entry in self._waiting.items()}

    def _over(self):
        self._answered, self.before = self.before, None
        self.hide()
        self.write()

    # ----- writing them down -----
    def changed(self):
        if not self._timer.isActive():          # (also while somebody goes on typing)
            self._timer.start()

    def _entries(self) -> list[recovery.Entry]:
        videos, found = self._videos(), []
        for key, draft in self._edits.all.items():
            if (video := videos.get(key)) is not None:
                found.append(recovery.Entry(str(video.path), {name: words_of(video.now, name) for name in draft if name != 'cover'}, draft,
                                            self._edits.about.get(key)))
        return found + [entry for key, entry in self._waiting.items() if key not in self._edits]      # not answered yet: they stay

    def write(self):
        """On a thread of its own. The earlier start's note goes only when the new one is on the drive."""
        self._timer.stop()
        entries, answered = self._entries(), self._answered
        if self._closed or entries == self._last and answered is None:
            return
        self._last, turn = entries, self._kept.turn()

        def run():
            if self._kept.write(turn, entries) and answered is not None:
                answered.forget()
                self._answered = None
        threading.Thread(target=run, name='frames-library-notes', daemon=False).start()

    def end(self):
        """The app closes by hand: the user was asked. An offer without an answer stays for the next start."""
        self._closed = True
        self._timer.stop()
        self._kept.end()
        if self._answered is not None:
            self._answered.forget()
