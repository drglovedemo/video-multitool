"""The work of Convert: choices -> encode settings, and the queue that converts one video after another. No Qt."""
from __future__ import annotations

import math
import re
import threading
import time
from dataclasses import dataclass, replace
from pathlib import Path

from core import encode, parallel, words
from core.encode import presets
from core.encode.limits import DISCORD, MB
from core.encode.settings import FORMATS as HOLDS, QUALITIES as MADE
from core.errors import Cancelled, MultitoolError, any_file_problem
from core.proc import CancelToken

from . import texts
from .beside import Beside

SMALLER, PHONE, DISCORD_, TV, CUSTOM = PRESETS = ('smaller', 'phone', 'discord', 'tv', 'custom')
FORMATS = ('mp4', 'mkv', 'webm', 'mov')
SOUND_FORMATS = tuple(encode.sound_only.FORMATS)        # for Custom: only the sound; no picture is made
SOUND_QUALITIES = encode.sound_only.QUALITIES
SAME = 'same'                   # "As it is": the picture is copied, only the kind of file changes
QUALITIES = (SAME, *MADE)
CODECS = ('h264', 'hevc', 'av1', 'vp9')
SIZES = {'same': None, '2160': (3840, 2160), '1440': (2560, 1440), '1080': (1920, 1080), '720': (1280, 720),
         '480': (854, 480)}
RATES = {'same': None, '60': 60, '30': 30, '24': 24}
SOUNDS = ('small', 'high', 'copy', 'none')
# What each preset offers. Where a size has to be met or a device has to play it, the sound is always made anew: no "As it is".
# Discord's sizes hardly ever leave room for better sound.
SOUNDS_OF = {SMALLER: ('small', 'high', 'none'), PHONE: ('small', 'none'), DISCORD_: ('small', 'none'), TV: ('small', 'none'),
             CUSTOM: SOUNDS}
SOUND_KBPS = {'small': 128, 'high': 256}
DEFAULTS = {'preset': SMALLER, 'megabytes': presets.SMALLER_MB, 'discord': 'free', 'format': 'mp4', 'codec': 'h264',
            'quality': 'good', 'size': 'same', 'rate': 'same', 'sound': 'small', 'graphics_card': False, 'beside': False,
            'folders': False, 'sound_format': '', 'sound_quality': 'good'}
LEAST_MB, MOST_MB = 1, 100_000

# What "More options" offers for each preset; the rest is fixed by the preset itself. No graphics card where a size has to be
# met: the engine does those on the processor, in two passes.
OPTIONS = {SMALLER: ('size', 'rate', 'codec', 'sound', 'beside', 'folders'), PHONE: ('sound', 'beside', 'folders'),
           DISCORD_: ('size', 'rate', 'sound', 'beside', 'folders'), TV: ('sound', 'graphics_card', 'beside', 'folders'),
           CUSTOM: ('size', 'rate', 'codec', 'sound', 'graphics_card', 'beside', 'folders')}
_NEW_PICTURE = ('size', 'rate', 'codec', 'graphics_card')       # nothing to choose for a picture that stays as it is


def only_sound(choice: dict) -> bool:
    return choice['preset'] == CUSTOM and bool(choice['sound_format'])


def sound_has_quality(choice: dict) -> bool:
    """FLAC and WAV lose nothing: there is no quality to choose."""
    return only_sound(choice) and choice['sound_format'] not in encode.sound_only.LOSSLESS


def as_it_is(choice: dict) -> bool:
    return choice['preset'] == CUSTOM and choice['quality'] == SAME and not only_sound(choice)


def options_of(choice: dict) -> tuple[str, ...]:
    """What "More options" offers with these choices."""
    without = (*(_NEW_PICTURE if as_it_is(choice) or only_sound(choice) else ()), *(('sound',) if only_sound(choice) else ()),
               *(('folders',) if choice['beside'] else ()))
    return tuple(name for name in OPTIONS[choice['preset']] if name not in without)


def sounds_of(choice: dict) -> tuple[str, ...]:
    return ('small', 'none') if as_it_is(choice) else SOUNDS_OF[choice['preset']]


