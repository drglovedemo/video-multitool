"""The page's part that saves: one video or several, putting an old version back, new file names, and sending on what was saved. The work itself
is in ``work.py`` and runs in a job; ``LibraryPage`` (``ui.py``) is made with this class."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QTimer, Qt

from core import safety, sendto, tags
from core.errors import Cancelled, MultitoolError

from . import copies, logic, texts, work
from .panel import bin_name


@dataclass
class Saving:
    kind: str
    key: str
    path: Path
    job: object = None
    share: float = 0.0
    result: object = None                   # (what was saved, the list's line anew): kept even if Stop came too late
    given: dict | None = None               # the changes, for one video
    has: frozenset = frozenset(tags.FIELDS)     # what that file has a place for
    several: work.Several | None = None     # the same for more than one video
    keys: frozenset = frozenset()           # all the videos that are being saved
    words: str = ''                         # "12 videos chosen, 3 GB"
    at: tuple = (0, '')                     # which of them it is at: number, file name
    then: object = None                     # called with whether all of it was saved

    def holds(self, key: str) -> bool:
        return key == self.key or key in self.keys


def group(videos) -> str:
    """What stands for several videos where one has its key."""
    return '\0'.join(video.key for video in videos)


def _stored(name: str, value):
    """A typed value as it would be saved; what cannot be is itself."""
    try:
        return tags.checked({name: value})[name]
    except tags.BadDetail:
        return value


class SavingPart:
    """Mixed into the page: ``self`` is the page."""

    def save(self, kind: str):
        form, videos = self.panel.form, self.list.videos()
        if self.saving is not None or not self.editing:
            return
        if len(videos) > 1:
            if self.editing == group(videos) and not form.check():
                self._save_several(kind, self._to_save(), videos)
            return
        changes = form.changes()
        if not changes or self.opened is None or self.opened.key != self.editing:
            return
        if kind == work.ORIGINAL:
            if self._means_a_copy(videos[0]):
                return
            question = texts.CONFIRM.format(name=self.opened.path.name, bin=bin_name())
            if self.opened.names > 1:
                question += f'\n\n{texts.OTHER_NAME}'
            if not self.confirm(texts.CONFIRM_TITLE, question, yes=texts.CONFIRM_YES):
                return
        self._start(kind, changes, {work.COPY: texts.JOB_COPY, work.ORIGINAL: texts.JOB_ORIGINAL}[kind])

    @staticmethod
    def _means_a_copy(video) -> bool:
        return video.now is not video

    def save_all(self):
        """Every video with edits, also those the search hides."""
        videos = [video for video in self.list.model().videos.values() if video.key in self.edits and self.can_edit(video)]
        if videos and self.saving is None:
            self._save_several(work.COPY, videos, videos)

    def _save_several(self, kind: str, videos, chosen, then=None):
        """``chosen``: the videos the panel names. ``then(whole)``: when it is over, whether all of them were saved."""
        if not videos or self.saving is not None:
            return
        if kind == work.ORIGINAL and (any(map(self._means_a_copy, videos)) or not self.confirm(
                texts.CONFIRM_SEVERAL_TITLE, texts.CONFIRM_SEVERAL.format(count=len(videos), bin=bin_name()), yes=texts.CONFIRM_SEVERAL_YES)):
            return
        items = [(video, self.edits.of(video.key)) for video in videos]
        self.edits.belong_to(self.list.model().videos)
        about = dict(self.edits.about)
        places = list(self.places) if self.setting('keep_folders') is True else None
        root, guard = safety.output_folder(), self.ctx.guard
        self._begin_several(kind, items, chosen, texts.JOB_COPIES if kind == work.COPY else texts.JOB_ORIGINALS, then,
                            lambda result, job, moved: work.run_several(
                                result, kind, items, guard(root), known=self.copies, places=places, typed=self.edits.of, about=about,
                                cancel=job.token, moved=moved, log=job.log))

    def rename_files(self, items):
        """``items``: (the list's line, its file's new name)."""
        if not items or self.saving is not None:
            return
        root, guard = safety.output_folder(), self.ctx.guard
        self._begin_several(work.RENAME, items, [video for video, _name in items], texts.JOB_RENAME, None,
                            lambda result, job, moved: work.rename_several(
                                result, items, guard(root), known=self.copies, cancel=job.token, moved=moved))

    def _begin_several(self, kind: str, items, chosen, title: str, then, do):
        videos = [video for video, _what in items]
        result = work.Several(len(videos))
        self.saving = saving = Saving(kind, group(chosen), videos[0].path, several=result, words=self._several_words(chosen),
                                      keys=frozenset(video.key for video in videos), at=(1, videos[0].now.path.name), then=then)
        moved = self._teller(saving)

        def told(number: int, share: float):
            saving.at = number, videos[number - 1].now.path.name
            moved((number - 1 + share) / len(videos))

        def work_on(job):
            saving.job = job
            do(result, job, told)
            if result.stopped:
                raise Cancelled()
            if result.failed:
                raise MultitoolError('\n'.join([texts.SEVERAL_SOME[kind].format(done=len(result.done), count=result.count),
                                                *(texts.SEVERAL_FAILED.format(name=name, reason=why) for name, why in result.failed)]))
        self._begin(title, work_on)

    def put_back(self):
        if self.saving is not None or self.opened is None or self.opened.change is None:
            return
        if self.confirm(texts.PUT_BACK_TITLE, texts.PUT_BACK_CONFIRM.format(name=self.opened.path.name, bin=bin_name()), yes=texts.PUT_BACK_YES):
            self._start(work.BACK, self.opened.change, texts.JOB_BACK)

    def _start(self, kind: str, given: dict, title: str):
        video = self.list.model().videos.get(self.opened.key)
        if video is None:
            return
        self.saving = saving = Saving(kind, video.key, self.opened.path, given=given, has=self.opened.holds)
        root, guard, moved = safety.output_folder(), self.ctx.guard, self._teller(saving)
        places, known = list(self.places) if self.setting('keep_folders') is True else (), self.copies
        self.edits.belong_to(self.list.model().videos)
        about = self.edits.about.get(video.key)

        def work_on(job):
            saving.job = job
            at = guard(root)
            saved = work.run(kind, video, given, at, known=known, into=copies.folders(video, places, at.root), about=about, cancel=job.token,
                             moved=moved, log=job.log)
            saving.result = saved, work.line_after(video, kind, saved, at)
        self._begin(title, work_on)

    def _teller(self, saving):
        """``moved(share)`` for the working thread: the news go out at every half per cent, and with every file."""
        told, last = self.told, [None]

        def moved(share: float):
            if (now := (int(share * 200), saving.at[0])) != last[0]:
                last[0] = now
                saving.job.report(share * 100)
                told.moved.emit(share)
        return moved

    def _begin(self, title: str, work_on):
        saving = self.saving
        self.outcomes.pop(saving.key, None)
        self.pictures.leave_alone = saving.keys | {saving.key}          # nothing else on the page reads the files now
        self.background.keep_only(lambda key: not saving.holds(key[1]))
        if self.opened is not None and saving.holds(self.opened.key):
            self.panel.let_go()
        saving.job = self.ctx.jobs.submit(title, texts.TITLE, work_on, on_done=lambda _result: self._saved(), start=False)
        saving.job.start()
        self._moved(0.0)
        self._show()
        self.panel.working.key.setFocus(Qt.FocusReason.OtherFocusReason)       # the key that was pressed is gone

    def stop(self):
        if self.saving is not None:
            self.saving.job.cancel()
            self._show()

    def _moved(self, share: float):
        if self.saving is None:
            return
        saving, percent = self.saving, int(share * 100)
        saving.share = share
        self.ctx.bus.status.emit('library', texts.LINE[saving.kind].format(name=saving.path.name, percent=percent) if saving.several is None else
                                 texts.SEVERAL_LINE[saving.kind].format(number=saving.at[0], count=saving.several.count, percent=percent))
        if self.panel.parts.currentWidget() is self.panel.working:      # (it is there only for what is being saved)
            self._show_saving()

    # ----- when it is over -----
    def _saved(self):
        """It ended: saved, stopped or failed."""
        if self._closed:
            return
        saving, self.saving = self.saving, None
        self.pictures.leave_alone = frozenset()
        self.list.viewport().update()
        if self.panel.working.key.hasFocus():
            self.list.setFocus(Qt.FocusReason.OtherFocusReason)
        self._tell_line()
        self.panel.shown_key = ''
        if saving.several is not None:
            self._saved_several(saving)
        elif saving.result is None:
            problem = saving.job.problem or (Cancelled() if saving.job.token.cancelled else MultitoolError(saving.job.error))
            self.outcomes[saving.key] = work.Outcome(saving.kind, problem=problem)
            if not isinstance(problem, Cancelled):
                self.failed.add(saving.key)
            if isinstance(problem, work.OtherFile):
                self._look_first({saving.key})
            self.list.viewport().update()
            self._show()
        else:
            saved, line = saving.result
            self.outcomes[saving.key] = work.Outcome(saving.kind, saved=saved)
            given = {} if saving.kind == work.BACK else dict(saving.given)
            for name, value in self.edits.of(saving.key).items():
                if name not in saving.has:          # typed for several videos, and this one has no place for it: the form said so
                    given[name] = _stored(name, value)
            self._take_saved({saving.key: given}, [line])
            self._show()

    def _saved_several(self, saving):
        """What was done stays done, also after Stop or a failure. What was not saved is still typed."""
        result, job = saving.several, saving.job
        unexpected = job.problem or (MultitoolError(job.error) if job.error else None)
        problem = None if result.stopped or result.failed else unexpected
        if not result.done and not result.same and not result.failed:
            outcome = work.Outcome(saving.kind, problem=problem or Cancelled())
        else:
            outcome = work.Outcome(saving.kind, problem=problem, several=result)
        if len(saving.keys) == 1 and saving.kind != work.RENAME and outcome.several is not None:      # said as for one video
            outcome = work.Outcome(saving.kind, saved=result.done[0]) if result.done else \
                work.Outcome(saving.kind, problem=MultitoolError(result.failed[0][1])) if result.failed else None
        if outcome is not None:
            self.outcomes[saving.key] = outcome
        self.opened = None
        self.failed.update(result.bad)
        if (result.done or result.same) and self.editing == saving.key:
            self.editing = ''               # the panel says how it went; what was not saved is still typed
        self._take_saved(result.good, result.fresh)
        if result.moves:
            self._files_moved(result.moves)
        if result.other:
            self._look_first(result.other)
        self._show()
        if saving.then is not None:
            saving.then(not result.bad and not result.stopped and problem is None)

    def _look_first(self, keys):
        """The files are not the ones the edits were typed for: they are read again, and what is typed can be saved once it was said."""
        self.opened = None
        self.edits.not_about(keys)
        QTimer.singleShot(0, self, self._look_quietly)

    def _take_saved(self, good: dict[str, dict], lines):
        """``good``: key -> the details that are in the file now. What was typed for it since stays an edit."""
        model = self.list.model()
        self.failed.difference_update(good)
        self._renew(lines)
        left = {}
        for key, given in good.items():
            draft = {name: value for name, value in self.edits.of(key).items() if name not in given or _stored(name, value) != given[name]}
            if draft:
                left[key] = draft
        self.edits.forget(good)
        if left:
            self.edits.change(left)
            self.edits.settle()
        if self.editing in good and self.editing not in left:
            self.editing = ''
        self.notes.changed()
        self.opened = None
        with self._rows_moving():
            self.list.arrange()
        if lines:
            self._keep_known(model)
        self._refresh()

    def _renew(self, lines):
        """These lines were read anew. Another line can mean the same file: the copy itself, when its folder is in the list too."""
        model = self.list.model()
        files = {logic.key_of(line.now.path): line.now for line in lines}
        mine = {line.key for line in lines}
        others = []
        if files:
            for video in model.videos.values():
                if video.key in mine:
                    continue
                if (file := files.get(video.key)) is not None:
                    others.append(file)
                elif video.copy is not None and (file := files.get(logic.key_of(video.copy.path))) is not None:
                    others.append(logic.replace(video, copy=file))
        self.touched.update(line.key for line in (*lines, *others))
        model.replace_many([*lines, *others])

    def _files_moved(self, moves):
        """Files that are lines of the list themselves have other names now: the same lines, in the same places."""
        model, new = self.list.model(), {logic.key_of(old): path for old, path in moves}
        self.places = [str(new.get(logic.key_of(place), place)) for place in self.places]
        self.remember('places', self.places)
        chosen = {logic.key_of(new[key]) if key in new else key for key in (video.key for video in self.list.videos())}
        model.videos = {line.key: line for line in (logic.replace(video, path=new[key], words='') if key in new else video
                                                    for key, video in model.videos.items())}
        new_keys = {key: logic.key_of(path) for key, path in new.items()}
        self.edits.renamed(new_keys)
        self.notes.renamed(new_keys)
        for old in self.failed & new.keys():
            self.failed.discard(old)
            self.failed.add(new_keys[old])
        self.touched.update(new_keys, new_keys.values())
        self.editing = '\0'.join(new_keys.get(key, key) for key in self.editing.split('\0'))
        for group_key in [key for key in self.outcomes if not new.keys().isdisjoint(key.split('\0'))]:
            self.outcomes['\0'.join(logic.key_of(new.get(key, key)) for key in group_key.split('\0'))] = self.outcomes.pop(group_key)
        self._forget_unlisted()
        self.list.arrange()
        self.list.choose_all(chosen)
        QTimer.singleShot(0, self, self._look_quietly)

    def _keep_known(self, model):
        """The changed files' lines are remembered; while the folders are looked through, that writes the list anyway."""
        if self.looking is None:
            videos, store = list(model.videos.values()), self.known
            self.ctx.jobs.submit(texts.JOB_LOOK, texts.TITLE, lambda _job: store.save(videos), ask_before_close=False)

    # ----- sending -----
    def _send(self, target: str):
        """The files the chosen lines mean. With edits that are not saved it is asked what is to go."""
        videos = self.list.videos()
        unsaved = [video for video in videos if video.key in self.edits]
        if unsaved:
            answers = [('save', texts.SEND_SAVE)] if self.saving is None and all(map(self.can_edit, unsaved)) else []
            answer = self.ask(texts.UNSAVED_TITLE, texts.SEND_QUESTION.format(count=len(unsaved)), [*answers, ('as_is', texts.SEND_AS_IS)])
            if not answer:
                return
            if answer == 'save':
                self._save_and_send(target, videos, unsaved)
                return
        self._send_now(target, [video.key for video in videos])

    def _send_now(self, target: str, keys):
        videos = self.list.model().videos
        self.ctx.bus.message.emit(sendto.send_files(self.ctx.bus, target, [videos[key].now.path for key in keys if key in videos]))

    def _save_and_send(self, target: str, videos, unsaved):
        for video in unsaved:
            try:
                tags.checked(self.edits.of(video.key))
            except tags.BadDetail as error:
                self.list.choose(video.key)
                self.ctx.bus.message.emit(texts.SEND_WRONG.format(name=video.now.path.name, reason=error))
                return
        keys = [video.key for video in videos]

        def then(whole: bool):
            if whole:
                self._send_now(target, keys)
            else:
                self.ctx.bus.message.emit(texts.SEND_NOT)
        self._save_several(work.COPY, unsaved, unsaved, then)
