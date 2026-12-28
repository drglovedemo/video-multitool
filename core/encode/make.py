"""Making a video: plan, room, encode in a workspace, check, publish. Sources are only ever read."""
from __future__ import annotations

import math
from contextlib import nullcontext
from dataclasses import dataclass, replace
from pathlib import Path

from .. import media
from ..errors import ConversionError, FileProblem, ProcessFailed
from . import fit, texts
from .checks import check
from .damage import first_damage, hides_pictures, is_serious, lost_seconds, stops_at
from .engine import engine
from .plan import Plan, begins_reading, plan
from .problems import Damaged, TooShort, clock, in_words, megabytes
from .progress import Meter, never_back
from .run import Report, explain, run
from .settings import Settings

CHECK_WEIGHT = 0.12         # of the work: reading the result back, compared with the last pass


@dataclass(frozen=True)
class Made:
    path: Path
    size: int
    seconds: float
    notes: tuple[str, ...] = ()


def inside(folder) -> tuple[str, ...]:
    """An output folder's name, or several names, one inside the other."""
    return (folder,) if isinstance(folder, str) else tuple(folder)


def with_ending(name: str, ending: str) -> str:
    return name if name.lower().endswith('.' + ending) else f'{name}.{ending}'


@in_words
def make(clip: media.Clip, settings: Settings, guard, folder: str | tuple[str, ...], name: str, *, progress=None, notice=None, cancel=None,
         publish=nullcontext, log=None) -> Made:
    """Make one video and put it in the output folder ``folder`` (a name, or several: one inside the other) as ``name`` (without
    the file type).

    ``progress(percent, seconds_left)``; ``notice(text)``: something the user should know (also in ``Made.notes``);
    ``publish()``: a context manager entered while the file gets its name (``parallel.NameOrder.turn``). Damaged,
    CannotFit, ConversionError or FileProblem when nothing was made."""
    if not clip.current():
        clip = media.read(clip.path, cancel=cancel)
    tools, notes = engine(), []

    def tell(text: str):
        if text not in notes:
            notes.append(text)
            if notice is not None:
                notice(text)

    if settings.graphics_card and not settings.fit_bytes:
        tools.find_graphics(settings.codec)
        if cancel is not None:
            cancel.check()
    read_from = begins_reading(clip, settings, cancel)
    wanted = plan(clip, settings, tools, read_from=read_from)
    guard.check_room(round(wanted.bytes * 1.1))
    stop = stops_at(clip, cancel)
    if stop is not None and (settings.end is None or settings.end > stop):
        raise Damaged(stop)
    if wanted.encoder:                      # (a copy says so once it is there)
        for text in wanted.notes:
            tell(text)
    with guard.workspace(*inside(folder)) as workspace:
        job = _Job(clip, settings, workspace, name, tell, progress, cancel, log)
        try:
            made, result = job.encode(wanted)
        except _GraphicsFailed:
            tell(texts.GRAPHICS_FAILED)
            made, result = job.encode(plan(clip, replace(settings, graphics_card=False), tools, read_from=read_from))
        except _CopyFailed as error:        # a small fault, say, that a new picture does not have
            if settings.stay == 'only':
                raise (error.__cause__ if isinstance(error.__cause__, Damaged) else ConversionError(texts.COPY_FAILED)) from error
            wanted = plan(clip, settings, tools, may_copy=False, read_from=read_from)
            guard.check_room(round(wanted.bytes * 1.1))
            made, result = job.encode(wanted)
        for text in wanted.notes:
            tell(text)
        if settings.fit_bytes and round((made.size / clip.size - 1) * 100) > 0 and wanted.start == 0 and settings.end is None:
            tell(texts.CAME_OUT_BIGGER)
            notes.insert(wanted.lost, notes.pop(notes.index(texts.CAME_OUT_BIGGER)))        # what matters most comes first
        with publish():
            path = guard.finalize(result, guard.folder(*inside(folder)), with_ending(name, settings.format), source=clip.path,
                                  kind='video', cancel=cancel)
    if progress:
        progress(100.0, 0.0)
    return Made(path, made.size, made.seconds, tuple(notes))


class _GraphicsFailed(Exception):
    pass


class _CopyFailed(Exception):
    pass


class _Job:
    def __init__(self, clip, settings, workspace: Path, name: str, tell, progress, cancel, log):
        self.clip, self.settings, self.workspace, self.name = clip, settings, workspace, name
        self.tell, self.progress, self.cancel, self.log = tell, never_back(progress), cancel, log

    def encode(self, wanted: Plan) -> tuple[media.Clip, Path]:
        try:
            return self._encode(wanted)
        except ConversionError as error:
            if wanted.encoder or isinstance(error, FileProblem):
                raise
            raise _CopyFailed from error

    def _encode(self, wanted: Plan) -> tuple[media.Clip, Path]:
        if not wanted.encoder and wanted.format in ('mkv', 'webm') and hides_pictures(self.clip, self.cancel):
            raise ConversionError(texts.COPY_FAILED)        # what was cut off there would be seen again
        limit = self.settings.fit_bytes
        meter = Meter(self.progress, [*(step.weight for step in wanted.runs), CHECK_WEIGHT])
        result = self.workspace / wanted.result
        reports = [self._run(step, wanted, meter.step(number)) for number, step in enumerate(wanted.runs)]
        if limit and wanted.rebuild and result.stat().st_size > limit:
            made = result.stat().st_size
            wanted = wanted.again(made, limit)
            if fit.hopeless(wanted.kbps, wanted.size, wanted.fps, self.settings.codec):
                raise ConversionError(texts.CHECK_TOO_BIG.format(made=megabytes(made), wanted=megabytes(limit)))
            last = [*(step.weight for step in wanted.runs), CHECK_WEIGHT]
            meter = Meter(self.progress, last)
            self._run(wanted.runs[0], wanted, meter.step(0))
        whole = wanted.start == 0 and self.settings.end is None
        try:
            made = check(result, seconds=wanted.seconds, picture_seconds=wanted.picture_seconds,
                         sound_seconds=wanted.sound_seconds, size=wanted.size, sound=bool(wanted.sounds), most_bytes=limit,
                         may_be_longer=whole, part=not whole, progress=meter.step(-1),
                         cancel=self.cancel, log=self.log)
        except TooShort as error:
            raise Damaged(wanted.start + error.made) from error        # the source ended before it should
        self._judge_damage(max(reports, key=lambda report: lost_seconds(self.clip, report)), wanted)
        return made, result

    def _run(self, step, wanted: Plan, advance) -> Report:
        try:
            return run(step.args, seconds=wanted.seconds, progress=advance, cancel=self.cancel, log=self.log,
                       cwd=self.workspace)
        except ProcessFailed as error:
            problem = explain(error, self.clip.path, with_ending(self.name, wanted.format))
            if wanted.graphics and not isinstance(problem, FileProblem):
                raise _GraphicsFailed from error
            raise problem from error

    def _judge_damage(self, report: Report, wanted: Plan):
        if report.lost_from is None:
            return
        at = first_damage(self.clip, wanted.start + report.lost_from, self.cancel)
        left = math.inf if self.settings.end is None or wanted.seconds is None else wanted.start + wanted.seconds - at
        if left <= 0:                       # reading goes on a little after the part
            return
        if at <= wanted.start:              # a recording that begins in the middle of a scene, or what is before the part
            if wanted.start:
                return
        elif is_serious(min(left, lost_seconds(self.clip, report)), wanted.seconds):
            raise Damaged(at)
        self.tell(texts.SMALL_DAMAGE_AT.format(time=clock(at)))
