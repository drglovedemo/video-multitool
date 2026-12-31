"""The Library page: folders of videos as a list, the chosen one beside it, and saving its details."""
from __future__ import annotations

import queue
import time
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QFileDialog, QHBoxLayout, QLineEdit, QMenu, QMessageBox, QToolButton, QVBoxLayout, QWidget

from core import icons, motion, moves, page_texts, safety, sendto, strip, tags, theme, words
from core.bus import intake_note
from core.emptypage import EmptyPage
from core.errors import Cancelled, MultitoolError
from core.proof import Unproven
from core.widgets import EmptyHint, MenuButton, add_select_all_key, add_shortcut, add_undo_keys, button, confirm, label, page, show_file

from . import copies, logic, pasted, table, texts, work
from .background import Background
from .edits import normal
from .names import Names
from .notes import Notes
from .panel import COVER_SIDE, EDIT_KEY, Panel, bin_name
from .parts import Pictures, Sign, fitted
from .saving import Saving, SavingPart, group

LOOK_AFTER = 60             # seconds: the page looks for new files when it is opened again after this long
LOOK_IN_FRONT = 30          # seconds: and when the app comes to the front after this long
PATIENCE = 0.1              # seconds: a disk that answers later than this is not waited for
ANSWERS_IN = 5              # seconds: what the Player says up to here is about what it was just given
GATHER_MS = 700             # what was read is put into the list this often, not file by file
PANEL = 400, 350            # px: the panel's width, and in a small window
SMALL_WINDOW = 1100


class _Told(QObject):
    """News from the working threads."""
    found = Signal(object, object, bool)    # videos, folders that are not there, whether their copies are known
    read = Signal(object)                   # logic.Video
    moved = Signal(float)


class _Search(QLineEdit):
    """Esc empties it."""

    def keyPressEvent(self, event):     # noqa: N802 (Qt's name)
        if event.key() == Qt.Key.Key_Escape and self.text():
            self.clear()
            return
        super().keyPressEvent(event)


class _Which(MenuButton):
    """Which videos the list shows: all of them, or those with something to do."""

    def __init__(self, chosen):
        super().__init__(texts.ONLY[''], None, texts.ONLY_NAME)
        self.chosen, self.value, self.choices = chosen, '', {}
        for name, words_ in texts.ONLY.items():
            self.choices[name] = self.add_action(words_, lambda _checked=False, name=name: self.choose(name))
            self.choices[name].setCheckable(True)
        self.choose('', quiet=True)

    def choose(self, name: str, quiet: bool = False):
        self.value = name
        self.setText(texts.ONLY[name])
        self.setAccessibleName(f'{texts.ONLY_NAME}: {texts.ONLY[name]}')
        for choice, action in self.choices.items():
            action.setChecked(choice == name)
        if not quiet:
            self.chosen()


def ask(parent, title: str, text: str, answers: list[tuple[str, str]]) -> str:
    """A question with an answer per button, [(key, words)], the first one the usual; '' for Cancel."""
    box = QMessageBox(QMessageBox.Icon.Question, title, text, parent=parent)
    keys = {key: box.addButton(words_, QMessageBox.ButtonRole.AcceptRole if number == 0 else QMessageBox.ButtonRole.ActionRole)
            for number, (key, words_) in enumerate(answers)}
    box.setEscapeButton(box.addButton(QMessageBox.StandardButton.Cancel))
    box.setDefaultButton(keys[answers[0][0]])
    box.exec()
    return next((key for key, button_ in keys.items() if box.clickedButton() is button_), '')