def usable(saved: dict) -> dict:
    """The saved choices, each back to its standard when it is not one of ours (an old or edited settings file)."""
    allowed = {'preset': PRESETS, 'discord': tuple(DISCORD), 'format': FORMATS, 'codec': CODECS,
               'quality': QUALITIES, 'size': tuple(SIZES), 'rate': tuple(RATES), 'sound': SOUNDS,
               'graphics_card': (True, False), 'beside': (True, False),
               'folders': (True, False), 'sound_format': ('', *SOUND_FORMATS), 'sound_quality': SOUND_QUALITIES}
    choice = {key: saved.get(key) if saved.get(key) in allowed.get(key, ()) else standard
              for key, standard in DEFAULTS.items()}
    number = saved.get('megabytes')
    if isinstance(number, (int, float)) and not isinstance(number, bool) and LEAST_MB <= number <= MOST_MB:
        choice['megabytes'] = number
    choice['codec'] = codec_for(choice['format'], choice['codec'])
    return choice


def codec_for(format_: str, codec: str) -> str:
    """The codec to use in this format: the wanted one if it can be in there."""
    return codec if codec in HOLDS[format_] else HOLDS[format_][0]


def settings_of(choice: dict) -> encode.Settings | encode.SoundOnly:
    """What the engine is asked for."""
    preset = choice['preset']
    if only_sound(choice):
        return encode.SoundOnly(choice['sound_format'], quality=choice['sound_quality'] if sound_has_quality(choice) else 'good')
    if as_it_is(choice):
        kind = choice['format']
        made = replace(presets.AS_IT_IS, format=kind, codec=HOLDS[kind][0])
        return replace(made, sound='none') if choice['sound'] == 'none' else made
    if preset == PHONE:
        made = presets.PHONE
    elif preset == TV:
        made = presets.TV
    elif preset == DISCORD_:
        made = presets.discord(choice['discord'])
    else:
        made = presets.smaller(choice['megabytes']) if preset == SMALLER else replace(presets.CUSTOM, quality=choice['quality'])
        made = replace(made, format=choice['format'], codec=choice['codec'])
        if preset == SMALLER and choice['codec'] != HOLDS[choice['format']][0]:
            made = replace(made, stay='same')       # chosen on purpose: another codec is not good enough
    offered = OPTIONS[preset]
    if 'size' in offered and SIZES[choice['size']]:
        made = replace(made, box=SIZES[choice['size']])
    if 'rate' in offered and RATES[choice['rate']]:
        made = replace(made, fps=RATES[choice['rate']])
    sound = choice['sound'] if choice['sound'] in SOUNDS_OF[preset] else 'small'        # chosen for another preset
    if sound in ('copy', 'none'):
        made = replace(made, sound=sound)
    elif preset in (SMALLER, CUSTOM):
        made = replace(made, sound_kbps=SOUND_KBPS[sound])
    if 'graphics_card' in offered and choice['graphics_card'] and made.codec in ('h264', 'hevc'):
        made = replace(made, graphics_card=True)
    return made


def way_of(choice: dict) -> tuple:
    """How a video is made with these choices and where it goes; the same as ``Queue.way``."""
    return settings_of(choice), choice['beside'], choice['folders'] and not choice['beside']


def read_megabytes(text: str) -> float | None:
    """"100", "100 MB", "1.5 GB", "1,5gb" -> megabytes; None when it is no size we can aim for."""
    found = re.fullmatch(r'\s*(\d+(?:[.,]\d+)?)\s*(kb|mb|gb|m|g)?\s*', text, re.IGNORECASE)
    if not found:
        return None
    number = float(found[1].replace(',', '.')) * {'k': 0.001, 'm': 1, 'g': 1000}[(found[2] or 'm')[0].lower()]
    if not LEAST_MB <= number <= MOST_MB:
        return None
    return int(number) if number == int(number) else number


def megabytes_words(number: float) -> str:
    return words.size(number * MB)


# ---------- before the work ----------

@dataclass(frozen=True)
class Foreseen:
    """What a video will become. ``copied``: with all its sound and subtitles. ``problem``: why it cannot, in a sentence."""
    bytes: int = 0
    copied: bool = False
    problem: str = ''


