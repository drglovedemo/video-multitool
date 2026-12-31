"""The Player page: the picture beside the queue, and under both the strip of the whole video and the line of controls."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QAbstractItemView, QApplication, QFileDialog, QFrame, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from core import fullscreen, media, motion, moves, playlist, theme, words
from core.emptypage import EmptyPage
from core.folders import in_order
from core.shortlabel import ShortLabel
from core.volume import Volume
from core.widgets import add_select_all_key, button, label, page

from . import fileinfo, incoming, keys, texts
from .equalizer_panel import EqualizerPanel
from .parts import Clock, Keys, Screen, SeekStrip, Speed, Tracks
from .queue_list import QueuePanel
from .session import Session
from .windows import BigView, SmallWindow

SIDE_WIDTH = 320                # px: the queue or the equalizer


class PlayerPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        self.session = Session(ctx, self)
        self.player = self.session.player
        self.big: BigView | None = None
        self.flight = fullscreen.Flight()       # between the picture on the page and the full screen
        self.small: SmallWindow | None = None
        self.stack = QStackedWidget()
        self.stack.addWidget(self._empty())
        self.stack.addWidget(self._work())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.stack)
        made = keys.add(self, self.session, keys_of=keys.PAGE, full=self.toggle_big, small=self.toggle_small,
                        equalizer=lambda: self.show_equalizer(self.side.currentIndex() == 0), remove=self.remove_chosen,
                        choose=self.choose_files, find=self.find, locate=self.locate, info=self.show_info,
                        shown_on={'play': self.keys.play, 'before': self.keys.before, 'next': self.keys.next, 'full': self.full_key,
                                  'small': self.small_key, 'equalizer': self.equalizer_key, 'speaker': self.volume.speaker,
                                  'locate': self.queue.locate})
        add_select_all_key(self, self.queue.list)
        self._info_key = made[fileinfo.KEYS]
        QApplication.instance().focusChanged.connect(self._focus_moved)
        self.session.changed.connect(self._refresh)
        self.session.entry_changed.connect(lambda entry: self._refresh() if entry is self.session.current else None)
        self.session.queue_changed.connect(self._refresh)
        self.session.copied.connect(self._copied)
        self.session.informed.connect(self._informed)
        self._refresh()

    # ----- the parts of the page -----
    def _empty(self) -> QWidget:
        keys = [(texts.CHOOSE_FILES, self.choose_files), (texts.CHOOSE_FOLDER, self.choose_folder), (texts.BRING_BACK, lambda: self.session.undo())]
        empty = EmptyPage(texts.DROP_HERE, texts.DESCRIPTION, keys)
        self.choose, _folder, self.bring_back = empty.buttons
        return empty

    def _work(self) -> QWidget:
        outer = QWidget()
        layout = QVBoxLayout(outer)
        layout.setContentsMargins(0, 0, 0, 12)
        layout.setSpacing(0)
        top = QHBoxLayout()
        top.setContentsMargins(theme.SIDE, 12, theme.SIDE, 12)
        top.setSpacing(theme.SIDE)
        left = QVBoxLayout()
        left.setSpacing(8)
        left.addWidget(self._name_line())
        self.place = QStackedWidget()
        self.picture = Screen(self.session)
        self.picture.double_clicked.connect(self.toggle_big)
        self.elsewhere = label(texts.IN_SMALL_WINDOW, 'dim', wrap=True)
        self.elsewhere.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.place.addWidget(self.picture)
        self.place.addWidget(self.elsewhere)
        left.addWidget(self.place, 1)
        left.addWidget(self._problem())
        top.addLayout(left, 1)
        self.side = QStackedWidget()
        self.side.setFixedWidth(SIDE_WIDTH)
        self.queue = QueuePanel(self.session, self.choose_files, self.choose_folder)
        self.equalizer = EqualizerPanel(self.session, lambda: self.show_equalizer(False))
        self.side.addWidget(self.queue)
        self.side.addWidget(self.equalizer)
        top.addWidget(self.side)
        layout.addLayout(top, 1)
        self.strip = SeekStrip(self.session, frames=True)
        layout.addWidget(self.strip)
        layout.addSpacing(10)
        layout.addLayout(self._controls())
        return outer

    def _name_line(self) -> QWidget:
        self.head = QWidget()
        line = QHBoxLayout(self.head)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(4)
        self.name, self.facts = ShortLabel('name'), label('', 'data')
        self.from_start = button(texts.FROM_START, self.session.from_start)
        self.small_key = button(texts.SMALL_WINDOW, self.toggle_small, tip=texts.SMALL_TIP)
        self.full_key = button(texts.FULL_SCREEN, self.toggle_big)
        line.addWidget(self.name)
        line.addSpacing(8)
        line.addWidget(self.facts)
        line.addStretch(1)
        line.addWidget(self.from_start)
        line.addWidget(self.small_key)
        line.addWidget(self.full_key)
        return self.head

    def _problem(self) -> QWidget:
        self.problem = QFrame()
        self.problem.setObjectName('Problem')
        line = QHBoxLayout(self.problem)
        line.setContentsMargins(14, 10, 14, 10)
        line.setSpacing(14)
        self.reason = label('', 'warning', wrap=True)
        self.convert = button(texts.TO_CONVERT, self.session.to_convert, 'line')
        line.addWidget(self.reason, 1)
        line.addWidget(self.convert)
        return self.problem

    def _controls(self) -> QHBoxLayout:
        line = QHBoxLayout()
        line.setContentsMargins(theme.SIDE, 0, theme.SIDE, 0)
        line.setSpacing(8)
        self.clock = Clock(self.session, large=True)
        self.keys, self.volume = Keys(self.session, main=True), Volume(self.session.listening)
        self.speed = Speed(self.session)
        self.sound, self.subtitles = Tracks(self.session, 'audio'), Tracks(self.session, 'subtitles')
        self.equalizer_key = button(texts.EQUALIZER, lambda: self.show_equalizer(self.side.currentIndex() == 0), 'line')
        self.equalizer_key.setCheckable(True)
        line.addWidget(self.keys)
        line.addSpacing(8)
        line.addWidget(self.clock)
        line.addStretch(1)
        for part in (self.volume, self.speed, self.sound, self.subtitles, self.equalizer_key):
            line.addWidget(part)
        return line

    # ----- files -----
    def choose_files(self):
        kinds = ' '.join(f'*{suffix}' for suffix in sorted({*media.suffixes_of(incoming.KINDS), *playlist.SUFFIXES}))
        chosen, _ = QFileDialog.getOpenFileNames(self, texts.CHOOSE_TITLE, '',
                                                 f'{texts.MEDIA_FILES} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.accept_files(in_order(chosen))

    def choose_folder(self):
        chosen = QFileDialog.getExistingDirectory(self, texts.CHOOSE_FOLDER_TITLE)
        if chosen:
            self.accept_files([chosen])

    def accept_files(self, paths) -> None:
        self.session.add(paths, rest=self.ctx.bus.rest)

    def play_files(self, paths) -> None:
        """Files opened with the app: the first one plays at once."""
        self.session.add(paths, play=True)

    def queue_files(self, paths) -> None:
        """Files handed in from outside that only join the queue: nothing that is open or plays gives way."""
        self.session.add(paths, quiet=True)

    def find(self):
        if len(self.session.queue):
            self.show_equalizer(False)
            self.queue.open_find()

    def locate(self):
        """To the playing file in the list."""
        self.show_equalizer(False)
        self.queue.go_to_playing()

    def show_info(self):
        """About the file chosen in the list, while that has the keyboard, else about the one that plays."""
        chosen = self.queue.list.chosen() if self.queue.list.hasFocus() else []
        entry = chosen[0] if chosen else self.session.current
        if entry is not None:
            self.session.inform(entry)

    def _focus_moved(self, _was, now):
        """A list outside the page (Activity) has the same key for its own details, and two for one key do nothing."""
        self._info_key.setEnabled(not isinstance(now, QAbstractItemView) or self.isAncestorOf(now))

    def _informed(self, entry, clip, why):
        fileinfo.show(self.big or self.window(), entry, clip, why)

    def other_keys(self) -> list[tuple[str, list[tuple[str, str]]]]:
        """For the list of all keys: those of windows that are not open now."""
        return [(texts.OTHER_WINDOWS, keys.elsewhere(self.session))]

    def _copied(self, picture):
        if picture is not None:
            QGuiApplication.clipboard().setImage(picture)
        sentence = texts.NOT_COPIED if picture is None else texts.COPIED
        self.ctx.bus.message.emit(sentence)
        self.session.said.emit(sentence)

    def remove_chosen(self):
        self.session.remove(self.queue.list.chosen())

    # ----- the other windows -----
    def toggle_big(self):
        if self.big is not None:
            self.big.close()
        elif self.session.current is not None:
            if self.small is not None:
                self.small.close()
            self.big = BigView(self.session)
            self.big.left.connect(self._big_left)
            self.big.dropped.connect(self.accept_files)
            self.big.leaving.connect(lambda: self.flight.back(self.player, self.big, self._picture_place(), quiet=(self.picture,)))
            screen, place = self.window().screen(), self._picture_place()
            self.big.setScreen(screen)
            starts = place.toAlignedRect() if place is not None and motion.enabled() and fullscreen.IS_MAC else None
            self.flight.picture(self.player, self.big, place, lambda: self.big.open_on(screen, starts), then=self.big.show_bar,
                                quiet=(self.big.screen_, self.picture))
            self._refresh()

    def _picture_place(self):
        """Where the video is on the screen, when it can be seen on this page."""
        place = self.picture.place()
        return fullscreen.on_screen(self.picture, place) if self.picture.isVisible() and not place.isEmpty() else None

    def _big_left(self):
        self.big.deleteLater()
        self.big = None
        self.window().activateWindow()
        self._refresh()

    def toggle_small(self):
        if self.small is not None:
            self.small.close()
        elif self.session.current is not None:
            self.small = SmallWindow(self.session, self.ctx.settings.section('player').get('small'))
            self.small.left.connect(self._small_left)
            self.small.dropped.connect(self.accept_files)
            self.small.back.connect(self._back_to_page)
            self.small.placed.connect(lambda place: self.ctx.settings.update_section('player', small=place))
            self.small.appear()
            self._refresh()

    def _small_left(self):
        self.small.deleteLater()
        self.small = None
        if not self.isVisible():                # nothing plays where nobody sees it
            self.session.pause()
            self.session.in_sight(False)
        self._refresh()

    def _back_to_page(self):
        window = self.window()
        self.ctx.bus.show_tool.emit('player')
        window.showNormal() if window.isMinimized() else window.show()
        window.raise_()
        window.activateWindow()
        if self.small is not None:
            self.small.close()

    # ----- the look of it all -----
    def show_equalizer(self, on: bool):
        moves.turn(self.side, 1 if on else 0)
        self.equalizer_key.setChecked(on)

    def _gliding(self) -> list:
        """Where a change is seen as a movement: over the video only when the parts around it change their size."""
        stays = (self.stack.currentIndex() == 1) is (len(self.session.queue) > 0) and self.problem.isHidden() is not bool(self.session.notice)
        return [self.head] if stays else [self.stack]

    @moves.gliding(_gliding)
    def _refresh(self):
        session, entry, clip = self.session, self.session.current, self.session.clip
        self.stack.setCurrentIndex(1 if len(session.queue) else 0)
        self.bring_back.setVisible(session.can_undo())
        self.name.setText(entry.whole_name if entry is not None else '')
        self.from_start.setVisible(bool(session.resumed))
        self.from_start.setToolTip(texts.FROM_START_TIP.format(time=words.clock(session.resumed)))
        video = clip.video if clip is not None else None
        self.facts.setText(f'{video.width}×{video.height}' if video is not None else '')
        self.reason.setText(session.notice)
        self.problem.setVisible(bool(session.notice))
        self.convert.setVisible(session.convertible)
        self.small_key.setEnabled(entry is not None)
        self.full_key.setEnabled(entry is not None)
        moves.turn(self.place, 0 if self.small is None else 1)

    # ----- what the window calls -----
    def warm_up(self):
        """Soon after the start, while this page is open."""
        self.player.get_ready(video=not self.session.waits)         # (when files come, ``app.main`` has looked whether it is a video)

    def expect_files(self):
        """The app was started with files, which come in a moment."""
        self.session.expect()

    def opening_first(self) -> str:
        """How far the file is that the app was started with."""
        return 'reading' if self.session.waits else 'opening' if self.player.loading else ''

    def shown(self):
        self.session.look_again()
        self.session.restore()
        self.session.in_sight(True)

    def hidden(self):
        if self.small is None:
            self.session.pause()
            self.session.in_sight(False)
        self.session.save()

    def showEvent(self, event):         # noqa: N802 (Qt's name)
        super().showEvent(event)
        if not event.spontaneous():
            self.shown()
        else:
            self.session.in_sight(True)

    def hideEvent(self, event):         # noqa: N802
        super().hideEvent(event)
        if not event.spontaneous():     # a minimized window plays on
            self.hidden()
        else:
            self.session.in_sight(self.small is not None)

    def shutdown(self):
        for window in (self.big, self.small):
            if window is not None:
                window.close()
        self.flight.end()
        self.strip.release()
        self.session.close()
