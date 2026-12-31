"""The part of the page that lets songs leave the list and come back, and Undo and Redo (steps: ``steps.py``).

Songs that are not in a line yet wait in ``_coming`` (core/ingroups.py) as ``steps.Kept``, so nothing that happens meanwhile loses one."""
from __future__ import annotations

from core import motion, moves
from core.history import History
from core.widgets import shortcut_text

from . import rows, steps, texts


class Undoing:
    """A mix-in of ``ui.SongVideoPage``."""

    def _start_history(self):
        self.history = History(None)                # its states are the steps, the newest one last
        self._away: dict[int, steps.Kept] = {}      # taken off while still being read: what is read has to reach them
        self._reopen = None                         # the key of the song that is opened when it has come back

    # ----- leaving the list -----
    def take_off(self, row):
        self._leave({row.key})

    def clear_list(self):
        if self._leave({*self.rows, *(one.key for one in self._coming.left)}):
            self.ctx.bus.message.emit(texts.CLEARED.format(keys=shortcut_text('Ctrl+Z')))

    def _leave(self, keys: set) -> bool:
        """Taken off by the person: a step."""
        kept = self._take_out(keys)
        if kept:
            self._keep_away(kept)
            self.history.change(steps.Songs(False, tuple(one.key for one in kept), kept))
        return bool(kept)

    def _keep_away(self, kept: list):
        self._away.update((one.key, one) for one in kept if one.state == rows.READING)

    @moves.gliding(lambda self: [self], duration=motion.NORMAL)
    def _take_out(self, keys: set) -> list:
        """Off the list: lines and those still on their way. Gives them as they are now, in the list's order. Not a step by itself."""
        if self.working():
            return []
        kept = [one for one in self._coming.left if one.key in keys]
        self._coming.drop(lambda one: one.key in keys)
        if self.row is not None:
            for one in kept:
                one.was_open = False                # the open one is among the lines
        listed = list(self.rows.values())
        leaving = [row for row in listed if row.key in keys]
        if not leaving and not kept:
            return []
        at = listed.index(self.row) if self.row in leaving else 0
        for row in leaving:
            kept.append(steps.Kept(row.key, row.song, row.state, row.made, row.error, row.made_from, was_open=row is self.row))
            del self.rows[row.key]
            self.column.removeWidget(row)
            row.hide()
            row.deleteLater()
        self._batch = None
        if self.row in leaving:                     # the one below it is open now, else the last one
            self.row = None
            self.player.close()
            after = [row for row in listed[at:] if row.key in self.rows] or list(self.rows.values())[-1:]
            if after:
                self.open_row(after[0])
        self.drawer.forget({source for other in self.rows.values() for source in other.song.used})
        self._refresh()
        return sorted(kept, key=lambda one: one.key)

    # ----- coming back -----
    @moves.gliding(lambda self: [self], duration=motion.NORMAL)
    def _bring_back(self, kept: list) -> bool:
        listed = {row.song.path for row in self.rows.values()} | {one.song.path for one in self._coming.left}
        back = [one for one in kept if one.song.path not in listed]
        if not back:
            return False
        for one in back:
            self._away.pop(one.key, None)
        self._batch = None
        self._reopen = next((one.key for one in back if one.was_open), None)
        unread = [one for one in back if one.unread]
        for one in unread:
            one.unread = False
        self._coming.add(back)                      # the first ones at once, the others in groups below them
        if unread:
            self._read_again([one.song.path for one in unread])
        self._open_first()
        self._refresh()
        return True

    def _open_first(self):
        if self.row is None and self.rows:
            self.open_row(next(iter(self.rows.values())))

    def _came_all(self):
        """Nothing is on its way any more."""
        self._reopen = None
        self._open_first()
        self._refresh()

    # ----- Undo and Redo -----
    def redo(self):
        self.undo(1)

    def undo(self, way: int = -1):
        """The last step is taken back; ``way`` 1: done again. Nothing while videos are made.
        A step with nothing left to do (its song is gone by itself) is passed over."""
        if self.working():
            return
        history = self.history
        while history.can_undo if way < 0 else history.can_redo:
            if way < 0:
                step = history.now
                history.undo()
            else:
                step = history.redo()
            if self._do(step, back=way < 0):
                return

    def _do(self, step, *, back: bool) -> bool:
        if isinstance(step, steps.Songs):
            if step.added != back:                  # taking off is undone, or adding is done again
                return self._bring_back(step.kept)
            step.kept = self._take_out(set(step.keys))
            self._keep_away(step.kept)
            return bool(step.kept)
        row = self.rows.get(step.key)
        holder = row or next((one for one in self._coming.left if one.key == step.key), None)
        at = None if holder is None else step.apply(holder.song.pictures, back=back)
        if at is None:
            return False
        if row is not None:                         # the change is shown: its song is opened, at that picture
            self._reopen = None
            self.open_row(row)
            self._go_to_picture(at)
        self._changed()
        return True