def foresee(clip, settings, engine) -> Foreseen:
    """Starts nothing. The size is a guess, except for a copy: how much a picture needs shows only while it is made."""
    try:
        wanted = (encode.sound_only.plan(clip, settings) if isinstance(settings, encode.SoundOnly) else
                  encode.plan(clip, settings, engine))
    except MultitoolError as error:
        return Foreseen(problem=str(error))
    return Foreseen(wanted.bytes, not wanted.encoder and not wanted.lost)


def about(count: float) -> str:
    """"96 MB", "1.2 GB": two figures, because more would promise too much."""
    if count <= 0:
        return words.size(count)
    step = 10 ** max(0, math.floor(math.log10(count)) - 1)
    return words.size(round(count / step) * step)


def rescued_at(error) -> int | None:
    """Up to which whole second a damaged video can be saved; None when nothing worth it comes before the damage."""
    return int(error.at) if isinstance(error, encode.Damaged) and error.at >= 1 else None


def folders_of(paths, found) -> dict[Path, tuple[str, ...]]:
    """For "Keep folders": where each file that was found lay, beginning with the added folder's own name; () for a file
    that was added by itself."""
    added = [folder.resolve() for folder in map(Path, paths) if folder.is_dir()]
    places = {}
    for path in found:
        above = next((folder for folder in added if path.is_relative_to(folder)), None)
        places[path] = tuple(filter(None, (above.name, *path.parent.relative_to(above).parts))) if above is not None else ()
    return places


# ---------- the queue ----------

class FileToken(CancelToken):
    """Stops one video; stopping the whole job stops it too."""

    def __init__(self, whole: CancelToken):
        super().__init__()
        self.whole = whole

    @property
    def cancelled(self) -> bool:
        return super().cancelled or self.whole.cancelled

    def check(self):
        if self.cancelled:
            raise Cancelled()

    def attach(self, process):
        self.whole.attach(process)
        super().attach(process)

    def detach(self, process):
        super().detach(process)
        self.whole.detach(process)


@dataclass
class Task:
    """One video in the queue. ``key``: the page's own mark for its row."""
    key: int
    clip: object            # core.media.Clip
    into: tuple[str, ...] = ()      # the folders it lay in, for "Keep folders"
    until: int | None = None        # s; only what comes before this moment: the rest is damaged
    percent: float = 0.0


