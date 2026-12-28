"""A page that works on one video at a time: nothing open yet, opening one, or saying why it cannot.

    class TrimPage(OneVideoPage):
        texts = texts                               # the page's own: TITLE, DESCRIPTION, DROP_HERE, CHOOSE_FILE, CHOOSE_TITLE, VIDEO_FILES,
                                                    # ALL_FILES, OPENING, SOUND_ONLY, LENGTH_UNKNOWN, ONE_AT_A_TIME
        def __init__(self, ctx, parent=None):
            super().__init__(ctx, parent)
            ...
            self.lay_out(self._work())              # the empty page, and what is there once a video is open

        def show_clip(self, clip): ...              # a video was read: show it, with self.stack.setCurrentIndex(1)
        def keeps(self) -> str | None: ...          # words when the open one has to stay (the user said so)

``self.job`` is the page's own long work: while it runs, nothing else is opened.
"""
from __future__ import annotations

from PySide6.QtWidgets import QFileDialog, QStackedWidget, QVBoxLayout, QWidget

from . import intake, media, motion, moves
from .bus import busy_note
from .emptypage import EmptyPage
from .errors import MediaError
from .widgets import page


class OneVideoPage(QWidget):
    texts = None

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        self.clip = self.job = self.opening = None

    def lay_out(self, work: QWidget):
        texts = self.texts
        self.empty = EmptyPage(texts.DROP_HERE, texts.DESCRIPTION, [(texts.CHOOSE_FILE, self.choose_file)])
        self.empty_words, self.empty_problem = self.empty.words, self.empty.trouble
        self.stack = QStackedWidget()
        self.stack.addWidget(self.empty)
        self.stack.addWidget(work)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.stack)

    # ----- what the page adds -----
    def show_clip(self, clip):
        raise NotImplementedError

    def keeps(self) -> str | None:
        return None

    # ----- opening -----
    def working(self) -> bool:
        return self.job is not None and self.job.active

    def choose_file(self):
        texts = self.texts
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('video',))))
        where = str(self.clip.path.parent) if self.clip else ''
        chosen, _ = QFileDialog.getOpenFileName(self, texts.CHOOSE_TITLE, where,
                                                f'{texts.VIDEO_FILES} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.accept_files([chosen])

    def accept_files(self, paths) -> str | None:
        """Open the first video of these files and folders."""
        texts = self.texts
        if self.working():
            return busy_note(texts.TITLE)
        if (kept := self.keeps()) is not None:
            return kept
        if self.opening is not None and self.opening.active:
            self.opening.cancel()

        def read(job):
            taken = intake.take(paths)
            if not taken.files:
                raise MediaError(taken.nothing())
            clip = media.read(taken.files[0], cancel=job.token)
            if clip.video is None:
                raise MediaError(texts.SOUND_ONLY.format(name=clip.path.name))
            if not clip.seconds:
                raise MediaError(texts.LENGTH_UNKNOWN.format(name=clip.path.name))
            return clip, texts.ONE_AT_A_TIME if len(taken.files) > 1 else taken.note()
        with moves.change(self.stack):
            self.empty.say(texts.OPENING if self.clip is None else '')
            self.empty.problem()                            # about the file tried before
        self.opening = job = self.ctx.jobs.submit(texts.OPENING.rstrip('…'), texts.TITLE, read, ask_before_close=False, start=False)
        self.listen(job, lambda result: self._opened(job, result))
        return None

    @staticmethod
    def listen(job, ended):
        """Hear the job's end, also one that comes at once: it starts only after someone is listening."""
        job.finished.connect(ended)
        job.start()

    @moves.gliding(lambda self: [(self.stack, ())], duration=motion.NORMAL)
    def _opened(self, job, result):
        if job is not self.opening:
            return                                          # another one was opened meanwhile
        self.empty.say()
        if result is None:
            self.empty.problem(job.error)
            if job.error and self.clip is not None:         # the one that is open stays
                self.ctx.bus.message.emit(job.error)
            return
        clip, note = result
        self.show_clip(clip)
        if note:
            self.ctx.bus.message.emit(note)
