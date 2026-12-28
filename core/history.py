"""Undo and redo: a list of states and the place in it. No Qt.

    self.history = History(state)                       # what is open now
    self.history.change(state)                          # after each change: one step
    self.history.change(state, joins='crop')            # while something is dragged: all of it is one step...
    self.history.settle()                               # ...until it is let go
    state = self.history.undo()                         # the state to show, or None when there is none

A state is a value that is not changed afterwards: a frozen dataclass, a tuple, a number. (Give a tuple of a list's items, not the list.)
"""
from __future__ import annotations

MOST = 200              # steps


class History:
    def __init__(self, state, most: int = MOST):
        self._most = most
        self.start(state)

    def start(self, state):
        """Something else is open: no way back to what was there before."""
        self._states, self._at, self._joins = [state], 0, None

    @property
    def now(self):
        return self._states[self._at]

    @property
    def can_undo(self) -> bool:
        return self._at > 0

    @property
    def can_redo(self) -> bool:
        return self._at + 1 < len(self._states)

    def change(self, state, joins=None) -> bool:
        """The new state is one step, and what was undone cannot be done again. With ``joins`` (any name) it takes the place of the step
        before it, if that had the same name. False when nothing is different: no step."""
        together = joins is not None and joins == self._joins and self._at > 0
        if state == self.now:
            return False
        del self._states[self._at + 1:]
        if together:
            self._states[self._at] = state
            if state == self._states[self._at - 1]:         # dragged back to where it began
                del self._states[self._at]
                self._at -= 1
                self._joins = None
                return True
        else:
            self._states.append(state)
            del self._states[:-self._most - 1]
            self._at = len(self._states) - 1
        self._joins = joins
        return True

    def settle(self):
        """The mouse let go: the next change is a step of its own, whatever its name."""
        self._joins = None

    def undo(self):
        """The state before; None at the beginning."""
        self.settle()
        if not self.can_undo:
            return None
        self._at -= 1
        return self.now

    def redo(self):
        """The state that was undone last; None when there is none."""
        self.settle()
        if not self.can_redo:
            return None
        self._at += 1
        return self.now
