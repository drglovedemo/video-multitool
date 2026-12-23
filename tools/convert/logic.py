"""The work of Convert: choices -> encode settings, and the queue that converts one video after another. No Qt."""
from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass, replace
from pathlib import Path

from core import encode, parallel, words
from core.encode import presets
from core.encode.limits import DISCORD, MB
from core.encode.settings import FORMATS as HOLDS, QUALITIES
from core.errors import Cancelled, MultitoolError, any_file_problem
from core.proc import CancelToken

from . import texts
from .beside import Beside

SMALLER, PHONE, DISCORD_, TV, CUSTOM = PRESETS = ('smaller', 'phone', 'discord', 'tv', 'custom')
FORMATS = ('mp4', 'mkv', 'webm', 'mov')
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
            'quality': 'good', 'size': 'same', 'rate': 'same', 'sound': 'small', 'graphics_card': False, 'beside': False}
LEAST_MB, MOST_MB = 1, 100_000

# What "More options" offers for each preset; the rest is fixed by the preset itself. No graphics card where a size has to be
# met: the engine does those on the processor, in two passes.
OPTIONS = {SMALLER: ('size', 'rate', 'codec', 'sound', 'beside'), PHONE: ('sound', 'beside'),
           DISCORD_: ('size', 'rate', 'sound', 'beside'), TV: ('sound', 'graphics_card', 'beside'),
           CUSTOM: ('size', 'rate', 'codec', 'sound', 'graphics_card', 'beside')}


def usable(saved: dict) -> dict:
    """The saved choices, each back to its standard when it is not one of ours (an old or edited settings file)."""
    allowed = {'preset': PRESETS, 'discord': tuple(DISCORD), 'format': FORMATS, 'codec': CODECS,
               'quality': QUALITIES, 'size': tuple(SIZES), 'rate': tuple(RATES), 'sound': SOUNDS,
               'graphics_card': (True, False), 'beside': (True, False)}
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


def settings_of(choice: dict) -> encode.Settings:
    """What the engine is asked for."""
    preset = choice['preset']
    if preset == PHONE:
        made = presets.PHONE
    elif preset == TV:
        made = presets.TV
    elif preset == DISCORD_:
        made = presets.discord(choice['discord'])
    else:
        made = presets.smaller(choice['megabytes']) if preset == SMALLER else replace(presets.CUSTOM, quality=choice['quality'])
        made = replace(made, format=choice['format'], codec=choice['codec'])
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
    percent: float = 0.0


class Queue:
    """Videos waiting for their turn; more can be added, and any taken out, while it works.

    ``tell``: an object whose ``began(key)``, ``moved(key, percent, seconds_left)`` and ``ended(key, outcome)`` are called from
    the working threads. ``outcome``: encode.Made, a MultitoolError, or Cancelled when that one video was taken out.
    ``beside``: each result goes into the folder of its original, not into ``folder``."""

    def __init__(self, settings: encode.Settings, folder: str, tell, beside: bool = False):
        self.settings, self.folder, self.tell, self.beside = settings, folder, tell, beside
        self._lock = threading.Lock()
        self._waiting: list[Task] = []
        self._working: dict[int, tuple[Task, FileToken]] = {}
        self._ended_seconds = 0.0           # length of the videos that are over
        self._closed = False                # the last worker went home: nothing can join any more
        self.done = self.failed = self.total = 0
        self.elsewhere = 0                  # wanted next to the original, saved in the output folder
        self._began = None

    def add(self, key: int, clip) -> bool:
        """False: too late, the queue has just ended; start a new one."""
        with self._lock:
            if self._closed:
                return False
            self._waiting.append(Task(key, clip))
            self.total += 1
            return True

    def take_out(self, key: int):
        with self._lock:
            before = len(self._waiting)
            self._waiting = [task for task in self._waiting if task.key != key]
            self.total -= before - len(self._waiting)
            token = self._working[key][1] if key in self._working else None
            if token is not None:
                self.total -= 1
        if token is not None:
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
            outcome = encode.make(task.clip, self.settings, place, self.folder, Path(task.clip.path).stem, progress=progress,
                                  cancel=token, log=job.log)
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
