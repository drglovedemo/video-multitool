"""Making a GIF or an animated WebP from a part of a video, and keeping it under a wanted size. No Qt.

ffmpeg works in the guard's hidden workspace. What it made is read back (``readback``) and compared with what was asked
for before it gets its name; a file over the wanted size never gets one.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from core import frames, media, words
from core.encode import picture
from core.encode.checks import decode
from core.encode.damage import first_damage, is_serious, lost_seconds
from core.encode.engine import engine
from core.encode.plan import SEEK_EARLY, counted_from_start
from core.encode.problems import Damaged, in_words
from core.encode.progress import Meter
from core.encode.run import explain, run, source
from core.errors import ConversionError, FileProblem, MediaError, ProcessFailed

from . import logic, readback, texts

FOLDER = 'GIFs and frames'
WEBP_QUALITY = (80, 65, 50)         # the usual one first; below 50 it looks smeared
FLOOR_SIDE = 240                    # px: smaller than this it cannot look all right
FLOOR_RATE = 10.0                   # pictures a second: fewer and movement jerks
_STEP = 0.85                        # each smaller size to try
_TRIES = 6                          # then the smallest that still looks all right, or a plain no
_ROUNDED = 0.002                    # s: files round their times this much
_LOOSE = ('mpegts', 'mpeg', 'avi', 'asf', 'flv')
_MATRICES = {'bt470bg': 'bt601', 'smpte170m': 'bt601', 'bt2020nc': 'bt2020', 'bt2020c': 'bt2020'}


@dataclass(frozen=True)
class Spec:
    kind: str               # logic.GIF or logic.WEBP
    part: logic.Part
    box: int                # the longer side at most; 0: as the video
    rate: float
    loop: str               # logic.FOREVER or logic.ONCE
    limit: int | None = None        # bytes at most


@dataclass(frozen=True)
class Try:
    """One way to make it: how big, how often, and for WebP how good."""
    box: int                # the longer side, as asked of ``logic.size_for``
    size: tuple[int, int]
    rate: float
    quality: int


@dataclass(frozen=True)
class Made:
    path: Path
    size: int               # bytes
    width: int
    height: int
    seconds: float
    frames: int
    rate: float
    notes: tuple[str, ...] = ()


class CannotLookRight(ConversionError):
    """The wanted size is too small for this part. ``smallest``: bytes that would do; ``seconds``: a part that would fit
    (None: no part is short enough)."""

    def __init__(self, smallest: int, limit: int, floor: Try, seconds: float | None):
        width, height = floor.size
        said = texts.CANNOT_FIT.format(limit=words.size(limit), width=width, height=height,
                                       rate=logic.rate_words(floor.rate), smallest=words.size(smallest))
        if seconds is not None:
            said += ' ' + texts.CANNOT_FIT_PART.format(seconds=f'{seconds:g}')
        super().__init__(said)
        self.smallest, self.seconds = smallest, seconds


def can_make(kind: str) -> bool:
    """Whether this ffmpeg can write this kind of file. Starts ffmpeg the first time: call it in a job or a thread."""
    return engine().has('gif' if kind == logic.GIF else 'libwebp_anim')


def reaches(clip: media.Clip, at: float, cancel=None):
    """Damaged when the file holds no picture at ``at`` although it says it runs that long. A cut-off file would
    otherwise quietly give its last picture for every later moment."""
    video = clip.video
    if video.seconds is None or not frames.steady(clip):
        return
    one = float(1 / video.fps)
    at = min(at, video.start + video.seconds - 2 * one)
    if at <= 0:
        return
    found = [time for time in frames.frame_times(clip, at, cancel=cancel) if time <= at + frames.ROUNDING]
    if found and at - found[-1] <= 3 * one:
        return
    if not found and not frames.frame_times(clip, 0.0, cancel=cancel):
        return                                  # a file that keeps no times (some AVI files): nothing to go by
    raise Damaged(found[-1] + one if found else at)


def current(clip: media.Clip, cancel=None) -> media.Clip:
    """The clip as the file is now (it may have been replaced since it was opened)."""
    if clip.current():
        return clip
    clip = media.read(clip.path, cancel=cancel)
    if clip.video is None or not clip.seconds:
        raise MediaError(texts.SOUND_ONLY.format(name=clip.path.name))
    return clip


def untagged_hd(clip: media.Clip) -> bool:
    """A sharp video that does not say how its colours are stored. It is watched as HD is, but ``core.frames`` reads it the
    old way, which shifts the colours a little: its still pictures come from ``one_frame`` instead."""
    video = clip.video
    stream = next(one for one in clip.info['streams'] if one.get('index') == video.index)
    colours = picture.colours(video, stream, keep_wide=False)
    return not video.hdr and not colours.convert and colours.source_matrix == 'bt709' and \
        stream.get('color_space') in (None, '', 'unknown')


def one_frame(job, clip: media.Clip, at: float, made: Path) -> Path:
    """The frame shown at ``at``, full size, written to ``made`` (a PNG in a workspace), in the colours a GIF of it gets."""
    at = logic.shown_time(clip, at, cancel=job.token)
    spec = Spec(logic.GIF, logic.Part(at, at + 0.1), 0, 10.0, logic.FOREVER)
    maker = _Maker(job, clip, spec, made.parent, None)
    reading, start = maker._reading()
    size = clip.video.width, clip.video.height
    chain = maker._chain(Try(0, size, spec.rate, WEBP_QUALITY[0]), start)
    maker._run([*reading, '-map', f'0:{clip.video.index}', '-an', '-sn', '-dn', '-vf', chain, '-frames:v', '1', '-update', '1',
                made.name], None)
    maker._came_out(made)
    return made


@in_words
def make(job, clip: media.Clip, spec: Spec, guard, name: str, *, progress=None) -> Made:
    """Make the animation and put it in the output folder as ``name`` (without the file type). ``job``: ``token`` and
    ``log``. ``progress(percent, seconds_left, attempt)``."""
    clip = current(clip, job.token)
    if spec.part.seconds > logic.LONGEST_ANIMATION + 0.01:
        raise ConversionError(texts.TOO_LONG.format(most=words.clock(logic.LONGEST_ANIMATION)))
    if not can_make(spec.kind):
        raise ConversionError(texts.NO_WEBP if spec.kind == logic.WEBP else texts.NO_GIF)
    first = Try(spec.box, logic.size_for(clip, spec.box), spec.rate, WEBP_QUALITY[0])
    reaches(clip, spec.part.end - 1 / (clip.video.fps or 30), job.token)
    guard.check_room(_room(first, spec))
    with guard.workspace(FOLDER) as workspace:
        maker = _Maker(job, clip, spec, workspace, progress)
        attempt, result, notes = first, None, []
        if spec.limit is None:
            result = maker.build(attempt)
        else:
            attempt, result = _fit(maker, first, spec)
        made = maker.check(result, attempt)
        if attempt != first:
            notes.append(texts.MADE_SMALLER.format(width=attempt.size[0], height=attempt.size[1],
                                                   rate=logic.rate_words(attempt.rate)))
        if maker.damaged:
            notes.append(texts.SMALL_DAMAGE)
        if spec.kind == logic.WEBP and made.frames == 1:
            notes.append(texts.NOTHING_MOVES)
        size = result.stat().st_size
        if spec.limit is not None and size > spec.limit:            # the last gate: never published
            raise ConversionError(texts.CHECK_TOO_BIG.format(made=words.size(size), limit=words.size(spec.limit)))
        job.token.check()
        path = guard.finalize(result, guard.folder(FOLDER), f'{name}.{spec.kind}', source=clip.path, kind='animation',
                              cancel=job.token)
    return Made(path, size, made.width, made.height, made.seconds or spec.part.seconds, made.frames, attempt.rate,
                tuple(notes))


def _room(attempt: Try, spec: Spec) -> int:
    """About what the workspace may need: a generous guess."""
    width, height = attempt.size
    needed = width * height * logic.frame_count(spec.part.seconds, attempt.rate) // (1 if spec.kind == logic.GIF else 4)
    return needed if spec.limit is None else min(needed, 4 * spec.limit) + 20 * logic.MB


# ----- fit under -----

def ladder(clip, first: Try, kind: str) -> list[Try]:
    """Every way to make it smaller than ``first`` that still looks all right, the best looking first."""
    longest = max(first.size)
    floor_side = min(FLOOR_SIDE, longest)
    sides = [longest]
    while sides[-1] * _STEP > floor_side:
        sides.append(round(sides[-1] * _STEP / 2) * 2)
    if sides[-1] != floor_side:
        sides.append(floor_side)
    floor_rate = min(FLOOR_RATE, first.rate)
    rates = [rate for rate in logic.offered_rates(kind, clip) if floor_rate <= rate <= first.rate] or [first.rate]
    qualities = WEBP_QUALITY if kind == logic.WEBP else WEBP_QUALITY[:1]
    found, seen = [], {(first.size, first.rate, first.quality)}
    for side in sides:
        size = first.size if side == longest else logic.size_for(clip, side)
        for rate in rates:
            for quality in qualities:
                if (size, rate, quality) not in seen:
                    seen.add((size, rate, quality))
                    found.append(Try(side, size, rate, quality))
    return sorted(found, key=_looks, reverse=True)


def _looks(attempt: Try) -> float:
    """How good it looks, only for putting the ways in order: size matters most, then movement, then WebP quality."""
    return max(attempt.size) * attempt.rate ** 0.6 * (attempt.quality / WEBP_QUALITY[0]) ** 0.5


def _weight(attempt: Try) -> float:
    """About how many bytes, compared with another: from the area, the pictures a second and the quality."""
    width, height = attempt.size
    return (width * height) ** 0.9 * attempt.rate ** 0.8 * (attempt.quality / WEBP_QUALITY[0]) ** 0.9


def _fit(maker, first: Try, spec: Spec) -> tuple[Try, Path]:
    """Make it, weigh it, and try smaller until it is under the limit. Only the measured size counts."""
    left = ladder(maker.clip, first, spec.kind)
    floor = min(left, key=_weight) if left else first
    attempt, tries = first, 0
    while True:
        tries += 1
        result = maker.build(attempt)
        size = result.stat().st_size
        if size <= spec.limit:
            return attempt, result
        if attempt == floor:
            part = math.floor(spec.part.seconds * spec.limit / size * 0.9 * 2) / 2
            raise CannotLookRight(math.ceil(size * 1.05), spec.limit, floor, part if part >= 0.5 else None)
        per_weight = size / _weight(attempt)
        left = [other for other in left if _weight(other) < _weight(attempt)]
        fitting = [other for other in left if per_weight * _weight(other) <= spec.limit * 0.93]
        attempt = fitting[0] if fitting and tries < _TRIES else floor


# ----- one run -----

class _Maker:
    def __init__(self, job, clip, spec: Spec, workspace: Path, progress):
        self.job, self.clip, self.spec, self.workspace = job, clip, spec, workspace
        self.progress = progress                # each try fills up from the start; the words say which
        self.attempts, self.damaged = 0, False

    def _chain(self, attempt: Try, start: float) -> str:
        """The part, turned the right way (ffmpeg does that before), in normal colours, as RGB."""
        video = self.clip.video
        stream = next(one for one in self.clip.info['streams'] if one.get('index') == video.index)
        colours = picture.colours(video, stream, keep_wide=False)
        if colours.convert and 'zscale' not in engine().filters:
            raise ConversionError(texts.NO_HDR)
        matrix = 'bt709' if colours.convert else _MATRICES.get(colours.source_matrix, colours.source_matrix)
        count = logic.frame_count(self.spec.part.seconds, attempt.rate)
        rate = Fraction(attempt.rate).limit_denominator(1000)
        look = picture.Look(attempt.size, rate, 'yuv444p', colours)
        # Each picture of the animation is the one the video shows at that moment, as a still would be: everything read
        # is kept (the first may have begun long before the part) and ``round=up`` never takes a later one.
        window = picture.Window(start + _ROUNDED, start + _ROUNDED, count)
        chain = picture.filters(video, look, window, (), None).replace(':start_time=0,', ':start_time=0:round=up,', 1)
        # A picture that ends a moment before the file says so: its last frame stays.
        return (f'tpad=stop_mode=clone:stop_duration=1,{chain},'
                f'scale=in_color_matrix={matrix}:in_range=tv:flags=accurate_rnd+full_chroma_int,format=rgb24')

    def _reading(self) -> tuple[list, float]:
        clip, part = self.clip, self.spec.part
        early = SEEK_EARLY if any(name in clip.container.split(',') for name in _LOOSE) else 1.0
        read_from = max(0.0, part.start - early) if clip.jumps else 0.0
        if read_from and not frames.steady(clip):           # a picture that stands still may have begun much earlier
            read_from = min(read_from, max(0.0, logic.shown_time(clip, part.start, cancel=self.job.token) - 0.01))
        args = list(counted_from_start(clip, {clip.video.index}, read_from))
        if read_from:
            args += ['-ss', f'{read_from:.6f}']
        args += ['-t', f'{part.start - read_from + part.seconds + 1.0:.6f}', *source(clip.path)]
        return args, part.start - read_from

    def build(self, attempt: Try) -> Path:
        """One whole file in the workspace."""
        self.attempts += 1
        number = self.attempts
        meter = Meter(lambda percent, left: self.progress and self.progress(percent, left, number),
                      (0.35, 0.65) if self.spec.kind == logic.GIF else (1.0,))
        reading, start = self._reading()
        chain = self._chain(attempt, start)
        index = self.clip.video.index
        forever = self.spec.loop == logic.FOREVER
        if self.spec.kind == logic.GIF:
            self._run([*reading, '-map', f'0:{index}', '-an', '-sn', '-dn', '-vf', f'{chain},palettegen=stats_mode=full',
                       '-frames:v', '1', '-update', '1', 'palette.png'], meter.step(0))
            self._came_out(self.workspace / 'palette.png')
            result = self.workspace / 'result.gif'
            self._run([*reading, *source(self.workspace / 'palette.png'), '-filter_complex',
                       f'[0:{index}]{chain}[moving];[moving][1:v]paletteuse=dither=sierra2_4a:diff_mode=rectangle[made]',
                       '-map', '[made]', '-loop', 0 if forever else -1, '-f', 'gif', result.name], meter.step(1))
        else:
            result = self.workspace / 'result.webp'
            self._run([*reading, '-map', f'0:{index}', '-an', '-sn', '-dn', '-vf', chain, '-c:v', 'libwebp_anim',
                       '-pix_fmt', 'bgra', '-lossless', '0', '-q:v', attempt.quality, '-compression_level', '4',
                       '-loop', 0 if forever else 1, '-f', 'webp', result.name], meter.step(0))
        self._came_out(result)
        return result

    def _came_out(self, made: Path):
        """ffmpeg can end well with nothing in hand: the video holds no picture at that place."""
        if not made.is_file() or not made.stat().st_size:
            raise Damaged(first_damage(self.clip, self.spec.part.start, self.job.token))

    def _run(self, args, advance):
        try:
            report = run(args, seconds=self.spec.part.seconds, progress=advance, cancel=self.job.token,
                         log=self.job.log, cwd=self.workspace)
        except ProcessFailed as error:
            raise self._why(error) from error
        if report.lost_from is not None:
            at = self.spec.part.start + report.lost_from
            if is_serious(lost_seconds(self.clip, report), self.spec.part.seconds):
                raise Damaged(first_damage(self.clip, at, self.job.token))
            self.damaged = True

    def _why(self, error: ProcessFailed):
        """A full drive or a lost file says so. Anything else gets the page's own words, never ffmpeg's (those are in the
        log): a source that cannot be read at that place is damaged there."""
        problem = explain(error, self.clip.path, f'{logic.stem(self.clip)}.{self.spec.kind}')
        if isinstance(problem, FileProblem):
            return problem
        part = self.spec.part
        at = first_damage(self.clip, part.start, self.job.token)
        if at != part.start and at <= part.end + 1.0:           # ``part.start`` again: it read well
            return Damaged(at)
        return ConversionError(texts.CANNOT_MAKE)

    def check(self, result: Path, attempt: Try) -> readback.Animation:
        """Read it back: the size, the number of pictures and the length must be what was asked for."""
        self.job.token.check()
        try:
            made = readback.read(result)
        except (ValueError, OSError) as error:
            raise ConversionError(texts.CHECK_UNREADABLE) from error
        wanted = logic.frame_count(self.spec.part.seconds, attempt.rate)
        length, one = wanted / attempt.rate, 1 / attempt.rate
        if (made.width, made.height) != attempt.size:
            raise ConversionError(texts.CHECK_WRONG)
        if self.spec.kind == logic.GIF:
            if abs(made.frames - wanted) > 1 or (made.frames > 1 and abs(made.seconds - length) > one + 0.011):
                raise ConversionError(texts.CHECK_WRONG)
            try:
                if decode(media.read(result, cancel=self.job.token), cancel=self.job.token, log=self.job.log).faults:
                    raise ConversionError(texts.CHECK_UNREADABLE)
            except MediaError as error:
                raise ConversionError(texts.CHECK_UNREADABLE) from error
        elif made.frames > 1:           # WebP joins twins: fewer pictures that stay longer, the same length in all
            if made.frames > wanted + 1 or abs(made.seconds - length) > one + 0.011:
                raise ConversionError(texts.CHECK_WRONG)
        return made