class LibraryPage(SavingPart, QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.setAcceptDrops(False)          # the window takes drops for the open page
        self.ctx = ctx
        self.places = logic.usable_places(self.setting('places'))
        self.known, self.copies = logic.Known(), copies.Copies()
        self.touched: set[str] = set()      # lines the page itself changed since the folders are being looked through
        self.missing: list[str] = []
        self.looking = None                 # the job that looks through the folders
        self._again = self._anew = False    # look once more after this time; and try what could not be read
        self._left_out, self._left_out_at = '', 0.0     # what is still to be said beside the Player's answer
        ctx.bus.message.connect(self._heard)
        self._gone = ''                     # what is said of a chosen file that is not there any more
        self._asked = 0
        self._closed = False
        self._looked_at = 0.0
        self._fresh: list[logic.Video] = []
        self._read_count = self._to_read = 0
        self.opened: work.Opened | None = None
        self.editing = ''                   # the key of the video whose form is open
        self._group: list[logic.Video] = []     # the videos of a form for several,
        self._before: dict[str, dict] = {}      # and the edits they had when it was opened
        self._go_on = None                  # (key, box, way): where Ctrl+Down leads, once that file has been read
        self._covers_asked: dict[str, int] = {}         # per video: only the newest picture counts
        self.outcomes: dict[str, work.Outcome] = {}
        self.saving: Saving | None = None
        self._wanted_file = ''              # a file that was handed over: chosen as soon as it is listed
        self.told = _Told(QCoreApplication.instance())      # not the page's: a thread may still send when the page is gone
        self.told.found.connect(self._found)
        self.told.read.connect(self._read)
        self.told.moved.connect(self._moved)
        self.background = Background()
        self.disk = Background()            # questions to the disk: a drive that sleeps must not hold up the window
        self.pictures = Pictures(self.background)
        self.names = Names(self)
        self._build()
        self._gather = QTimer(self)
        self._gather.setSingleShot(True)
        self._gather.setInterval(GATHER_MS)
        self._gather.timeout.connect(self._take_in)
        self._typing = QTimer(self)
        self._typing.setSingleShot(True)
        self._typing.setInterval(150)
        self._typing.timeout.connect(self._search)
        QGuiApplication.instance().applicationStateChanged.connect(self._came_to_front)
        self._refresh()
        self._show()

    # ----- the parts -----
    def _build(self):
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self.list = table.List(self.pictures)
        self.edits, self.failed = self.list.model().edits, self.list.model().failed     # what is typed and not saved; what could not be
        self.notes = Notes(lambda: self.list.model().videos, self.edits, lambda: self.looking is None and bool(self._looked_at), self)
        self.notes.brought.connect(self._brought_back)
        self.notes.left_behind.connect(lambda count: self.ctx.bus.message.emit(texts.LEFT_BEHIND.format(count=count)))
        column.addWidget(self._tools())
        column.addWidget(self.notes)
        column.addWidget(self._missing_line())
        column.addWidget(self._drop_area(), 1)
        column.addWidget(self._middle(), 1)
        add_shortcut(self, 'Ctrl+F', self.search.setFocus, self.search, texts.SEARCH_NAME)
        add_shortcut(self, 'F5', self.look_again, self.again, texts.LOOK_AGAIN)
        add_shortcut(self, EDIT_KEY, self.edit, what=texts.EDIT)
        add_undo_keys(self, self.undo, self.redo)
        add_select_all_key(self, self.list)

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
        self.which = _Which(self._search)
        self.count = label('', 'dim')
        self.add_key = button(texts.ADD_FOLDER, self.choose_folder)
        self.folders = MenuButton(texts.FOLDERS, None, texts.FOLDERS_TIP, align='right')
        self.folders.menu.aboutToShow.connect(self._fill_folders)
        self.again = button(texts.LOOK_AGAIN, self.look_again, tip=texts.LOOK_AGAIN_TIP)
        self.more = MenuButton(texts.MORE, None, texts.MORE_TIP, align='right')
        self.more.menu.aboutToShow.connect(self._fill_more)
        line.addWidget(self.search, 1)
        line.addWidget(self.which)
        line.addSpacing(8)
        line.addWidget(self.count)
        line.addStretch(1)
        for part in (self.add_key, self.folders, self.again, self.more):
            line.addWidget(part)
        return self.tools

    def _missing_line(self) -> QWidget:
        self.missing_box = QWidget()
        line = QHBoxLayout(self.missing_box)
        line.setContentsMargins(theme.SIDE, 0, theme.SIDE, 10)
        self.missing_words = Sign(None)
        line.addWidget(self.missing_words, 1)
        return self.missing_box

    def _drop_area(self) -> QWidget:
        self.empty = EmptyPage(texts.DROP_HERE, texts.DESCRIPTION, [(texts.CHOOSE_FOLDER, self.choose_folder)])
        return self.empty

    def _middle(self) -> QWidget:
        self.middle = QWidget()
        line = QHBoxLayout(self.middle)
        line.setContentsMargins(theme.SIDE, 0, 0, 0)
        line.setSpacing(0)
        self.hint = EmptyHint(self.list, texts.LOOKING)
        self.list.chosen.connect(self._show)
        self.list.opened.connect(self.play)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        self.list.verticalScrollBar().valueChanged.connect(lambda _value: self._let_go_of_pictures())
        listed = QVBoxLayout()
        listed.setContentsMargins(0, 0, 0, theme.SIDE - 4)
        listed.addWidget(self.list)
        line.addLayout(listed, 1)
        self.panel = Panel(self.ctx.bus)
        self.panel.cancel.clicked.connect(self.stop_editing)
        look, form = self.panel.look, self.panel.form
        look.play.connect(self.play)
        look.edit.connect(self.edit)
        look.convert.connect(lambda: self._send('convert'))
        look.show_file.connect(self._show_chosen)
        look.put_back.connect(self.put_back)
        look.original.connect(self.use_original)
        form.changed.connect(self._typed)
        form.copy.connect(lambda: self.save(work.COPY))
        form.original.connect(lambda: self.save(work.ORIGINAL))
        form.undo.connect(self.undo)
        form.redo.connect(self.redo)
        form.step.connect(self._step)
        form.picked.connect(self._pick_cover)
        form.keep_folders.setChecked(self.setting('keep_folders') is True)
        form.folders.connect(lambda on: self.remember('keep_folders', on))
        self.panel.working.stop.connect(self.stop)
        line.addWidget(self.panel)
        return self.middle

    # ----- what is remembered -----
    def setting(self, name: str):
        return self.ctx.settings.section('library', logic.DEFAULTS).get(name)

    def remember(self, name: str, value):
        self.ctx.settings.update_section('library', **{name: value})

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
        """Folders are added to the list; a single video too, and it is chosen. The disk is asked beside the window; when it takes
        its time, the answer comes later and a refusal is said in the bottom bar."""
        paths, answer = [str(path) for path in paths], queue.SimpleQueue()
        self._asked += 1
        key = 'added', self._asked, len(paths)

        def ask(_cancel):
            answer.put(found := logic.usable(paths))
            return found
        self.disk.ask(key, ask, self._added)
        try:
            found = answer.get(timeout=PATIENCE)
        except queue.Empty:
            return None
        self.disk.forget(key)
        return self._add(found, len(paths))

    def _added(self, key, found):
        note = str(found) if isinstance(found, Exception) else self._add(found, key[2])
        if note:
            self.ctx.bus.message.emit(note)

    def _add(self, found, count: int) -> str | None:
        if not found:
            return intake_note(0, 0, count)
        self.places, fresh = logic.with_places(self.places, [path for path, _folder in found])
        self._wanted_file = next((logic.key_of(path) for path, folder in found if not folder), '')
        if fresh:
            self._remember()
        if self._wanted_file in self.list.model().videos:
            self._choose_wanted()
        if fresh or not self._looked_at:
            self.look()
        self._refresh()
        return None

    def forget_folder(self, place: str):
        """Off the list; nothing happens to the folder. Edits that are not saved would go with it: that is asked."""
        rest = [other for other in self.places if other != place]
        stay = logic.Inside(rest)
        lost = [key for key in self.edits.all if (video := self.list.model().videos.get(key)) is None or video.path not in stay]
        if lost and not confirm(self, texts.UNSAVED_TITLE, texts.REMOVE_QUESTION.format(count=len(lost), name=Path(place).name or place),
                                yes=texts.REMOVE_YES):
            return
        self.places = rest
        self.missing = [other for other in self.missing if other != place]
        self._remember()
        model, places = self.list.model(), logic.Inside(self.places)
        model.videos = {key: video for key, video in model.videos.items() if video.path in places}
        self._forget_unlisted()
        with self._rows_moving():
            self.list.arrange()
        self._refresh()
        self.look()

    def _remember(self):
        self.remember('places', self.places)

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
    def look_again(self):
        """Asked for by hand: files that could not be read are tried once more."""
        self.look(anew=True)

    def look(self, *, anew: bool = False):
        """Find the videos, then read the ones that are new or changed. Once more when it was asked for meanwhile."""
        if self.looking is not None:
            self._again, self._anew = True, self._anew or anew
            self.looking.token.cancel()
            return
        if not self.places:
            self._looked_at = 0.0
            self._refresh()
            return
        self._looked_at = time.monotonic()
        places, first = list(self.places), not self.list.model().videos
        known, copies_known = self._what_is_known()
        self._read_count = self._to_read = 0
        self.touched.clear()
        told, store, made = self.told, self.known, self.copies

        def work_through(job):
            before = known or (store.load() if first else {})
            videos, missing = logic.look(places, before, job.token, again=anew)
            job.token.check()
            if first:                       # the list is there at once, also when the copies' drive takes its time to answer
                told.found.emit(videos, missing, False)
                videos = [replace(video) for video in videos]
            try:
                copies.link(videos, made.load(), copies_known or before)
            except OSError:                 # what the lines meant before stays; nothing is taken for "no copy"
                for video in videos:
                    video.copy_away = video.copy is None and not video.away
            job.token.check()
            told.found.emit(videos, missing, True)
            newest = {video.key: video for video in videos}

            def one(video):
                newest[video.key] = video
                told.read.emit(video)
            try:
                logic.read_all([video for video in videos if logic.to_read(video)], one, job.token)
            finally:
                store.save(newest.values())
        self.looking = self.ctx.jobs.submit(texts.JOB_LOOK, texts.TITLE, work_through, on_done=lambda _result: self._looked(),
                                            ask_before_close=False)
        self._refresh()

    def _what_is_known(self) -> tuple[dict, dict]:
        """The lines and the copies they have, for another thread. Without those that are only there for their edits."""
        lines = {key: replace(video) for key, video in self.list.model().videos.items() if not video.kept}
        return lines, {logic.key_of(video.copy.path): video.copy for video in lines.values() if video.copy is not None}

    def _look_quietly(self):
        """See beside the window whether anything changed; only then the list is looked through, which is a line in Activity."""
        if self.looking is not None or self.saving is not None or not self.places:
            return
        self._looked_at = time.monotonic()
        places, missing, (known, copies_known), made = list(self.places), list(self.missing), self._what_is_known(), self.copies
        self.disk.ask(('differs',), lambda cancel: logic.differs(
            places, known, missing, cancel, lambda videos: copies.link(videos, made.load(), copies_known)), self._have_compared)

    def _have_compared(self, _key, differs):
        if differs is True and self.looking is None and self.saving is None:
            self.look()

    def _came_to_front(self, state):
        if state == Qt.ApplicationState.ApplicationActive and self.isVisible() and self._looked_at \
                and time.monotonic() - self._looked_at >= LOOK_IN_FRONT:
            self._look_quietly()

    def _found(self, videos, missing, whole: bool):
        model, places = self.list.model(), logic.Inside(self.places)
        listed = {video.key: video for video in videos if video.path in places}
        for key in self.edits.all.keys() - listed.keys():       # gone, but what was typed for it is not lost without a word
            if (video := model.videos.get(key)) is not None and video.path in places:
                listed[key] = replace(video, kept=True) if video.now is not video else replace(video, away=True, gone=True, kept=True)
        for key in self.touched:                                # what the page did since is newer than what was found
            if key in model.videos and model.videos[key].path in places:
                listed[key] = model.videos[key]
            else:
                listed.pop(key, None)
        model.videos = listed
        self.missing = [place for place in missing if place in self.places]
        self._to_read = sum(map(logic.to_read, videos))
        self._forget_unlisted()
        with self._rows_moving():
            self.list.arrange()
        if whole:
            self.notes.take(final=False)
        self._choose_wanted()
        self._refresh()

    def _brought_back(self, back: dict, about: dict, changed: set):
        """Edits a crash cut off. ``changed``: their files say something else by now; they are marked, and saving asks for a look first."""
        self.edits.about.update(about)
        self.take_edits(back, choose=True)
        if changed:
            self.failed.update(changed)
            for key in changed:
                self.outcomes[key] = work.Outcome(work.COPY, problem=work.OtherFile(texts.OTHER_FILE.format(
                    name=self.list.model().videos[key].now.path.name)))
            self._edits_changed()
            self._show_anew()

    def _forget_unlisted(self):
        """Nothing is remembered of videos that are not in the list any more."""
        listed = self.list.model().videos.keys()
        if gone := self.edits.all.keys() - listed:
            self.edits.forget(gone)
            self.notes.changed()
        self.failed.intersection_update(listed)         # (in place: the list has the same set)

    def _choose_wanted(self):
        """The file that was handed over, or the first one when nothing is chosen."""
        model = self.list.model()
        if self._wanted_file in model.videos:
            if not any(video.key == self._wanted_file for video in model.shown):
                self.search.clear()
                self.which.choose('')
            self.list.choose(self._wanted_file)
            self._wanted_file = ''
        elif not self.list.videos() and model.shown and not self.search.text() and not self._gone:
            self.list.selectRow(0)

    def _read(self, video):
        self._read_count += 1
        self._fresh.append(video)
        if not self._gather.isActive():
            self._gather.start()

    def _take_in(self):
        """What was read since the last time, into the list. A long list takes longer to sort: then it is done less often."""
        began = time.perf_counter()
        fresh, self._fresh = [video for video in self._fresh if video.key not in self.touched], []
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
        self._again = self._again or bool(self.touched)
        if not self._again and not failed:
            self.notes.take(final=True)
        if self._again:
            anew, self._again, self._anew = self._anew, False, False
            self.look(anew=anew)
        elif failed:
            self._looked_at = 0.0
        self._refresh()

    # ----- searching -----
    def _search(self):
        self._typing.stop()
        with self._rows_moving():
            self.list.model().wanted, self.list.model().only = self.search.text(), self.which.value
            self.list.arrange(anew=True)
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
        if videos and self._gone and not (len(videos) == 1 and self._gone == texts.GONE.format(name=videos[0].path.name)):
            self._gone = ''
        if len(videos) != 1:
            self.background.keep_only(lambda key: key[0] != 'open')
            self.opened = None
            if videos:
                self._show_several(videos)
            else:
                self.panel.nothing(self._gone or (texts.CHOOSE_ONE if self.list.model().shown else ''))
            return
        video = videos[0]
        if self._go_on is not None and self._go_on[0] != video.key:
            self._go_on = None
        if self.saving is not None and self.saving.holds(video.key):
            self._show_saving(video)
        elif video.away:
            self.opened = None
            self.panel.trouble(video, texts.GONE.format(name=video.path.name) if video.gone else texts.AWAY_TIP)
        elif self.opened is not None and self._is_open(video):
            self._tell()
        else:
            self._open(video)

    @staticmethod
    def _several_words(videos) -> str:
        return texts.SEVERAL.format(count=len(videos), size=words.size(sum(video.now.size for video in videos)))

    def _show_several(self, videos):
        key, said, can = group(videos), self._several_words(videos), [video for video in videos if self.can_edit(video)]
        busy, outcome = self.saving is not None, self.outcomes.get(key)
        told = outcome is not None and outcome.several is not None and (outcome.several.done or outcome.several.same)
        if busy and self.saving.key == key:
            self._show_saving()
        elif can and (self.editing == key or not told and any(video.key in self.edits for video in can)):
            if self.panel.parts.currentWidget() is not self.panel.form or self.panel.shown_key != key:
                self.editing, self._group = key, can
                self._before = {video.key: self.edits.of(video.key) for video in can}
                self.panel.edit_several(said, [self.list.model().seen(video) for video in can], len(videos) - len(can))
                self.panel.shown_key = key
                self._say_problem(outcome)
            self._set_keys()
        else:
            self.panel.shown_key = key
            self.panel.several(said, outcome, self._can('player') and not all(video.away for video in videos), bool(can), busy)

    def _to_save(self) -> list[logic.Video]:
        """Of the videos in the form for several: all of them when something was typed there, else those with edits."""
        if self.panel.form.draft():
            return self._group
        return [video for video in self._group if video.key in self.edits]

    def _set_keys(self):
        form = self.panel.form
        if form.is_several:
            form.set_keys(self.saving is not None, len(self._to_save()), any(video.now is not video for video in self._group))
        else:
            form.set_keys(self.saving is not None)

    def _show_saving(self, video=None):
        """How far saving is, for the file it is about or for all of them."""
        saving = self.saving
        stopping = saving.job.token.cancelled
        if saving.several is None:
            if video is not None:
                self.panel.head(video.now)
            self.panel.work(saving.kind, saving.share, stopping)
        else:
            at = texts.SEVERAL_AT.format(number=saving.at[0], count=saving.several.count, name=saving.at[1])
            self.panel.work_several(saving.words, saving.kind, at, saving.share, stopping)

    def _is_open(self, video) -> bool:
        opened, now = self.opened, video.now
        return opened.key == video.key and opened.path == now.path and (not now.ready or (now.size, now.changed) == (
            opened.video.size, opened.video.changed))

    def _open(self, video):
        path = video.now.path
        key = 'open', video.key, video.now.changed, str(path)
        self.background.keep_only(lambda other: other[0] != 'open' or other == key)
        self.opened = None
        self.panel.reading(video)
        root, guard = safety.output_folder(), self.ctx.guard

        def read(cancel):
            logic.check_there(path)
            fresh = logic.read_video(path, cancel)
            if fresh.problem:
                raise MultitoolError(fresh.problem)
            return work.open_video(fresh, guard(root), lambda cover: fitted(cover, COVER_SIDE * 2), cancel)
        self.background.ask(key, read, self._have_opened)

    @moves.gliding(lambda self: [(self.panel, ())])
    def _have_opened(self, key, result):
        video = self.chosen()
        if video is None or video.key != key[1] or str(video.now.path) != key[3] or video.away:
            return
        if isinstance(result, Exception):
            self.panel.trouble(video, str(result))
            self._go_on = None
            if isinstance(result, logic.Gone) and self._gone != str(result):        # (once: the list then knows it too)
                self._gone = str(result)
                self.look()
            return
        result.key = video.key
        self.opened = result
        now = video.now
        if (result.video.size, result.video.changed) != (now.size, now.changed) or not now.ready:
            self.list.model().replace_many([logic.renewed(video, result.video)])
        self._tell()
        self._went_on()

    def _tell(self):
        """The opened file: its form while it is edited, else what is in it."""
        key = self.opened.key
        busy, video = self.saving is not None, self.list.model().videos.get(key)
        copy = video is not None and video.now is not video
        if self.editing == key or key in self.edits:
            self.editing = key
            if self.panel.parts.currentWidget() is not self.panel.form or self.panel.shown_key != key:
                self.panel.edit(self.opened, self.edits.of(key), copy)
                self.panel.shown_key = key
                self._say_problem(self.outcomes.get(key))
            self._set_keys()
            return
        self.panel.shown_key = key
        meant = 'copy' if copy else 'original' if video is not None and video.as_it_was and video.copy is not None else ''
        self.panel.tell(self.opened, self.outcomes.get(key), self._can('convert'), busy, self._can('player'), meant,
                        self._folder_words(self.opened.path.parent))

    @staticmethod
    def _folder_words(folder: Path) -> str:
        """"Library", or "Library/Coast/Season 1": from the page's folder on."""
        top = safety.output_folder()
        return folder.relative_to(top).as_posix() if folder.is_relative_to(top) else folder.name

    def use_original(self, on: bool):
        """Which of the two this line means from now on: the original, or its edited copy again. Until the app is closed."""
        video = self.chosen()
        if video is None or self.saving is not None:
            return
        self.touched.add(video.key)
        self.edits.forget([video.key])                      # (undo would put words for the one file into the other)
        self.outcomes.pop(video.key, None)
        self.list.model().replace_many([replace(video, as_it_was=on)])
        self.opened = None
        self._show()

    def _say_problem(self, outcome):
        """Why saving what stands in the form did not work."""
        if outcome is not None and outcome.stopped:
            self.panel.form.say(texts.STOPPED[outcome.kind], 'info', 'text')
        elif outcome is not None and outcome.several is not None and outcome.several.failed:
            result = outcome.several
            said = [texts.SEVERAL_FAILED.format(name=name, reason=why) for name, why in result.failed[:2]]
            if len(result.failed) > 2:
                said.append(texts.MORE_TRACKS.format(count=len(result.failed) - 2))
            self.panel.form.say('\n'.join([f'{texts.SEVERAL_SOME[outcome.kind].format(done=len(result.done), count=result.count)}.', *said]))
        elif outcome is not None and outcome.problem is not None:
            told = isinstance(outcome.problem, Unproven)        # it says itself that the original was left alone
            self.panel.form.say(str(outcome.problem) if told else f'{texts.FAILED[outcome.kind]}. {outcome.problem}')

    def _can(self, target: str) -> bool:
        return any(spec.id == target for spec in self.ctx.bus.tools) and self.ctx.bus.offers(target)

    # ----- playing -----
    def play(self):
        """The chosen videos, in the Player. Without that page a double-click edits."""
        videos = self.list.videos()
        if not self._can('player'):
            self.edit()
        elif videos:
            paths = [video.now.path for video in videos]
            self.disk.ask(('play', group(videos)), lambda _cancel: logic.sorted_out(paths), self._play)

    def _play(self, _key, found):
        if isinstance(found, Exception):
            self.ctx.bus.message.emit(str(found))
            return
        there, gone, away = found
        refusal = self.ctx.bus.send('player', there, play=True) if there else None
        said = []
        if gone:
            said.append(texts.GONE.format(name=gone[0].name) if len(gone) == 1 and not there and not away else
                        texts.GONE_CHOSEN.format(count=len(gone)))
        if away:
            said.append(texts.AWAY_TIP if len(away) == 1 and not there and not gone else texts.AWAY_CHOSEN.format(count=len(away)))
        self._left_out = ' '.join(said) if there and not refusal else ''        # the Player says in a moment what it took
        self._left_out_at = time.monotonic()
        if refusal or said:
            self.ctx.bus.message.emit(' '.join(filter(None, (refusal, *said))))
        if gone or away:
            if gone and not there:
                self._gone = said[0]
            self._look_quietly()

    def _heard(self, sentence: str):
        """The Player's first words take the place of what was said here, so they are said together."""
        lost = self._left_out
        if lost and sentence != lost:
            self._left_out = ''
            if time.monotonic() - self._left_out_at < ANSWERS_IN:
                QTimer.singleShot(0, self, lambda: self.ctx.bus.message.emit(f'{sentence} {lost}'))     # after everybody has heard it

    # ----- editing -----
    @staticmethod
    def can_edit(video) -> bool:
        return video.ready and not video.away and not video.problem

    def edit(self):
        videos, video = self.list.videos(), self.chosen()
        if len(videos) > 1:
            self._edit_several(videos)
            return
        if self.opened is None or video is None or not self.opened.holds or self.saving is not None or self.opened.key != video.key:
            return
        self.editing = video.key
        self.outcomes.pop(video.key, None)
        with moves.change(self.panel, duration=motion.QUICK):
            self._tell()
        self._into_the_form()

    def _edit_several(self, videos):
        if self.saving is not None or not any(self.can_edit(video) for video in videos):
            return
        self.editing = group(videos)
        self.outcomes.pop(self.editing, None)
        with moves.change(self.panel, duration=motion.QUICK):
            self._show_several(videos)
        self._into_the_form()

    def _into_the_form(self, name: str = ''):
        boxes = self.panel.form.boxes
        box = boxes.get(name) or next((box for box in boxes.values() if box.isEnabled()), None)
        if box is not None:
            box.setFocus(Qt.FocusReason.OtherFocusReason)
            if name:
                box.selectAll()

    def _step(self, way: int, name: str):
        """Ctrl+Down in a box: the same box of the next video that has one."""
        video, shown = self.chosen(), self.list.model().shown
        if video is None or self.saving is not None:
            return
        row = next((number for number, other in enumerate(shown) if other.key == video.key), None)
        while row is not None and 0 <= (row := row + way) < len(shown):
            if self.can_edit(shown[row]):
                self._go_on = shown[row].key, name, way
                self.list.choose(shown[row].key)
                self._went_on()
                return

    def _went_on(self):
        if self._go_on is None or self.opened is None or self.opened.key != self._go_on[0]:
            return                                              # it is still being read
        (_key, name, way), self._go_on = self._go_on, None
        if name in self.opened.holds:
            self.edit()
            self._into_the_form(name)
        else:
            self._step(way, name)

    def stop_editing(self):
        """Cancel: the edits of what is chosen go. Undo brings them back."""
        keys = [video.key for video in self.list.videos() if video.key in self.edits]
        self.outcomes.pop(self.editing, None)
        self.editing = ''
        self.drop_edits(keys)
        self.list.setFocus(Qt.FocusReason.OtherFocusReason)

    def drop_edits(self, keys):
        self.failed.difference_update(keys)
        self.edits.settle()
        self.edits.change({key: {} for key in keys})
        self._edits_changed()
        kept = [key for key in keys if (video := self.list.model().videos.get(key)) is not None and video.kept]
        if kept:                                                # they were only in the list for their edits
            self.list.model().videos = {key: video for key, video in self.list.model().videos.items() if key not in kept}
            self._forget_unlisted()
            self.list.arrange()
            self._refresh()
        self._show_anew()

    def _typed(self, name: str):
        self.outcomes.pop(self.editing, None)
        form = self.panel.form
        if form.is_several:
            typed, new = form.draft(), {}
            for video in self._group:
                new[video.key] = normal(video.now, {**self._before[video.key], **typed})
        else:
            new = {self.editing: form.draft()}
        self.failed.difference_update(new)
        self.edits.change(new, joins=None if name == 'cover' else (self.editing, name))
        if not form.is_several and self.opened is not None and self.opened.key == self.editing and self.editing in self.edits:
            self.edits.about.setdefault(self.editing, (self.opened.video.size, self.opened.video.changed))
        self._edits_changed()
        self._set_keys()

    def _edits_changed(self):
        self.edits.belong_to(self.list.model().videos)
        self.list.model().redraw()
        self.notes.changed()

    def _show_anew(self):
        """The panel again, though the same videos are chosen."""
        self.panel.shown_key = ''
        self._show()

    def take_edits(self, new: dict[str, dict], choose: bool = False):
        """Edits that were not typed in the form (names, numbers, after a crash), as one step of Undo."""
        self.edits.settle()
        if not self.edits.change(new):
            return
        self.edits.settle()
        self.failed.difference_update(new)
        for key in [key for key in self.outcomes if not new.keys().isdisjoint(key.split('\0'))]:
            del self.outcomes[key]
        self._edits_changed()
        if choose:
            self.list.choose_all(new.keys() & self.edits.all.keys())
        self._show_anew()

    def undo(self):
        self._go_back(self.edits.undo)

    def redo(self):
        self._go_back(self.edits.redo)

    def _go_back(self, step):
        """One step of the edits back or forth. What changed is chosen, so that it is seen."""
        if self.saving is not None or (changed := step()) is None:
            return
        inside = QApplication.focusWidget()
        name = next((name for name, box in self.panel.form.boxes.items() if box is inside), '')
        self.failed.difference_update(changed)
        self._edits_changed()
        if changed.isdisjoint(video.key for video in self.list.videos()):
            self.list.choose_all(changed)
        self._show_anew()
        if name and self.panel.parts.currentWidget() is self.panel.form:
            box = self.panel.form.boxes[name]
            box.setFocus(Qt.FocusReason.OtherFocusReason)
            box.end(False)

    # ----- a picture for the cover -----
    def _pick_cover(self, source):
        """Read beside the window: a photo of a phone takes a moment."""
        number = self._covers_asked[self.editing] = self._covers_asked.get(self.editing, 0) + 1
        self.panel.form.reading_cover()
        self.disk.ask(('cover', self.editing, number), lambda _cancel: pasted.cover(source), self._have_cover)

    def _have_cover(self, key, result):
        if key[2] != self._covers_asked.get(key[1]):
            return
        here = self.editing == key[1] and self.panel.shown_key == key[1] and self.panel.parts.currentWidget() is self.panel.form
        if isinstance(result, Exception):
            if here:
                self.panel.form.no_cover(str(result))
        elif here:
            self.panel.form.set_cover(result)
        elif key[1] in self.list.model().videos:                # another video is looked at meanwhile
            self.take_edits({key[1]: {**self.edits.of(key[1]), 'cover': result}})

    # ----- sending and showing -----
    def _show_chosen(self):
        if (video := self.chosen()) is not None:
            show_file(video.now.path, self)

    def confirm(self, title: str, question: str, **keys) -> bool:
        return confirm(self, title, question, **keys)

    def ask(self, title: str, question: str, answers) -> str:
        return ask(self, title, question, answers)

    def _fill_more(self):
        menu = self.more.menu
        menu.clear()
        self.names.fill(menu, many=True)
        menu.addSeparator()
        count = len(self.edits.all)
        menu.addAction(texts.SAVE_ALL.format(count=count) if count else texts.SAVE_ALL_NONE, self.save_all).setEnabled(
            bool(count) and self.saving is None)
        for words_, can, slot in ((page_texts.UNDO, self.edits.can_undo, self.undo), (page_texts.REDO, self.edits.can_redo, self.redo)):
            menu.addAction(words_, slot).setEnabled(can and self.saving is None)
        menu.addSeparator()
        menu.addAction(texts.SAVE_LIST, self.names.save_list).setEnabled(bool(self.list.model().shown))

    def _menu(self, spot):
        videos = self.list.videos()
        if not videos or not self.list.indexAt(spot).isValid():
            return None
        menu = QMenu(self)
        menu.aboutToHide.connect(menu.deleteLater)
        opened = self.opened if len(videos) == 1 and self.opened is not None and self.opened.key == videos[0].key else None
        if self._can('player'):
            menu.addAction(texts.PLAY, self.play).setEnabled(any(not video.away for video in videos))
        can = opened is not None and bool(opened.holds) if len(videos) == 1 else any(map(self.can_edit, videos))
        menu.addAction(texts.EDIT_MENU, self.edit).setEnabled(can and self.saving is None)
        if edited := [video.key for video in videos if video.key in self.edits]:
            menu.addAction(texts.DROP_EDITS, lambda: self.drop_edits(edited))
        if len(videos) == 1:
            menu.addAction(texts.SHOW_FILE, self._show_chosen).setEnabled(not videos[0].away)
        sendto.add_send_menu(menu, self.ctx.bus, 'library', self._send, enabled=any(not video.away for video in videos))
        menu.addSeparator()
        self.names.fill(menu, many=False)
        if opened is not None and opened.change is not None:
            menu.addSeparator()
            menu.addAction(texts.PUT_BACK_MENU, self.put_back).setEnabled(self.saving is None)
        menu.popup(self.list.viewport().mapToGlobal(spot))
        return menu

    # ----- the page as a whole -----
    def _gliding(self) -> list:
        """Where a change is seen as a movement: the line of tools, or the whole page when its parts come or go."""
        filled = bool(self.places)
        stays = self.empty.isHidden() is filled and self.missing_box.isHidden() is not (filled and bool(self.missing)) \
            and self.notes.isHidden() is not (filled and self.notes.offers)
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
        self.count.setText('' if not videos else texts.COUNT_OF.format(found=len(shown), count=len(videos)) if wanted or self.which.value else
                           texts.COUNT.format(count=len(videos), size=words.size(sum(video.size for video in videos.values()))))
        self.hint.setText(texts.NOTHING_FOUND.format(words=wanted) if videos and wanted else
                          texts.NONE_OF_THESE[self.which.value] if videos and self.which.value else
                          texts.LOOKING if self.looking is not None or not self._looked_at else texts.NO_VIDEOS)
        self.notes.setVisible(filled and self.notes.offers)
        self.missing_box.setVisible(filled and bool(self.missing))
        if self.missing:
            self._say_missing(videos)
        self.again.setEnabled(self.looking is None)
        self._tell_line()

    def _say_missing(self, videos):
        """Folders whose drive may come back, and single files that are gone from a folder that is there."""
        gone = [place for place in self.missing if (video := videos.get(logic.key_of(place))) is not None and video.gone]
        away, said = [place for place in self.missing if place not in set(gone)], []
        for places, one, more in ((away, texts.MISSING_ONE, texts.MISSING_MORE), (gone, texts.GONE_ONE, texts.GONE_MORE)):
            names = [Path(place).name or place for place in places]
            if names:
                said.append(one.format(name=names[0]) if len(names) == 1 else
                            more.format(count=len(names), names=', '.join(names[:3]) + ('…' if len(names) > 3 else '')))
        self.missing_words.say(' '.join(said), 'warning', 'warning')
        self.missing_words.setToolTip('\n'.join([texts.MISSING_TIP] * bool(away) + [texts.GONE_TIP] * bool(gone)))

    def _tell_line(self):
        """The page's line in the bottom bar; what is being saved goes first."""
        if self.saving is None:
            reading = self.looking is not None and self._to_read
            self.ctx.bus.status.emit('library', texts.LINE_READING.format(done=min(self._read_count, self._to_read), count=self._to_read)
                                     if reading else '')

    def shown(self):
        if self.places and not self._looked_at:
            self.look()
        elif self.places and time.monotonic() - self._looked_at > LOOK_AFTER:
            self._look_quietly()

    def has_unsaved(self) -> bool:
        return bool(self.edits)

    def can_close(self) -> bool:
        return not self.edits or confirm(self, texts.CLOSE_TITLE, texts.CLOSE_QUESTION.format(count=len(self.edits.all)),
                                         yes=texts.CLOSE_YES, no=texts.CLOSE_NO)

    def shutdown(self):
        self._closed = True
        if self.looking is not None:
            self.looking.token.cancel()
        self._gather.stop()
        self._typing.stop()
        self.notes.end()
        self.background.close()
        self.disk.close()
        self.panel.release()
