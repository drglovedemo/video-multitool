"""What plays: joins the queue, the player and what is remembered. It has no controls of its own; the page, the full screen and
the small window all show and steer this one."""
from __future__ import annotations

import weakref
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from core import language, playlist, sendto, startlog, words
from core.awake import Awake
from core.bus import intake_note
from core.errors import MultitoolError
from core.folders import put_among
from core.playback import Player, equalizer
from core.settings import MEDIA_KEYS, PLAYER, REOPEN_LIST, ROOMY, ROW_HEIGHT, ROW_HEIGHTS
from core.subtitles.files import language_of, short
from core.widgets import shortcut_text

from . import incoming, logic, remember, texts
from .loader import Loader
from .mediakeys import NEXT, PLAY, PREVIOUS, MediaKeys
from .names import file_names, track_names
from .places import Places
from .sleep import Sleep

PLAYLISTS = 'Playlists'     # the folder for saved queues, in the output folder
MOST_PICTURES = 300         # small pictures kept; the oldest are made again when their row is seen again
_EXPECTED_FOR = 3000        # ms the file of the last time waits for files that are on their way
_SAVED_AFTER = 600          # ms: a slider that is dragged writes the settings once
_HEARD_AFTER = 50           # ms between two changes of the equalizer while dragging
_PLACE_EVERY = 30_000       # ms between two notes of where the film is, while it plays
_RESUMED_FOR = 12_000       # ms the way back to the start is offered
_MEASURED_AFTER = 800       # ms after the queue changed: first what somebody sees, then the lengths of all the others