class Queue:
    """Videos waiting for their turn; more can be added, and any taken out, while it works.

    ``tell``: an object whose ``began(key)``, ``moved(key, percent, seconds_left)`` and ``ended(key, outcome)`` are called from
    the working threads. ``outcome``: encode.Made, a MultitoolError, or Cancelled when that one video was taken out.
    ``beside``: each result goes into the folder of its original, not into ``folder``; ``folders``: into folders inside
    ``folder``, named as those the originals lie in."""

    def __init__(self, settings, folder: str, tell, beside: bool = False, folders: bool = False):
        self.settings, self.folder, self.tell, self.beside, self.folders = settings, folder, tell, beside, folders
        self._lock = threading.Lock()
        self._waiting: list[Task] = []
        self._working: dict[int, tuple[Task, FileToken]] = {}
        self._ended_seconds = 0.0           # length of the videos that are over
        self._closed = False                # the last worker went home: nothing can join any more
        self.done = self.failed = self.total = 0
        self.elsewhere = 0                  # wanted next to the original, saved in the output folder
        self._began = None

    @property
    def way(self) -> tuple:
        """Two results made the same way are the same (``way_of``)."""
        return self.settings, self.beside, self.folders

    def add(self, key: int, clip, *, into: tuple[str, ...] = (), until: int | None = None) -> bool:
        """False: too late, the queue has just ended; start a new one."""
        with self._lock:
            if self._closed:
                return False
            self._waiting.append(Task(key, clip, into if self.folders else (), until))
            self.total += 1
            return True

    def take_out(self, *keys: int):
        gone = set(keys)
        with self._lock:
            before = len(self._waiting)
            self._waiting = [task for task in self._waiting if task.key not in gone]
            tokens = [token for key, (_task, token) in self._working.items() if key in gone and not token.cancelled]
            self.total -= before - len(self._waiting) + len(tokens)
        for token in tokens:
            token.cancel()

    def _next(self, whole: CancelToken):
        with self._lock:
            if self._waiting and not whole.cancelled:
                task = self._waiting.pop(0)
                token = FileToken(whole)
                self._working[task.key] = (task, token)
                return task, token
            if not self._working:
                self._closed = True
            return None

    def run(self, job, guard):
        """The job: returns when every video is over. Raises Cancelled when the whole job was stopped."""
        self._began = time.monotonic()

        def worker(_number, _item):
            while (found := self._next(job.token)) is not None:
                self._one(*found, job, guard)
        workers = parallel.file_workers()
        while not self._closed and not job.token.cancelled:
            for outcome in parallel.run_all(worker, range(workers), workers=workers, cancel=job.token):
                if isinstance(outcome, MultitoolError) and not isinstance(outcome, Cancelled):
                    raise outcome
        with self._lock:
            self._closed = True
        job.token.check()
        job.report(message=self.summary())

    def _one(self, task: Task, token: FileToken, job, guard):
        self.tell.began(task.key)

        def progress(percent, left=None):
            task.percent = max(task.percent, percent)
            self.tell.moved(task.key, task.percent, left)
            job.report(self.percent())
        place = Beside(guard, task.clip.path) if self.beside else guard
        try:
            make = encode.make_sound if isinstance(self.settings, encode.SoundOnly) else encode.make
            settings = self.settings if task.until is None else replace(self.settings, end=float(task.until))
            outcome = make(task.clip, settings, place, (self.folder, *task.into) if task.into else self.folder, Path(task.clip.path).stem,
                           progress=progress, cancel=token, log=job.log)
            if task.until is not None:
                outcome = replace(outcome, notes=(texts.SAVED_UP_TO.format(time=words.clock(task.until)), *outcome.notes))
            if self.beside and place.note:
                outcome = replace(outcome, notes=(*outcome.notes, place.note))
                job.log(texts.BESIDE_NOT)
        except Cancelled:
            outcome = Cancelled()
        except MultitoolError as error:
            outcome = error
        except OSError as error:                # disk full, access denied...: only this video fails
            outcome = any_file_problem(error)
        with self._lock:
            self._working.pop(task.key, None)
            self._ended_seconds += task.clip.seconds or 0.0
            if isinstance(outcome, encode.Made):
                self.done += 1
                self.elsewhere += bool(self.beside and place.note)
            elif not isinstance(outcome, Cancelled):
                self.failed += 1
        self.tell.ended(task.key, outcome)

    # ----- how far it is -----
    def _lengths(self) -> tuple[float, float]:
        """Seconds of video that are done, and all of them."""
        with self._lock:
            working = [task for task, _ in self._working.values()]
            over = self._ended_seconds + sum((task.clip.seconds or 0) * task.percent / 100 for task in working)
            whole = self._ended_seconds + sum(task.clip.seconds or 0 for task in [*working, *self._waiting])
        return over, whole

    def percent(self) -> float:
        over, whole = self._lengths()
        return min(99.0, over / whole * 100) if whole else 0.0

    def seconds_left(self) -> float | None:
        """For all of it, from the speed so far; None until that says something."""
        over, whole = self._lengths()
        elapsed = time.monotonic() - self._began if self._began else 0.0
        if elapsed < 2 or not whole or over / whole < 0.01:
            return None
        return elapsed * (whole - over) / over

    def line(self) -> str:
        """For the bottom bar: "Converting 2 of 5. About 4 minutes left."."""
        with self._lock:
            number = min(self.total, self.done + self.failed + 1)
        text = texts.STATUS_ONE if self.total == 1 else texts.STATUS_MANY.format(number=number, count=self.total)
        return f'{text} {words.about_left(self.seconds_left())}'.rstrip()

    def summary(self) -> str:
        text = (texts.SUMMARY_FAILED.format(done=self.done, failed=self.failed) if self.failed
                else texts.SUMMARY.format(count=self.done))
        return f'{text} {texts.SUMMARY_ELSEWHERE.format(count=self.elsewhere)}' if self.elsewhere else text
