"""What plays: joins the queue, the player and what is remembered. It has no controls of its own; the page, the full screen and
the small window all show and steer this one."""
from __future__ import annotations

from PySide6.QtCore import QLocale, QObject, QTimer, Signal

from core import media, sendto
from core.bus import intake_note
from core.playback import Player, equalizer

from . import logic, texts
from .awake import Awake
from .loader import Loader

KINDS = ('video', 'audio')
MOST_PICTURES = 300         # small pictures kept; the oldest are made again when their row is seen again
_SAVED_AFTER = 600          # ms: a slider that is dragged writes the settings once
_SHORT = {QLocale.Language.Spanish: 'Español', QLocale.Language.English: 'English'}      # Qt adds the country
_HEARD_AFTER = 50           # ms between two changes of the equalizer while dragging


class Session(QObject):
    changed = Signal()              # the file, playing or not, its tracks, volume, speed...: all but the position
    queue_changed = Signal()        # which files, or their order
    entry_changed = Signal(object)  # what is known of one of them
    pictured = Signal(object)       # its small picture is there
    moved = Signal(float)

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        saved = ctx.settings.section('player', logic.DEFAULTS)
        self.queue = logic.Queue()
        self.queue.restore(saved)
        self.volume, self.muted = logic.percent_of(saved.get('volume')), saved.get('muted') is True
        self.speed = 1.0
        self.equalizing = saved.get('equalizer') is True and equalizer.available()
        self.gains = list(equalizer.clean(saved.get('gains')))
        self.clip = None
        self.notice = ''                # why the current file does not play
        self.convertible = False        # Convert may help
        self.opening = False
        self.pictures = {}              # entry -> QImage
        self._plays_then = False        # play as soon as it is open
        self._by_itself = False         # nobody asked for this very file: skip it if it is broken
        self._language = {}             # 'audio', 'subtitles' -> the language chosen last, for the next file
        self._closed = False
        self._awake = Awake()
        self.player = Player(self)
        self.player.set_volume(self.volume / 100)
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
        self.loader.pictured.connect(self._pictured)
        self._save_soon = QTimer(self, singleShot=True, interval=_SAVED_AFTER, timeout=self.save)
        self._equalize_soon = QTimer(self, singleShot=True, interval=_HEARD_AFTER, timeout=self._equalize)
        self._start_at = logic.seconds_of(saved.get('position')) or 0.0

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

    def can_go(self, way: int) -> bool:
        if self.queue.shuffle:
            return len(self.queue) > 1
        return (self.queue.following() if way > 0 else self.queue.before()) is not None

    # ----- files coming in -----
    def add(self, paths, *, play: bool = False):
        """Files and folders, looked for in the background. What is new stands ready if nothing plays; with ``play`` the
        first one plays, also in the place of another."""
        self.ctx.jobs.submit(texts.ADDING, texts.TITLE, lambda _job: media.collect(paths, KINDS),
                             on_done=lambda result: self._found(result, play), ask_before_close=False)

    def _found(self, result, play: bool = False):
        if result is None or self._closed:
            return
        found, skipped = result
        new, already = self.queue.add(found)
        if new:
            self.queue_changed.emit()
        self.ctx.bus.message.emit(intake_note(len(new), len(already), len(skipped)))
        first = (new or already or [None])[0]
        if first is not None and play:
            self._play_opened(first)
        elif first is not None and not self.playing and first is not self.current:
            self.open(first)
        self._remember()

    def _play_opened(self, entry):
        """The file of the last time goes on where it was; any other starts at its beginning."""
        if entry is self.current and not self.notice:
            self.restore()
        if entry is self.current and self.opening:
            self._plays_then = True
            self._tell()
        else:
            self.play_entry(entry)

    def look_at(self, entry):
        """A row is in sight: find out what it is."""
        if not entry.looked:
            entry.looked = True
            self.loader.look_at(entry)

    def look_again(self):
        """The page is shown again: files that were missing may be back."""
        for entry in self.queue.entries:
            if entry.gone:
                entry.looked = False

    def _looked(self, entry, clip, why, gone):
        if entry is not self.current or not self.notice:        # opening it has found out more
            self._learned(entry, clip, why, gone)

    def _learned(self, entry, clip, why, gone):
        """News about a file from the background."""
        entry.gone = gone
        entry.problem = '' if gone else why
        if clip is not None:
            entry.seconds = clip.seconds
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

    # ----- opening -----
    def open(self, entry, *, play: bool = False, at: float = 0.0, by_itself: bool = False):
        self.player.close(follows=True)
        self.queue.choose(entry)
        self.clip, self.notice, self.convertible = None, '', False
        self.opening, self._plays_then, self._by_itself, self._start_at = True, play, by_itself, at
        self.loader.open(entry)
        self.moved.emit(at)
        self._tell()
        self._remember()

    def restore(self):
        """The file of the last time, paused where it was."""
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
        self.player.open(clip)
        if self.clip is not clip:                   # it cannot be played, and the next one is being opened already
            return
        self.player.set_rate(self.speed)
        self._choose_tracks(clip)
        if 0 < self._start_at < (clip.seconds or 0) - 1:
            self.player.seek(self._start_at)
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
            entry.problem = texts.CANNOT_PLAY.format(name=entry.name)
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
    def play_entry(self, entry):
        if entry is self.current and self.clip is not None and not self.notice:
            self.player.play()
        else:
            self.open(entry, play=True)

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

    def seek(self, seconds: float, *, exact: bool = False):
        if self.clip is not None and self.seconds:
            self.player.seek(min(self.seconds, max(0.0, seconds)), exact=exact)

    def skip(self, seconds: float):
        if self.clip is not None:
            self.seek(self.player.position + seconds)

    def step(self, frames: int):
        if self.clip is not None and self.clip.video is not None:
            self.player.step(frames)

    def _ended(self):
        entry = self.queue.following(by_itself=True)
        if entry is None:
            self._tell()
        elif entry is self.current:
            self.player.play()                      # from the start again
        else:
            self.open(entry, play=True, by_itself=True)

    def _state_changed(self, playing: bool):
        if not playing:
            self._remember()
        self._tell()

    # ----- the queue -----
    def remove(self, entries):
        if not entries:
            return
        if self.queue.remove(entries):
            self._let_go()
        self._queue_edited()

    def clear(self):
        self.queue.clear()
        self._let_go()
        self._queue_edited()

    def _let_go(self):
        """The current file left the queue."""
        self.clip, self.notice, self.opening, self._plays_then, self._start_at = None, '', False, False, 0.0
        self.player.close()
        self.moved.emit(0.0)

    def move(self, entries, to: int):
        self.queue.move(entries, to)
        self._queue_edited()

    def play_next(self, entries):
        self.queue.play_next(entries)
        self._queue_edited()

    def _queue_edited(self):
        for entry in set(self.pictures) - set(self.queue.entries):
            del self.pictures[entry]
        self.queue_changed.emit()
        self._tell()
        self._remember()

    def set_repeat(self, repeat: str):
        self.queue.repeat = repeat
        self._tell()
        self._remember()

    def set_shuffle(self, shuffle: bool):
        self.queue.shuffle = shuffle
        self._tell()
        self._remember()

    # ----- sound, speed, tracks -----
    def set_volume(self, percent: int):
        """Touching the volume also ends the silence."""
        self.volume, self.muted = min(100, max(0, round(percent))), False
        self._sound_changed()

    def set_muted(self, muted: bool):
        self.muted = muted
        self._sound_changed()

    def _sound_changed(self):
        self.player.set_volume(self.volume / 100)
        self.player.set_muted(self.muted)
        self.changed.emit()
        self._remember()

    def set_speed(self, speed: float):
        self.speed = speed
        self.player.set_rate(speed)
        self.changed.emit()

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

    def _equalize(self):
        self.player.set_equalizer(self.gains if self.equalizing else None)

    def set_track(self, kind: str, number: int | None):
        """``kind``: 'audio' or 'subtitles', as in the clip. The next file starts with the same language if it has it."""
        if self.clip is None:
            return
        self._language[kind] = None if number is None else getattr(self.clip, kind)[number].language
        self._use_track(kind, number)
        self.changed.emit()

    def _use_track(self, kind: str, number: int | None):
        (self.player.set_sound_track if kind == 'audio' else self.player.set_subtitle_track)(number)

    def _choose_tracks(self, clip):
        for kind, language in self._language.items():
            if language:
                number = next((number for number, track in enumerate(getattr(clip, kind)) if track.language == language
                               and getattr(track, 'text', True)), None)
                if number is not None:
                    self._use_track(kind, number)

    def track(self, kind: str) -> int | None:
        return self.player.sound_track if kind == 'audio' else self.player.subtitle_track

    def next_track(self, kind: str):
        """For a key: the next sound track, or the next subtitles and after the last one none."""
        tracks = getattr(self.clip, kind) if self.clip is not None else ()
        choices = [number for number, track in enumerate(tracks) if getattr(track, 'text', True)]
        choices = choices if kind == 'audio' else [None, *choices]
        if len(choices) > 1:
            self.set_track(kind, choices[(choices.index(self.track(kind)) + 1) % len(choices)])

    # ----- telling and remembering -----
    def _tell(self):
        self._awake.keep(self.player.playing and self.clip is not None and self.clip.video is not None)
        self.changed.emit()

    def _remember(self):
        if not self._closed:
            self._save_soon.start()

    def save(self):
        self._save_soon.stop()
        if self._closed:                            # what was saved then is right; now nothing is open any more
            return
        self.ctx.settings.update_section('player', **self.queue.saved(), position=round(self.position, 3), volume=self.volume,
                                         muted=self.muted, equalizer=self.equalizing, gains=self.gains)

    def close(self):
        if self._closed:
            return
        self.pause()
        self.save()
        self._closed = True
        self._awake.keep(False)
        self._equalize_soon.stop()
        self.loader.close()
        self.player.close()


def track_names(tracks) -> list[str]:
    """What the tracks are called in a menu: the language in its own words, and the track's title."""
    names = []
    for number, track in enumerate(tracks, 1):
        language = QLocale.codeToLanguage(track.language) if track.language else QLocale.Language.AnyLanguage
        known = language not in (QLocale.Language.AnyLanguage, QLocale.Language.C)
        own_word = _SHORT.get(language) or QLocale(language).nativeLanguageName().capitalize() if known else ''
        words = [own_word, track.title.strip()]
        name = ' · '.join(filter(None, words))
        names.append(name or texts.TRACK.format(number=number))
    return [f'{name} ({number})' if names.count(name) > 1 else name for number, name in enumerate(names, 1)]