class Session(QObject):
    changed = Signal()              # the file, playing or not, its tracks, volume, speed...: all but the position
    queue_changed = Signal()        # which files, or their order
    entry_changed = Signal(object)  # what is known of one of them
    pictured = Signal(object)       # its small picture is there
    moved = Signal(float)
    said = Signal(str)              # what a key or the wheel did, for a picture without its controls
    copied = Signal(object)         # a whole picture, or None
    informed = Signal(object, object, str)      # a file, its clip or None, why not: for "File info"
    rows_changed = Signal()         # other rows: compact or roomy
    outputs_changed = Signal()      # which sound outputs there are, or which one is used
    _settings_changed = Signal()    # by somebody, on any thread

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        saved = ctx.settings.section('player', logic.DEFAULTS)
        self._list = remember.ListFile(ctx.settings.path.with_name(remember.NAME), ctx.log)
        listed = self._list.load(ctx.settings)
        self._list_waits = ctx.settings.get(REOPEN_LIST) is False       # the last list is not shown, and stays saved until there is another
        if self._list_waits:
            listed = {}
        self.queue = logic.Queue()
        self.queue.restore({**saved, 'queue': [], 'current': -1, **listed})
        self._list_changed = False
        self._times: logic.Times | None = None
        self.row_height = _row_height(saved)
        self.folders = logic.folders_of(saved.get('folders'))       # opened lately, the newest first
        self.volume, self.muted = logic.percent_of(saved.get('volume')), saved.get('muted') is True
        if saved.get('volume_scale') != logic.VOLUME_SCALE:
            self.volume = logic.volume_from_before(self.volume)
        self.speed = logic.speed_of(saved.get('speed'))
        self.folder = saved.get('folder') is True       # after the queue, go on with the folder of its last file
        self.own = logic.own_presets(saved.get('own'))
        self.equalizing = saved.get('equalizer') is True and equalizer.available()
        self.gains = list(equalizer.clean(saved.get('gains')))
        self.clip = None
        self.notice = ''                # why the current file does not play
        self.convertible = False        # Convert may help
        self.opening = False
        self.pictures = {}              # entry -> QImage
        self._plays_then = False        # play as soon as it is open
        self._by_itself = False         # nobody asked for this very file: skip it if it is broken
        chosen = saved.get('language')  # 'audio', 'subtitles' -> the language chosen last, for the next file
        self._language = {kind: name for kind, name in chosen.items() if isinstance(name, str)} if isinstance(chosen, dict) else {}
        self._words: Path | None = None         # the subtitle file that is shown, or being read
        self.chapters = []
        self.cover = None               # QImage: of a song
        self.cover_coming = False       # it has one, which is still being read
        self.resumed = 0.0              # it went on here by itself, a moment ago
        self._says_speed = self.speed != 1
        self._history = logic.History()
        self._together: list = []       # the entries of the selection that came last
        self._places = Places(ctx.settings.path.with_name('player.json'))
        self.sleep = Sleep(self)
        self.sleep.softer.connect(self._set_loudness)
        self.sleep.over.connect(self.pause)
        self.sleep.changed.connect(self.changed)
        self.media_keys = saved.get('media_keys') is not False
        self._in_sight = False
        self._held = MediaKeys({PLAY: self.toggle, NEXT: lambda: self.go(1), PREVIOUS: lambda: self.go(-1)}, ctx.log, self)
        self._closed = False
        self._awake = Awake()
        self.player = Player(self)
        self.outputs = self.player.outputs
        chosen = saved.get('output')
        if isinstance(chosen, list) and len(chosen) == 2 and all(isinstance(part, str) for part in chosen):
            self.outputs.key, self.outputs.name = chosen
        self._output_away = False
        self.outputs.listed.connect(self._outputs_changed)
        self.outputs.moved.connect(self._outputs_changed)
        self._set_loudness()
        self.player.set_muted(self.muted)
        self.player.set_equalizer(self.gains if self.equalizing else None)
        self.player.moved.connect(self.moved)
        self.player.state_changed.connect(self._state_changed)
        self.player.ended.connect(self._ended)
        self.player.failed.connect(self._failed)
        self.player.opened.connect(self.changed)
        self.loader = Loader(self)
        self.loader.opened.connect(self._opened)
        self.loader.looked.connect(self._looked)
        self.loader.informed.connect(self._informed)
        self.loader.pictured.connect(self._pictured)
        self.loader.covered.connect(self._covered)
        self.loader.followed.connect(self._followed)
        self.loader.worded.connect(self._worded)
        self.loader.copied.connect(self.copied)
        self._save_soon = QTimer(self, singleShot=True, interval=_SAVED_AFTER, timeout=self.save)
        self._equalize_soon = QTimer(self, singleShot=True, interval=_HEARD_AFTER, timeout=self._equalize)
        self._keep_soon = QTimer(self, interval=_PLACE_EVERY, timeout=self._keep_place)
        self._expecting = QTimer(self, singleShot=True, interval=_EXPECTED_FOR, timeout=self.restore)
        self._no_way_back = QTimer(self, singleShot=True, interval=_RESUMED_FOR, timeout=self._forget_resumed)
        self._measure_soon = QTimer(self, singleShot=True, interval=_MEASURED_AFTER, timeout=self._measure)
        self.queue_changed.connect(self._measure_soon.start)
        if len(self.queue):
            self._measure_soon.start()
        self._settings_changed.connect(self._look_at_settings)
        ctx.settings.on_change(_listener(self))
        self._start_at = logic.seconds_of(saved.get('position')) or 0.0
        if self.current is not None and (at := self._places.last(self.current.path)) is not None:      # newer after a power cut
            self._start_at = at

    # ----- what there is -----
    @property
    def current(self) -> logic.Entry | None:
        return self.queue.current

    @property
    def playing(self) -> bool:
        """It plays, or will in a moment."""
        return self.player.playing or self.opening and self._plays_then

    @property
    def seconds(self) -> float:
        return self.player.seconds or (self.current.seconds if self.current and self.current.seconds else 0.0)

    @property
    def position(self) -> float:
        return self._start_at if self.opening or self.clip is None else self.player.position

    @property
    def times(self) -> logic.Times:
        """How long the queue is. Worked out once after each change."""
        if self._times is None:
            self._times = self.queue.times()
        return self._times

    def can_go(self, way: int) -> bool:
        if self.queue.shuffle:
            return len(self.queue) > 1
        return (self.queue.following() if way > 0 else self.queue.before()) is not None or way > 0 and self._from_folder() is not None

    def _from_folder(self) -> Path | None:
        """The queue is at its end: the next file of the folder that is not in it."""
        if self.current is None or self.queue.shuffle or self.queue.repeat != logic.OFF:
            return None
        there = {str(entry.path).casefold() for entry in self.queue.entries}
        return next((path for path in self.current.after if str(path).casefold() not in there), None)

    # ----- files coming in -----
    def add(self, paths, *, play: bool = False, rest: bool = False, quiet: bool = False):
        """Files and folders, looked for in the background. What is new stands ready if nothing plays; with ``play`` the
        first one plays, also in the place of another. ``rest``: they were chosen together with those added just before and
        came a moment later (Explorer hands over a selection in pieces); they go to their places among those. ``quiet``: they only join the
        queue; what is open stays open, also when it is paused."""
        if not rest:
            self._together = []
        self.ctx.jobs.submit(texts.ADDING, texts.TITLE, lambda job: incoming.sort_out(paths, job.token, self._own_playlist),
                             on_done=lambda result: self._found(result, play, rest, quiet), ask_before_close=False)

    def _own_playlist(self, path) -> bool:
        """In a job: this playlist was saved by the app and is as it was then."""
        try:
            guard = self.ctx.guard()
            return guard.is_own(path) and guard.unchanged_since_recorded(path)
        except (MultitoolError, OSError):
            return False

    def _found(self, result, play: bool = False, rest: bool = False, quiet: bool = False):
        if result is None or self._closed:
            return
        expected = self._expecting.isActive()
        self._expecting.stop()
        before = self._state()
        new, already = self.queue.add(result.files)
        if new:
            self._list_waits = False
            self._history.note(before)
            if rest and self._together:
                before_them = [entry for entry in self.queue.entries if entry not in new]
                self.queue.entries = put_among(before_them, self._together, new, lambda entry: entry.path)
            self._together += new
            self._new_queue()
        self._keep_folders(result.folders)
        first = (new or already or [None])[0]
        gone = [folder for folder in map(str, result.lost) if folder in self.folders]
        if gone:
            self.folders = [folder for folder in self.folders if folder not in gone]
            self.ctx.settings.update_section('player', folders=self.folders)
        skipped = result.skipped - len(gone)
        notes = [intake_note(len(new), len(already), skipped)] if result.files or skipped else []
        notes += [texts.FOLDER_GONE.format(name=Path(folder).name or folder) for folder in gone]
        if result.photos:
            notes.append(texts.NO_PHOTOS)
        if result.elsewhere:
            notes.append(texts.LIST_LEFT_OUT.format(count=result.elsewhere))
        if result.missing:
            notes.append(texts.LIST_MISSING.format(count=result.missing))
        if result.words:
            notes += self._add_words(result.words, new or already)
        self._say(' '.join(notes) or intake_note(0, 0, 0))
        if first is not None and play:
            self._play_opened(first, one_of_many=len(new or already) > 1)
        elif first is not None and not self.playing and first is not self.current and not (quiet and self.current is not None):
            self.open(first)
        if expected:                    # nothing of it could be opened, or it is the file of the last time
            self.restore()
        self._remember()

    def _keep_folders(self, folders):
        if folders:
            opened = [str(folder.absolute()) for folder in reversed(folders)]
            known = {folder.casefold() for folder in opened}
            self.folders = [*dict.fromkeys(opened), *(folder for folder in self.folders if folder.casefold() not in known)][:logic.MOST_FOLDERS]
            self.ctx.settings.update_section('player', folders=self.folders)

    def save_list(self, name: str):
        """The queue as a playlist in the output folder."""
        files = [(entry.path, ' - '.join(filter(None, (entry.artist, entry.title or entry.path.stem))), entry.seconds) for entry in self.queue.entries]
        self.ctx.jobs.submit(texts.SAVING_LIST, texts.TITLE, lambda job: playlist.save(self.ctx.guard(), PLAYLISTS, name, files, job.token),
                             on_done=lambda path: path is not None and self._say(texts.LIST_SAVED.format(name=path.name)),
                             on_failed=lambda error: self._say(str(error)))

    def _say(self, sentence: str):
        self.ctx.bus.message.emit(sentence)
        self.said.emit(sentence)

    def _add_words(self, files, entries) -> list[str]:
        """Subtitle files that were dropped: for the videos they came with, else for the one that is open."""
        there = [entry for entry in entries if entry.path.suffix.lower() not in incoming.media.suffixes_of(('audio',))]
        if not there and self.current is not None and (self.clip is None or self.clip.video is not None):
            there = [self.current]
        if not there:
            return [texts.WORDS_NEED_VIDEO]
        taken, chosen = [], set()
        for file in files:
            name = file.stem.casefold()             # "part 10" also begins with "part 1": the longest name that fits
            entry = max((entry for entry in there if name.startswith(entry.path.stem.casefold())), key=lambda entry: len(entry.path.stem),
                        default=there[0] if len(there) == 1 else None)
            if entry is None:
                continue
            taken.append(file)
            entry.words = [file, *(other for other in entry.words if other != file)]
            if entry in chosen:                     # one of several for the same video: they are in the menu
                continue
            chosen.add(entry)
            entry.chosen_words = file
            if entry is self.current and self.clip is not None:
                self.set_track('subtitles', file)
        if not taken:
            return [texts.WORDS_FIT_NONE]
        return [texts.WORDS_ADDED.format(name=taken[0].name) if len(taken) == 1 else texts.WORDS_ADDED_MANY.format(count=len(taken))]

    def _play_opened(self, entry, one_of_many: bool = False):
        """The file of the last time goes on where it was; any other starts at its beginning. ``one_of_many``: when it cannot be read,
        the next one gets its turn."""
        if entry is self.current and not self.notice:
            self.restore()
        if entry is self.current and self.opening:
            self._plays_then, self._by_itself = True, one_of_many
            self._tell()
        else:
            self.play_entry(entry, by_itself=one_of_many)

    def look_at(self, entry):
        """A row is in sight: find out what it is."""
        if not entry.looked:
            entry.looked = True
            self.loader.look_at(entry)

    def look_again(self):
        """The page is shown again: files that were missing may be back."""
        for entry in self.queue.entries:
            if entry.gone:
                entry.looked = entry.asked = False

    def _measure(self):
        """The lengths of the files nobody has seen yet, quietly."""
        self.loader.measure([entry for entry in self.queue.entries if entry.unread])

    def inform(self, entry):
        """All about a file, for ``informed``."""
        if entry is self.current and self.clip is not None:
            self.informed.emit(entry, self.clip, '')
        else:
            self.loader.inform(entry)

    def _informed(self, entry, clip, why, gone):
        self._looked(entry, clip, why, gone)
        self.informed.emit(entry, clip, why)

    def _looked(self, entry, clip, why, gone):
        if entry is not self.current or not self.notice:        # opening it has found out more
            self._learned(entry, clip, why, gone)

    def _learned(self, entry, clip, why, gone):
        """News about a file from the background."""
        entry.gone = gone
        entry.problem = '' if gone else why
        if clip is not None:
            known = entry.seconds, entry.title, entry.artist
            entry.seconds, entry.asked = clip.seconds, True
            if clip.video is None:
                entry.call(*logic.names_of(clip))
            if known != (entry.seconds, entry.title, entry.artist):
                self._list_changed = True
                self._remember()
        self._times = None
        self.entry_changed.emit(entry)

    def _pictured(self, entry, picture):
        if entry not in self.queue.entries:
            return
        self.pictures[entry] = picture
        while len(self.pictures) > MOST_PICTURES:
            oldest = next(iter(self.pictures))
            del self.pictures[oldest]
            oldest.looked = False
        self.pictured.emit(entry)

    def _covered(self, entry, cover):
        if entry is self.current and self.clip is not None:
            self.cover, self.cover_coming = cover, False
            self.changed.emit()

    def _followed(self, entry, after):
        entry.after = after
        if entry is self.current:
            self.changed.emit()                     # there may be a next one now

    # ----- opening -----
    def open(self, entry, *, play: bool = False, at: float | None = None, by_itself: bool = False):
        """``at``: None: where this film was left."""
        self._keep_place()
        self._no_way_back.stop()
        self.player.close(follows=True)
        self.queue.choose(entry)
        self.clip, self.notice, self.convertible = None, '', False
        self.chapters, self.cover, self.cover_coming, self._words = [], None, False, None
        self._list_changed = True
        self.resumed = self._places.of(entry.path) if at is None else 0.0
        at = self.resumed if at is None else at
        self.opening, self._plays_then, self._by_itself, self._start_at = True, play, by_itself, at
        self.loader.open(entry)
        self.moved.emit(at)
        self._tell()
        self._remember()

    def expect(self):
        """Files are on their way (the app was started with them): the file of the last time is not opened before them, only to give way."""
        self._expecting.start()

    @property
    def waits(self) -> bool:
        """For files that are on their way, or for the file to be read."""
        return self._expecting.isActive() or self.opening

    def restore(self):
        """The file of the last time, paused where it was."""
        if self._expecting.isActive():
            return
        if self.current is not None and self.clip is None and not self.opening:
            self.open(self.current, at=self._start_at)

    def _opened(self, entry, clip, why, gone):
        if entry is not self.current or not self.opening or self._closed:
            return
        self._learned(entry, clip, why, gone)
        if clip is None:
            self._stuck(why)
            return
        self.clip, self.opening = clip, False
        self.cover_coming = clip.video is None and bool(clip.covers)
        startlog.note('file read')
        self.player.open(clip)
        if self.clip is not clip:                   # it cannot be played, and the next one is being opened already
            return
        self.player.set_rate(self.speed)
        self.chapters = logic.chapters_of(clip)
        self._choose_tracks(clip)
        if 0 < self._start_at < (clip.seconds or 0) - 1:
            self.player.seek(self._start_at)
        else:
            self.resumed = 0.0
        if self.resumed:
            self._no_way_back.start()
            self.said.emit(texts.FROM.format(time=words.clock(self.resumed)))
        if self._says_speed:                        # kept from the last time: said once, so that nobody wonders
            self._says_speed = False
            self._say(texts.SPEED_KEPT.format(speed=logic.speed_text(self.speed)))
        if self._plays_then and not self.notice:
            self.player.play()
        self.moved.emit(self.player.position)
        self._tell()

    def _failed(self, _sentence):
        """The engine cannot play it: going through its pictures still works."""
        entry = self.current
        if entry is None or self.clip is None:
            return
        if not entry.path.exists():
            entry.gone = True
            self._stuck(texts.GONE.format(name=entry.name))
        else:
            self.convertible = self.clip.video is not None and any(
                spec.id == 'convert' for spec in self.ctx.bus.tools) and self.ctx.bus.offers('convert')
            av1 = self.clip.video is not None and self.clip.video.codec == 'av1'
            entry.problem = texts.CANNOT_PLAY_AV1 if av1 else texts.CANNOT_PLAY.format(name=entry.name)
            self._stuck(entry.problem)
        self.entry_changed.emit(entry)

    def _stuck(self, why: str):
        """It does not play. When nobody asked for this very file, the next one gets its turn."""
        self.opening, self.notice = False, why
        following = self.queue.following() if self._by_itself else None
        if following is not None:
            self.open(following, play=True, by_itself=True)
        else:
            self._tell()

    def to_convert(self):
        if self.current is not None:
            self.ctx.bus.message.emit(sendto.send_files(self.ctx.bus, 'convert', [self.current.path]))

    # ----- playing -----
    def play_entry(self, entry, by_itself: bool = False):
        if entry is self.current and self.clip is not None and not self.notice:
            self.player.play()
        else:
            self.open(entry, play=True, by_itself=by_itself)

    def toggle(self):
        if self.opening:
            self._plays_then = not self._plays_then
            self._tell()
        elif self.clip is not None and not self.notice:
            self.player.toggle()
        elif self.current is not None:              # it may be back, or has not been opened yet
            self.open(self.current, play=True)
        elif len(self.queue):
            self.open(self.queue.following() or self.queue.entries[0], play=True)

    def pause(self):
        self._plays_then = False
        self.player.pause()

    def go(self, way: int):
        """To the next file or the one before; it plays if this one does."""
        if way < 0 and self.clip is not None and (self.player.position >= logic.START_AGAIN or not self.can_go(-1)):
            self.seek(0.0)
            return
        entry = self.queue.following() if way > 0 else self.queue.before()
        if entry is not None:
            self.open(entry, play=self.playing)
        elif way < 0:
            self.seek(0.0)
        elif (path := self._from_folder()) is not None:
            self._open_from_folder(path, play=self.playing)

    def _open_from_folder(self, path: Path, *, play: bool, by_itself: bool = False):
        self._history.note(self._state())
        new, _already = self.queue.add([path])
        self._new_queue()
        self.open(new[0], play=play, by_itself=by_itself)

    def from_start(self):
        """The film went on where it was left, and somebody wants to see it from the beginning."""
        self._forget_resumed()
        self.seek(0.0)

    def _forget_resumed(self):
        self._no_way_back.stop()
        if self.resumed:
            self.resumed = 0.0
            self.changed.emit()

    def seek_part(self, part: float):
        """0 to 1: of the whole."""
        self.seek(part * self.seconds)

    def go_chapter(self, way: int):
        """To the next chapter, or to the start of this one and then the one before."""
        now = self.position
        places = [start for start, _name in self.chapters if (start > now + 0.5 if way > 0 else start < now - logic.START_AGAIN)]
        if places:
            start = places[0] if way > 0 else places[-1]
            self.seek(start)
            self.said.emit(self.chapter_name(start))
        elif way < 0 and self.chapters:
            self.seek(0.0)

    def chapter_name(self, seconds: float) -> str:
        """Of the chapter at this moment; '' without any."""
        there = [(number, name) for number, (start, name) in enumerate(self.chapters, 1) if start <= seconds + 0.01]
        return (there[-1][1] or texts.CHAPTER.format(number=there[-1][0])) if there else ''

    def seek(self, seconds: float, *, exact: bool = False):
        if self.clip is not None and self.seconds:
            self.player.seek(min(self.seconds, max(0.0, seconds)), exact=exact)

    def skip(self, seconds: float):
        if self.clip is not None:
            self.seek(self.player.position + seconds)

    def step(self, frames: int):
        if self.clip is not None and self.clip.video is not None:
            self.player.step(frames)

    def copy_picture(self):
        if self.clip is not None and self.clip.video is not None:
            self.loader.copy(self.clip, self.position)

    def _ended(self):
        if self.current is not None:
            self._places.forget(self.current.path)
        if self.sleep.file_over():
            self._tell()
            return
        entry = self.queue.following(by_itself=True)
        if entry is None and self.folder and (path := self._from_folder()) is not None:
            self._open_from_folder(path, play=True, by_itself=True)
        elif entry is None:
            self._tell()
        elif entry is self.current:
            self.player.play()                      # from the start again
        else:
            self.open(entry, play=True, by_itself=True)

    def _state_changed(self, playing: bool):
        if playing:
            self._keep_soon.start()
        else:
            self._keep_soon.stop()
            self._keep_place()
            self._remember()
        self._tell()

    # ----- the queue -----
    def remove(self, entries):
        if not entries:
            return
        self._history.note(self._state())
        if self.queue.remove(entries):
            self._let_go()
        self._queue_edited()
        self._say(texts.TAKEN_OUT.format(keys=shortcut_text('Ctrl+Z')))

    def clear(self):
        if not len(self.queue):
            return
        self._history.note(self._state())
        self.queue.clear()
        self._let_go()
        self._queue_edited()
        self._say(texts.CLEARED.format(keys=shortcut_text('Ctrl+Z')))

    def _state(self):
        """The queue as it is, for ``undo``."""
        return tuple(self.queue.entries), self.current, self.position

    def can_undo(self, way: int = -1) -> bool:
        return self._history.can(way)

    def undo(self, way: int = -1):
        """Take the last change of the queue back; ``way`` 1: do it again after all. A file that comes back stands ready where it was."""
        if not self._history.can(way):
            return
        entries, current, position = self._history.go(way, self._state())
        before = self.current
        self.queue.put(entries)
        if before is not None and self.current is None:
            self._let_go()
        self._queue_edited()
        if self.current is None and current is not None:
            self.open(current, at=position)

    def _let_go(self):
        """The current file left the queue."""
        self._keep_place()
        self.chapters, self.cover, self.cover_coming, self._words, self.resumed = [], None, False, None, 0.0
        self.clip, self.notice, self.opening, self._plays_then, self._start_at = None, '', False, False, 0.0
        self.player.close()
        self.moved.emit(0.0)

    def move(self, entries, to: int):
        self._rearrange(lambda: self.queue.move(entries, to))

    def play_next(self, entries):
        self._rearrange(lambda: self.queue.play_next(entries))

    def sort(self):
        self._rearrange(self.queue.sort)

    def _rearrange(self, change):
        before = self._state()
        change()
        if tuple(self.queue.entries) != before[0]:
            self._history.note(before)
        self._queue_edited()

    def _queue_edited(self):
        for entry in set(self.pictures) - set(self.queue.entries):
            del self.pictures[entry]
            entry.looked = False                    # it may come back
        self._new_queue()
        self._tell()
        self._remember()

    def _new_queue(self):
        self._times, self._list_changed = None, True
        self.queue_changed.emit()

    def set_repeat(self, repeat: str):
        self.queue.repeat = repeat
        self._tell()
        self._remember()

    def set_shuffle(self, shuffle: bool):
        self.queue.shuffle = shuffle
        self._tell()
        self._remember()

    def set_folder(self, on: bool):
        self.folder = on
        self._tell()
        self._remember()

    # ----- for keys and the wheel: they say what they did -----
    def louder(self, way: int):
        self.set_volume(self.volume + way * logic.LOUDER)
        self.said.emit(texts.SAID_VOLUME.format(percent=self.volume))

    def toggle_sound(self):
        self.set_muted(not self.muted)
        self.said.emit(texts.MUTED if self.muted else texts.SAID_VOLUME.format(percent=self.volume))

    def faster(self, way: int):
        self.change_speed(way)
        self.said.emit(logic.speed_text(self.speed))

    def hop(self, seconds: float):
        if self.clip is not None:
            self.skip(seconds)
            self.said.emit(words.clock(self.position))

    def hop_to(self, part: float):
        if self.clip is not None:
            self.seek_part(part)
            self.said.emit(words.clock(self.position))

    def hop_to_end(self):
        if self.clip is not None:
            self.seek(self.seconds - logic.LAST)
            self.said.emit(words.clock(self.position))

    def hop_file(self, way: int):
        before = self.current
        self.go(way)
        if self.current is not None and self.current is not before:
            self.said.emit(self.current.whole_name)

    # ----- sound, speed, tracks -----
    def set_volume(self, percent: int):
        """Touching the volume also ends the silence."""
        self.volume, self.muted = min(100, max(0, round(percent))), False
        self._sound_changed()

    def set_muted(self, muted: bool):
        self.muted = muted
        self._sound_changed()

    def _sound_changed(self):
        self._set_loudness()
        self.player.set_muted(self.muted)
        self.changed.emit()
        self._remember()

    def _set_loudness(self):
        self.player.set_volume(logic.loudness(self.volume), self.sleep.factor)

    @property
    def lowered(self) -> int:
        """How many dB the equalizer has to make everything softer for a raised band, because the volume leaves no room for it."""
        if not self.equalizing:
            return 0
        return round(equalizer.lowered(equalizer.boost_of(equalizer.clean(self.gains)), logic.loudness(self.volume)))

    def choose_output(self, key: str, name: str = ''):
        """Where the sound goes; '': where the computer plays."""
        self.outputs.choose(key, name)
        self._output_away = self.outputs.missing
        self.ctx.settings.update_section('player', output=[key, name] if key else [])
        self.outputs_changed.emit()

    def _outputs_changed(self):
        away, before = self.outputs.missing, self._output_away
        self._output_away = away
        if away and not before:
            self._say(texts.OUTPUT_AWAY.format(name=self.outputs.name))
        self.outputs_changed.emit()

    def set_speed(self, speed: float):
        self.speed = speed
        self.player.set_rate(speed)
        self.changed.emit()
        self._remember()

    def change_speed(self, way: int):
        place = logic.SPEEDS.index(self.speed) + way
        if 0 <= place < len(logic.SPEEDS):
            self.set_speed(logic.SPEEDS[place])

    def set_equalizer(self, on: bool, gains=None):
        self.equalizing = on and equalizer.available()
        if gains is not None:
            self.gains = list(equalizer.clean(gains))
        if not self._equalize_soon.isActive():
            self._equalize_soon.start()
        self.changed.emit()
        self._remember()

    def keep_preset(self, name: str) -> bool:
        """The gains as they are now, under a name; one with the same name is replaced, but never a ready-made one: False."""
        name = name.strip()[:logic.LONGEST_NAME]
        if name.casefold() in {ready.casefold() for ready in texts.PRESETS.values()}:
            self._say(texts.PRESET_TAKEN.format(name=name))
            return False
        if name:
            self.own = {**{known: gains for known, gains in self.own.items() if known.casefold() != name.casefold()}, name: list(self.gains)}
            self.changed.emit()
            self._remember()
        return True

    def rename_preset(self, old: str, new: str) -> bool:
        """False: that name is taken. The place in the menu stays."""
        new = new.strip()[:logic.LONGEST_NAME]
        others = {name.casefold() for name in (*texts.PRESETS.values(), *self.own) if name != old}
        if new.casefold() in others:
            self._say(texts.PRESET_TAKEN.format(name=new))
            return False
        if new and old in self.own:
            self.own = {new if name == old else name: gains for name, gains in self.own.items()}
            self.changed.emit()
            self._remember()
        return True

    def drop_preset(self, name: str):
        self.own = {known: gains for known, gains in self.own.items() if known != name}
        self.changed.emit()
        self._remember()

    def _equalize(self):
        self.player.set_equalizer(self.gains if self.equalizing else None)

    def set_track(self, kind: str, choice):
        """``kind``: 'audio' or 'subtitles', as in the clip. ``choice``: the track's number, a subtitle file, or None. The next file starts
        with the same language if it has it, and without subtitles after None."""
        if self.clip is None:
            return
        by_name = language_of(choice) if isinstance(choice, Path) else ''
        self._language[kind] = (logic.NO_WORDS if choice is None else by_name if isinstance(choice, Path)
                                else short(getattr(self.clip, kind)[choice].language or ''))
        if kind == 'subtitles':
            self.current.chosen_words = choice if isinstance(choice, Path) else None
        self._use_track(kind, choice)
        self.changed.emit()
        self._remember()

    def _use_track(self, kind: str, choice):
        if kind == 'audio':
            self.player.set_sound_track(choice)
        elif isinstance(choice, Path):
            self._words = choice
            self.loader.read_words(self.current, choice)
        else:
            self._words = None
            self.player.show_words(None)
            self.player.set_subtitle_track(choice)

    def _worded(self, entry, path, cues, why):
        if self._closed or entry is not self.current or self.clip is None or path != self._words:
            return
        if cues is None:
            self._words = None
            entry.words = [other for other in entry.words if other != path]
            self._say(why)
        else:
            self.player.show_words(cues)
        self.changed.emit()

    def _choose_tracks(self, clip):
        heard = self._language.get('audio')
        number = next((number for number, track in enumerate(clip.audio) if heard and short(track.language or '') == heard), None)
        if number is not None:
            self._use_track('audio', number)
        entry = self.current
        shown = entry.chosen_words if entry.chosen_words in entry.words else logic.words_for(
            clip, entry.words, self._language.get('subtitles'), language.current())
        if shown is not None:
            self._use_track('subtitles', shown)

    def track(self, kind: str) -> int | Path | None:
        return self.player.sound_track if kind == 'audio' else self._words or self.player.subtitle_track

    def choices(self, kind: str) -> list[tuple[int | Path, str, bool]]:
        """(what ``set_track`` takes, its name, whether it can be shown) of each sound track or of all subtitles."""
        if self.clip is None:
            return []
        tracks = getattr(self.clip, kind)
        found = [(number, name, getattr(track, 'text', True)) for number, (name, track) in enumerate(zip(track_names(tracks), tracks))]
        if kind == 'subtitles' and self.clip.video is not None:
            found += [(path, name, True) for path, name in zip(self.current.words, file_names(self.current.words))]
        return found

    def next_track(self, kind: str):
        """For a key: the next sound track, or the next subtitles and after the last one none."""
        choices = [(choice, name) for choice, name, can in self.choices(kind) if can]
        if kind == 'subtitles':
            choices.insert(0, (None, texts.SUBTITLES_OFF))
        if len(choices) > 1:
            place = [choice for choice, _name in choices].index(self.track(kind))
            choice, name = choices[(place + 1) % len(choices)]
            self.set_track(kind, choice)
            self.said.emit(texts.SAID_TRACK.format(what=texts.SOUND if kind == 'audio' else texts.SUBTITLES, name=name))

    # ----- telling and remembering -----
    def in_sight(self, there: bool):
        """The page or one of the other windows shows the player."""
        self._in_sight = there
        self._hold_keys()

    @property
    def has_media_keys(self) -> bool:
        """This computer lets the Player use them."""
        return self._held.keys is not None

    def set_media_keys(self, on: bool):
        """In the "…" menu. Settings → Player has a switch for the same value."""
        self.ctx.settings.update_section(PLAYER, **{MEDIA_KEYS: on})
        self._use_media_keys(on)

    def _use_media_keys(self, on: bool):
        if on is not self.media_keys:
            self.media_keys = on
            self._hold_keys()
            self.changed.emit()

    def _hold_keys(self):
        self._held.hold(self.media_keys and not self._closed and self.current is not None and (self.playing or self._in_sight))

    def _keep_place(self):
        if self.player.clip is not None and self.player.clip is self.clip and self.current is not None and not self.notice and self.seconds:
            self._places.keep(self.current.path, self.position, self.seconds, self.clip.video is not None)
            self._places.save()

    def set_row_height(self, height: str):
        """In the "…" menu. Settings → Player has the same choice."""
        self.ctx.settings.update_section(PLAYER, **{ROW_HEIGHT: height})

    def _look_at_settings(self):
        """Somebody changed something of the Player's: here, or in the app's Settings."""
        now = self.ctx.settings.section(PLAYER)
        self._use_media_keys(now.get(MEDIA_KEYS) is not False)
        height = _row_height(now)
        if height != self.row_height:
            self.row_height = height
            self.rows_changed.emit()

    def _tell(self):
        self._times = None
        self._hold_keys()
        self._awake.keep(self.player.playing and self.clip is not None and self.clip.video is not None)
        self.changed.emit()

    def _remember(self):
        if not self._closed:
            self._save_soon.start()

    def save(self, wait: bool = False):
        """``wait``: the app closes."""
        self._save_soon.stop()
        if self._closed:                            # what was saved then is right; now nothing is open any more
            return
        self._list_waits = self._list_waits and not len(self.queue)
        place = {} if self._list_waits else {'position': round(self.position, 3)}
        self.ctx.settings.update_section('player', repeat=self.queue.repeat, shuffle=self.queue.shuffle, **place,
                                         volume=self.volume, volume_scale=logic.VOLUME_SCALE, muted=self.muted, equalizer=self.equalizing,
                                         gains=self.gains, own=self.own, speed=self.speed, language=self._language, folder=self.folder)
        if self._list_changed:
            self._list_changed = False
            self._list.save(self.queue.saved(), wait=wait)

    def close(self):
        if self._closed:
            return
        self.pause()
        self.save(wait=True)
        self._keep_place()
        self._places.save(wait=True)
        self._closed = True
        self._hold_keys()
        self.sleep.close()
        self._keep_soon.stop()
        self._no_way_back.stop()
        self._awake.keep(False)
        self._equalize_soon.stop()
        self._measure_soon.stop()
        self.loader.close()
        self.player.close()


def _row_height(saved: dict) -> str:
    return saved.get(ROW_HEIGHT) if saved.get(ROW_HEIGHT) in ROW_HEIGHTS else ROOMY


def _listener(session: Session):
    """Tells the session of changed settings, and does not keep it alive: whoever changes them never forgets a listener."""
    known = weakref.ref(session)

    def heard(key: str):
        there = known()
        if key == PLAYER and there is not None and not there._closed:
            try:
                there._settings_changed.emit()
            except RuntimeError:                    # the window is gone
                pass
    return heard
