"""The Library page: folders of videos as a list, the chosen one beside it, and saving its details."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, replace
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QLineEdit, QMenu, QToolButton, QVBoxLayout, QWidget

from core import icons, media, motion, moves, safety, sendto, strip, theme, words
from core.bus import intake_note
from core.errors import Cancelled, MultitoolError
from core.proof import Unproven
from core.widgets import EmptyHint, MenuButton, add_shortcut, button, confirm, label, page, show_file

from . import logic, table, texts, work
from .background import Background
from .panel import COVER_SIDE, Panel, bin_name
from .parts import Pictures, Sign, fitted

LOOK_AFTER = 60             # seconds: the page looks for new files when it is opened again after this long
GATHER_MS = 700             # what was read is put into the list this often, not file by file
PANEL = 400, 350            # px: the panel's width, and in a small window
SMALL_WINDOW = 1100


class _Told(QObject):
    """News from the working threads."""
    found = Signal(object, object)          # videos, folders that are not there
    read = Signal(object)                   # logic.Video
    moved = Signal(float)


@dataclass
class _Saving:
    kind: str
    key: str
    path: Path
    job: object = None
    share: float = 0.0
    result: object = None                   # (what was saved, the file read anew): kept even if Stop came too late


class _Search(QLineEdit):
    """Esc empties it."""

    def keyPressEvent(self, event):     # noqa: N802 (Qt's name)
        if event.key() == Qt.Key.Key_Escape and self.text():
            self.clear()
            return
        super().keyPressEvent(event)


class LibraryPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.setAcceptDrops(False)          # the window takes drops for the open page
        self.ctx = ctx
        self.places = logic.usable_places(ctx.settings.section('library', logic.DEFAULTS).get('places'))
        self.known = logic.Known()
        self.missing: list[str] = []
        self.looking = None                 # the job that looks through the folders
        self._again = False
        self._closed = False
        self._looked_at = 0.0
        self._fresh: list[logic.Video] = []
        self._read_count = self._to_read = 0
        self.opened: work.Opened | None = None
        self.drafts: dict[str, dict] = {}
        self.editing = ''                   # the key of the video whose form is open
        self.outcomes: dict[str, work.Outcome] = {}
        self.saving: _Saving | None = None
        self._wanted_file = ''              # a file that was handed over: chosen as soon as it is listed
        self.told = _Told(QCoreApplication.instance())      # not the page's: a thread may still send when the page is gone
        self.told.found.connect(self._found)
        self.told.read.connect(self._read)
        self.told.moved.connect(self._moved)
        self.background = Background()
        self.pictures = Pictures(self.background)
        self._build()
        self._gather = QTimer(self)
        self._gather.setSingleShot(True)
        self._gather.setInterval(GATHER_MS)
        self._gather.timeout.connect(self._take_in)
        self._typing = QTimer(self)
        self._typing.setSingleShot(True)
        self._typing.setInterval(150)
        self._typing.timeout.connect(self._search)
        self._refresh()
        self._show()

    # ----- the parts -----
    def _build(self):
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self._tools())
        column.addWidget(self._missing_line())
        column.addWidget(self._drop_area(), 1)
        column.addWidget(self._middle(), 1)
        add_shortcut(self, 'Ctrl+F', self.search.setFocus, self.search, texts.SEARCH_NAME)
        add_shortcut(self, 'F5', self.look, self.again, texts.LOOK_AGAIN)

    def _tools(self) -> QWidget:
        self.tools = QWidget()
        line = QHBoxLayout(self.tools)
        line.setContentsMargins(theme.SIDE, 12, theme.SIDE - 9, 10)
        line.setSpacing(4)
        self.search = _Search()
        self.search.setPlaceholderText(texts.SEARCH)
        self.search.setAccessibleName(texts.SEARCH_NAME)
        self.search.setMinimumWidth(160)
        self.search.setMaximumWidth(320)
        self.search.textChanged.connect(lambda _text: self._typing.start())
        self.clear = self.search.addAction(icons.icon('close', theme.PALETTE['muted'], 14), QLineEdit.ActionPosition.TrailingPosition)
        self.clear.setToolTip(texts.CLEAR_SEARCH)
        for key in self.search.findChildren(QToolButton):      # the button Qt makes for it: the app's look for one in a box
            key.setProperty('fieldbutton', True)
        self.clear.triggered.connect(self.search.clear)
        self.clear.setVisible(False)
        theme.bind(self.search, lambda: self.clear.setIcon(icons.icon('close', theme.PALETTE['muted'], 14)))
        self.count = label('', 'dim')
        self.add_key = button(texts.ADD_FOLDER, self.choose_folder)
        self.folders = MenuButton(texts.FOLDERS, None, texts.FOLDERS_TIP, align='right')
        self.folders.menu.aboutToShow.connect(self._fill_folders)
        self.again = button(texts.LOOK_AGAIN, self.look, tip=texts.LOOK_AGAIN_TIP)
        line.addWidget(self.search, 1)
        line.addSpacing(8)
        line.addWidget(self.count)
        line.addStretch(1)
        for part in (self.add_key, self.folders, self.again):
            line.addWidget(part)
        return self.tools

    def _missing_line(self) -> QWidget:
        self.missing_box = QWidget()
        line = QHBoxLayout(self.missing_box)
        line.setContentsMargins(theme.SIDE, 0, theme.SIDE, 10)
        self.missing_words = Sign(None)
        self.missing_words.setToolTip(texts.MISSING_TIP)
        line.addWidget(self.missing_words, 1)
        return self.missing_box

    def _drop_area(self) -> QWidget:
        self.empty = QWidget()
        around = QVBoxLayout(self.empty)
        around.setContentsMargins(theme.SIDE, theme.SIDE, theme.SIDE, theme.SIDE)
        area = QFrame()
        area.setProperty('role', 'drop')
        line = QHBoxLayout()
        line.setContentsMargins(28, 26, 28, 0)
        line.setSpacing(8)
        line.addWidget(label(texts.DROP_HERE, 'big_title'))
        line.addSpacing(16)
        line.addWidget(button(texts.CHOOSE_FOLDER, self.choose_folder, 'line'))
        line.addStretch(1)
        inside = QVBoxLayout(area)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.addLayout(line)
        inside.addStretch(1)
        around.addWidget(area)
        return self.empty

    def _middle(self) -> QWidget:
        self.middle = QWidget()
        line = QHBoxLayout(self.middle)
        line.setContentsMargins(theme.SIDE, 0, 0, 0)
        line.setSpacing(0)
        self.list = table.List(self.pictures)
        self.hint = EmptyHint(self.list, texts.LOOKING)
        self.list.chosen.connect(self._show)
        self.list.opened.connect(self.edit)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        self.list.verticalScrollBar().valueChanged.connect(lambda _value: self._let_go_of_pictures())
        listed = QVBoxLayout()
        listed.setContentsMargins(0, 0, 0, theme.SIDE - 4)
        listed.addWidget(self.list)
        line.addLayout(listed, 1)
        self.panel = Panel()
        self.panel.cancel.clicked.connect(self.stop_editing)
        look, form = self.panel.look, self.panel.form
        look.edit.connect(self.edit)
        look.convert.connect(lambda: self._send('convert'))
        look.show_file.connect(self._show_chosen)
        look.show_result.connect(self._show_result)
        look.put_back.connect(self.put_back)
        form.changed.connect(self._typed)
        form.copy.connect(lambda: self.save(work.COPY))
        form.original.connect(lambda: self.save(work.ORIGINAL))
        self.panel.working.stop.connect(self.stop)
        line.addWidget(self.panel)
        return self.middle

    def resizeEvent(self, event):       # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        wide = event.size().width() - strip.bar_room(self)          # else the bar would come and go with the panel's width
        self.panel.setFixedWidth(PANEL[0] if wide >= SMALL_WINDOW else PANEL[1])

    # ----- folders -----
    def choose_folder(self):
        chosen = QFileDialog.getExistingDirectory(self, texts.CHOOSE_FOLDER_TITLE)
        if chosen:
            self.accept_files([chosen])

    def accept_files(self, paths) -> str | None:
        """Folders are added to the list; a single video too, and it is chosen."""
        usable = [Path(os.path.abspath(path)) for path in paths if os.path.isdir(path) or media.kind_of(path) == 'video' and os.path.isfile(path)]
        if not usable:
            return intake_note(0, 0, len(paths))
        self.places, fresh = logic.with_places(self.places, usable)
        self._wanted_file = next((logic.key_of(path) for path in usable if not os.path.isdir(path)), '')
        self._remember()
        if self._wanted_file in self.list.model().videos:
            self._choose_wanted()
        if fresh or not self._looked_at:
            self.look()
        self._refresh()
        return None

    def forget_folder(self, place: str):
        """Off the list; nothing happens to the folder."""
        self.places = [other for other in self.places if other != place]
        self.missing = [other for other in self.missing if other != place]
        self._remember()
        model = self.list.model()
        model.videos = {key: video for key, video in model.videos.items()
                        if any(logic.is_inside(video.path, other) for other in self.places)}
        self._forget_drafts()
        with self._rows_moving():
            self.list.arrange()
        self._refresh()
        self.look()

    def _remember(self):
        self.ctx.settings.update_section('library', places=self.places)

    def _fill_folders(self):
        menu = self.folders.menu
        menu.clear()
        for place in self.places:
            name = place.replace('&', '&&')
            one = menu.addMenu(self.fontMetrics().elidedText(name, Qt.TextElideMode.ElideMiddle, 420))
            one.setToolTipsVisible(True)
            there = place not in self.missing
            show = one.addAction(texts.SHOW_FOLDER, lambda place=place: show_file(place, self))
            show.setEnabled(there)
            one.addAction(texts.FORGET_FOLDER, lambda place=place: self.forget_folder(place)).setToolTip(texts.FORGET_TIP)

    # ----- looking through them -----
    def look(self):
        """Find the videos, then read the ones that are new or changed. Once more when it was asked for meanwhile."""
        if self.looking is not None:
            self._again = True
            self.looking.token.cancel()
            return
        if not self.places:
            self._looked_at = 0.0
            self._refresh()
            return
        self._looked_at = time.monotonic()
        places, first = list(self.places), not self.list.model().videos
        known = {key: replace(video) for key, video in self.list.model().videos.items()}
        self._read_count = self._to_read = 0
        told, store = self.told, self.known

        def work_through(job):
            before = known or (store.load() if first else {})
            videos, missing = logic.look(places, before, job.token)
            job.token.check()
            told.found.emit(videos, missing)
            newest = {video.key: video for video in videos}

            def one(video):
                newest[video.key] = video
                told.read.emit(video)
            try:
                logic.read_all([video for video in videos if not video.ready and not video.away], one, job.token)
            finally:
                store.save(newest.values())
        self.looking = self.ctx.jobs.submit(texts.JOB_LOOK, texts.TITLE, work_through, on_done=lambda _result: self._looked(),
                                            ask_before_close=False)
        self._refresh()

    def _found(self, videos, missing):
        model = self.list.model()
        model.videos = {video.key: video for video in videos if any(logic.is_inside(video.path, place) for place in self.places)}
        self.missing = [place for place in missing if place in self.places]
        self._to_read = sum(not video.ready and not video.away for video in videos)
        self._forget_drafts()
        with self._rows_moving():
            self.list.arrange()
        self._choose_wanted()
        self._refresh()

    def _forget_drafts(self):
        """What was typed for a file that is gone can never be saved."""
        self.drafts = {key: draft for key, draft in self.drafts.items() if key in self.list.model().videos}

    def _choose_wanted(self):
        """The file that was handed over, or the first one when nothing is chosen."""
        model = self.list.model()
        if self._wanted_file in model.videos:
            if not any(video.key == self._wanted_file for video in model.shown):
                self.search.clear()
                self._search()
            self.list.choose(self._wanted_file)
            self._wanted_file = ''
        elif not self.list.videos() and model.shown and not self.search.text():
            self.list.selectRow(0)

    def _read(self, video):
        self._read_count += 1
        self._fresh.append(video)
        if not self._gather.isActive():
            self._gather.start()

    def _take_in(self):
        """What was read since the last time, into the list. A long list takes longer to sort: then it is done less often."""
        began = time.perf_counter()
        fresh, self._fresh = self._fresh, []
        with self._rows_moving():
            self.list.model().replace_many(fresh)
            self.list.arrange()
        self._refresh()
        self._gather.setInterval(max(GATHER_MS, min(5 * GATHER_MS, int((time.perf_counter() - began) * 20_000))))

    def _looked(self):
        if self._closed:
            return
        failed = self.looking is not None and self.looking.problem is not None
        self.looking = None
        self._gather.stop()
        self._take_in()
        if self._again:
            self._again = False
            self.look()
        elif failed:
            self._looked_at = 0.0
        self._refresh()

    # ----- searching -----
    def _search(self):
        self._typing.stop()
        with self._rows_moving():
            self.list.model().wanted = self.search.text()
            self.list.arrange()
        self._refresh()

    def _rows_moving(self):
        """The lines of the list glide to their places."""
        shown = self.list.model()
        return moves.change(self.list, lambda: moves.rows_in_sight(self.list, lambda row: shown.shown[row].key), duration=motion.QUICK)

    def _let_go_of_pictures(self):
        seen = self.list.seen()
        self.background.keep_only(lambda key: key[0] != 'picture' or key[1] in seen)

    # ----- the chosen video -----
    def chosen(self) -> logic.Video | None:
        videos = self.list.videos()
        return videos[0] if len(videos) == 1 else None

    @moves.gliding(lambda self: [(self.panel, ())])
    def _show(self):
        """The panel, for what is chosen now."""
        videos = self.list.videos()
        if len(videos) != 1:
            self.background.keep_only(lambda key: key[0] != 'open')
            self.opened = None
            size = words.size(sum(video.size for video in videos))
            shown = bool(self.list.model().shown)
            self.panel.nothing(texts.SEVERAL.format(count=len(videos), size=size) if videos else texts.CHOOSE_ONE if shown else '')
            return
        video = videos[0]
        if self.saving is not None and self.saving.key == video.key:
            self.panel.head(video)
            self.panel.work(self.saving.kind, self.saving.share, self.saving.job.token.cancelled)
        elif video.away:
            self.opened = None
            self.panel.trouble(video, texts.AWAY_TIP)
        elif self.opened is not None and self._is_open(video):
            self._tell()
        else:
            self._open(video)

    def _is_open(self, video) -> bool:
        return self.opened.video.key == video.key and (not video.ready or (video.size, video.changed) == (
            self.opened.video.size, self.opened.video.changed))

    def _open(self, video):
        key = 'open', video.key, video.changed
        self.background.keep_only(lambda other: other[0] != 'open' or other == key)
        self.opened = None
        self.panel.reading(video)
        root, guard = safety.output_folder(), self.ctx.guard
        path = video.path

        def read(cancel):
            fresh = logic.read_video(path, cancel)
            if fresh.problem:
                raise MultitoolError(fresh.problem)
            return work.open_video(fresh, guard(root), lambda cover: fitted(cover, COVER_SIDE * 2), cancel)
        self.background.ask(key, read, self._have_opened)

    @moves.gliding(lambda self: [(self.panel, ())])
    def _have_opened(self, key, result):
        video = self.chosen()
        if video is None or video.key != key[1]:
            return
        if isinstance(result, Exception):
            self.panel.trouble(video, str(result))
            return
        self.opened = result
        if (result.video.size, result.video.changed) != (video.size, video.changed) or not video.ready:
            self.list.model().replace_many([result.video])
        self._tell()

    def _tell(self):
        """The opened file: its form while it is edited, else what is in it."""
        key = self.opened.video.key
        busy = self.saving is not None
        if self.editing == key or key in self.drafts:
            self.editing = key
            if self.panel.parts.currentWidget() is not self.panel.form or self.panel.shown_key != key:
                self.panel.edit(self.opened, self.drafts.get(key))
                self.panel.shown_key = key
                self._say_problem(self.outcomes.get(key))
            self.panel.form.set_keys(busy)
            return
        self.panel.shown_key = key
        self.panel.tell(self.opened, self.outcomes.get(key), self._can_convert(), busy)

    def _say_problem(self, outcome):
        """Why saving what stands in the form did not work."""
        if outcome is not None and outcome.stopped:
            self.panel.form.say(texts.STOPPED[outcome.kind], 'info', 'text')
        elif outcome is not None and outcome.problem is not None:
            told = isinstance(outcome.problem, Unproven)        # it says itself that the original was left alone
            self.panel.form.say(str(outcome.problem) if told else f'{texts.FAILED[outcome.kind]}. {outcome.problem}')

    def _can_convert(self) -> bool:
        return any(spec.id == 'convert' for spec in self.ctx.bus.tools) and self.ctx.bus.offers('convert')

    # ----- editing -----
    def edit(self):
        video = self.chosen()
        if self.opened is None or video is None or not self.opened.holds or self.saving is not None or self.opened.video.key != video.key:
            return
        self.editing = video.key
        self.outcomes.pop(video.key, None)
        with moves.change(self.panel, duration=motion.QUICK):
            self._tell()
        first = next((box for box in self.panel.form.boxes.values() if box.isEnabled()), None)
        if first is not None:
            first.setFocus(Qt.FocusReason.OtherFocusReason)

    def stop_editing(self):
        self.drafts.pop(self.editing, None)
        self.outcomes.pop(self.editing, None)
        self.editing = ''
        self.panel.shown_key = ''
        self._show()
        self.list.setFocus(Qt.FocusReason.OtherFocusReason)

    def _typed(self):
        self.outcomes.pop(self.editing, None)
        draft = self.panel.form.draft()
        if draft:
            self.drafts[self.editing] = draft
        else:
            self.drafts.pop(self.editing, None)
        self.panel.form.set_keys(self.saving is not None)

    # ----- saving -----
    def save(self, kind: str):
        changes = self.panel.form.changes()
        if not changes or self.saving is not None or self.opened is None:
            return
        if kind == work.ORIGINAL:
            question = texts.CONFIRM.format(name=self.opened.path.name, bin=bin_name())
            if self.opened.names > 1:
                question += f'\n\n{texts.OTHER_NAME}'
            if not confirm(self, texts.CONFIRM_TITLE, question, yes=texts.CONFIRM_YES):
                return
        self._start(kind, changes, {work.COPY: texts.JOB_COPY, work.ORIGINAL: texts.JOB_ORIGINAL}[kind])

    def put_back(self):
        if self.saving is not None or self.opened is None or self.opened.change is None:
            return
        if confirm(self, texts.PUT_BACK_TITLE, texts.PUT_BACK_CONFIRM.format(name=self.opened.path.name, bin=bin_name()),
                   yes=texts.PUT_BACK_YES):
            self._start(work.BACK, self.opened.change, texts.JOB_BACK)

    def _start(self, kind: str, given: dict, title: str):
        video = self.opened.video
        self.saving = saving = _Saving(kind, video.key, video.path)
        self.outcomes.pop(video.key, None)
        self.pictures.leave_alone = video.key                           # nothing else on the page reads the file now
        self.background.keep_only(lambda key: key[1] != video.key)
        self.panel.work(kind, 0.0, False)
        root, guard, told, last = safety.output_folder(), self.ctx.guard, self.told, [-1]

        def moved(share: float):
            if int(share * 200) != last[0]:
                last[0] = int(share * 200)
                saving.job.report(share * 100)
                told.moved.emit(share)

        def work_on(job):
            saving.job = job
            saved = work.run(kind, saving.path, given, guard(root), cancel=job.token, moved=moved, log=job.log)
            saving.result = saved, None if kind == work.COPY else logic.read_video(saving.path)
        saving.job = self.ctx.jobs.submit(title, texts.TITLE, work_on, on_done=lambda _result: self._saved(),
                                          start=False)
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
        self.saving.share = share
        self.ctx.bus.status.emit('library', texts.LINE[self.saving.kind].format(name=self.saving.path.name, percent=int(share * 100)))
        video = self.chosen()
        if video is not None and video.key == self.saving.key:
            self.panel.work(self.saving.kind, share, self.saving.job.token.cancelled)

    def _saved(self):
        """It ended: saved, stopped or failed."""
        if self._closed:
            return
        saving, self.saving = self.saving, None
        self.pictures.leave_alone = ''
        self.list.viewport().update()
        if self.panel.working.key.hasFocus():
            self.list.setFocus(Qt.FocusReason.OtherFocusReason)
        self._tell_line()
        if saving.result is None:
            problem = saving.job.problem or (Cancelled() if saving.job.token.cancelled else MultitoolError(saving.job.error))
            self.outcomes[saving.key] = work.Outcome(saving.kind, problem=problem)
            self.panel.shown_key = ''
            self._show()
            return
        saved, fresh = saving.result
        self.outcomes[saving.key] = work.Outcome(saving.kind, saved=saved)
        self.drafts.pop(saving.key, None)
        if self.editing == saving.key:
            self.editing = ''
        self.panel.shown_key = ''
        if fresh is not None:
            self.opened = None
            with self._rows_moving():
                self.list.model().replace_many([fresh])
                self.list.arrange()
            self._keep_known()
        self._show()

    def _keep_known(self):
        """The changed file's line is remembered; while the folders are looked through, that writes the list anyway."""
        if self.looking is None:
            videos, store = list(self.list.model().videos.values()), self.known
            self.ctx.jobs.submit(texts.JOB_LOOK, texts.TITLE, lambda _job: store.save(videos), ask_before_close=False)

    # ----- sending and showing -----
    def _show_chosen(self):
        if (video := self.chosen()) is not None:
            show_file(video.path, self)

    def _show_result(self):
        video = self.chosen()
        if video is not None and (outcome := self.outcomes.get(video.key)) is not None and outcome.saved is not None:
            show_file(outcome.saved.path, self)

    def _send(self, target: str):
        paths = [video.path for video in self.list.videos()]
        self.ctx.bus.message.emit(sendto.send_files(self.ctx.bus, target, paths))

    def _menu(self, spot):
        videos = self.list.videos()
        if not videos or not self.list.indexAt(spot).isValid():
            return None
        menu = QMenu(self)
        menu.aboutToHide.connect(menu.deleteLater)
        opened = self.opened if len(videos) == 1 and self.opened is not None and self.opened.video.key == videos[0].key else None
        if len(videos) == 1:
            action = menu.addAction(texts.EDIT_MENU, self.edit)
            action.setEnabled(opened is not None and bool(opened.holds) and self.saving is None)
            menu.addAction(texts.SHOW_FILE, self._show_chosen).setEnabled(not videos[0].away)
        sendto.add_send_menu(menu, self.ctx.bus, 'library', self._send, enabled=any(not video.away for video in videos))
        if opened is not None and opened.change is not None:
            menu.addSeparator()
            menu.addAction(texts.PUT_BACK_MENU, self.put_back).setEnabled(self.saving is None)
        menu.popup(self.list.viewport().mapToGlobal(spot))
        return menu

    # ----- the page as a whole -----
    def _gliding(self) -> list:
        """Where a change is seen as a movement: the line of tools, or the whole page when its parts come or go."""
        filled = bool(self.places)
        stays = self.empty.isHidden() is filled and self.missing_box.isHidden() is not (filled and bool(self.missing))
        return [self.tools if stays else self]

    @moves.gliding(_gliding)
    def _refresh(self):
        videos, shown = self.list.model().videos, self.list.model().shown
        filled = bool(self.places)
        self.tools.setVisible(filled)
        self.middle.setVisible(filled)
        self.empty.setVisible(not filled)
        self.clear.setVisible(bool(self.search.text()))
        wanted = self.search.text().strip()
        self.count.setText('' if not videos else texts.COUNT_OF.format(found=len(shown), count=len(videos)) if wanted else
                           texts.COUNT.format(count=len(videos), size=words.size(sum(video.size for video in videos.values()))))
        self.hint.setText(texts.NOTHING_FOUND.format(words=wanted) if videos and wanted else
                          texts.LOOKING if self.looking is not None or not self._looked_at else texts.NO_VIDEOS)
        self.missing_box.setVisible(filled and bool(self.missing))
        if self.missing:
            names = [Path(place).name or place for place in self.missing]
            self.missing_words.say(texts.MISSING_ONE.format(name=names[0]) if len(names) == 1 else
                                   texts.MISSING_MORE.format(count=len(names), names=', '.join(names[:3]) + ('…' if len(names) > 3 else '')),
                                   'warning', 'warning')
        self.again.setEnabled(self.looking is None)
        self._tell_line()

    def _tell_line(self):
        """The page's line in the bottom bar; what is being saved goes first."""
        if self.saving is None:
            reading = self.looking is not None and self._to_read
            self.ctx.bus.status.emit('library', texts.LINE_READING.format(done=min(self._read_count, self._to_read), count=self._to_read)
                                     if reading else '')

    def shown(self):
        if self.places and time.monotonic() - self._looked_at > LOOK_AFTER or self.places and not self._looked_at:
            self.look()

    def has_unsaved(self) -> bool:
        return bool(self.drafts)

    def can_close(self) -> bool:
        return not self.drafts or confirm(self, texts.CLOSE_TITLE, texts.CLOSE_QUESTION.format(count=len(self.drafts)),
                                          yes=texts.CLOSE_YES, no=texts.CLOSE_NO)

    def shutdown(self):
        self._closed = True
        if self.looking is not None:
            self.looking.token.cancel()
        self._gather.stop()
        self._typing.stop()
        self.background.close()
        self.panel.release()
