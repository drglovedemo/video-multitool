"""What the page can do with many videos at once: tidy names, number episodes, rename files, save the list. The windows are in ``windows.py``."""
from __future__ import annotations

from PySide6.QtWidgets import QMenu

from core import safety
from core.errors import MultitoolError
from core.widgets import keep_until_closed

from . import listing, logic, rename, texts, windows
from .edits import normal


class Names:
    def __init__(self, page):
        self.page = page
        self.window = None                      # the one that is open
        self._asked = 0

    # ----- where they are offered -----
    def fill(self, menu: QMenu, *, many: bool):
        """``many``: from the menu at the top, where one chosen video means the whole list (one is always chosen)."""
        page, free = self.page, self.page.saving is None
        chosen = self.meant(many)
        menu.addAction(texts.TIDY, lambda: self.tidy(many)).setEnabled(free and bool(chosen))
        menu.addAction(texts.NUMBER, lambda: self.number(many)).setEnabled(free and bool(chosen))
        menu.addAction(texts.RENAME, lambda: self.rename(many)).setEnabled(free and bool(chosen))

    def meant(self, many: bool) -> list:
        """The lines a window is about: the chosen ones, as far as they can be read."""
        page, chosen = self.page, self.page.list.videos()
        if many and len(chosen) < 2:
            chosen = page.list.model().shown
        return [video for video in chosen if page.can_edit(video)]

    def _seen(self, many: bool) -> list:
        model = self.page.list.model()
        return [(video.key, model.seen(video)) for video in self.meant(many)]

    def _open(self, window, go):
        self.window = keep_until_closed(window)
        window.go.connect(go)
        window.open()

    # ----- names and numbers become edits -----
    def tidy(self, many: bool = False):
        if self.page.saving is None and (found := self._seen(many)):
            self._open(windows.TidyWindow(found, self.page), self.take)

    def number(self, many: bool = False):
        if self.page.saving is None and (found := self._seen(many)):
            self._open(windows.NumberWindow(found, self.page), self.take)

    def take(self, changes: dict[str, dict]):
        """One step of Undo, however many videos."""
        page = self.page
        videos, new = page.list.model().videos, {}
        for key, words in changes.items():
            if (video := videos.get(key)) is not None:
                new[key] = normal(video.now, {**page.edits.of(key), **words})
        page.take_edits(new, choose=True)

    # ----- the files' names -----
    def rename(self, many: bool = False):
        page = self.page
        videos = self.meant(many)
        if not videos or page.saving is not None:
            return
        window = windows.RenameWindow(videos, self._edited_files(), page.setting('file_names'), page)
        self._open(window, lambda chosen: self._rename(window, videos, chosen))
        root, guard = safety.output_folder(), page.ctx.guard
        self._asked += 1
        page.disk.ask(('names', self._asked), lambda _cancel: rename.look(videos, guard(root)), self._looked)

    def _looked(self, key, found):
        if key[1] == self._asked and isinstance(self.window, windows.RenameWindow):
            self.window.looked(found)

    def _rename(self, window, videos, chosen: dict[str, str]):
        page = self.page
        page.remember('file_names', window.pattern.value)
        now, edited = page.list.model().videos, self._edited_files()        # (the list may have been read anew while the window was open)
        page.rename_files([(now[key], name) for key, name in chosen.items() if key in now and logic.key_of(now[key].now.path) not in edited])

    def _edited_files(self) -> set[str]:
        """The keys of the files with edits that are not saved; two lines can mean the same one."""
        videos = self.page.list.model().videos
        return {logic.key_of(videos[key].now.path) for key in self.page.edits.all if key in videos}

    # ----- the list as a file -----
    def save_list(self):
        page, model = self.page, self.page.list.model()
        rows = [listing.row(model.seen(video), texts.STATE.get(model.state(video), '')) for video in model.shown]
        root, guard = safety.output_folder(), page.ctx.guard
        job = page.ctx.jobs.submit(texts.JOB_LIST, texts.TITLE, lambda job: listing.save(rows, guard(root), job.token), start=False,
                                   on_done=lambda path: page.ctx.bus.message.emit(texts.CSV_SAVED.format(name=path.name) if path is not None
                                                                                  else str(job.problem or MultitoolError(job.error))))
        job.start()
