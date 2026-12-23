"""Still pictures and the contact sheet: the jobs. Every frame is the exact one at its moment (``core.frames.still``).

Everything is made in the guard's hidden workspace and gets its name only when all of it is there, so a stopped or failed
job leaves nothing behind.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from core import frames, media, parallel, words
from core.encode.problems import in_words
from core.errors import Cancelled

from . import logic, paint, texts
from .animate import FOLDER, current, one_frame, reaches, untagged_hd

_SIDE_BY_SIDE = 3               # pictures made at once, like the strip's


def _grab(job, clip, times, workspace, on_frame):
    """``on_frame(number, image, shown)`` for each time, a few at once; the first problem is raised."""
    reaches(clip, max(times), job.token)
    own = untagged_hd(clip)

    def one(number, at):
        job.token.check()
        video = clip.video
        if own:
            raw = one_frame(job, clip, at, workspace / f'raw{number:05d}.png')
            image = QImage(str(raw)).convertToFormat(QImage.Format.Format_RGB888)
            raw.unlink()
        else:
            image = paint.image(frames.still(clip, at, max_width=video.width, max_height=video.height, cancel=job.token))
        on_frame(number, image, logic.shown_time(clip, at, cancel=job.token))
    outcomes = parallel.run_all(one, times, workers=_SIDE_BY_SIDE, cancel=job.token)
    job.token.check()
    for outcome in outcomes:
        if outcome is parallel.NOT_RUN:
            raise Cancelled()
        if isinstance(outcome, Exception):
            raise outcome


@in_words
def save_stills(job, clip: media.Clip, times: list[float], kind: str, guard, *, moved=None) -> list[Path]:
    """One picture per time. A single one goes straight into the output folder, several into a new folder of their own."""
    clip = current(clip, job.token)
    video = clip.video
    guard.check_room(len(times) * video.width * video.height * (3 if kind == logic.PNG else 1) // 2)
    done = 0
    with guard.workspace(FOLDER) as workspace:
        made: list = [None] * len(times)

        def keep(number, image, shown):
            nonlocal done
            path = workspace / f'{number:05d}.{kind}'
            paint.save(image, path, kind)
            made[number] = path, shown
            done += 1
            job.report(min(99.0, done / len(times) * 100))
            if moved is not None:
                moved(done, len(times))
        _grab(job, clip, times, workspace, keep)
        job.token.check()
        several = len(made) > 1
        folder = (guard.new_folder(FOLDER, texts.FOLDER_STILLS.format(name=logic.stem(clip))) if several
                  else guard.folder(FOLDER))
        published: list[Path] = []
        try:
            for path, shown in made:
                published.append(guard.finalize(path, folder, logic.still_name(clip, shown, kind), source=clip.path,
                                                kind='still', cancel=job.token))
        except BaseException:
            if several:                             # all of them or none: only what this run has just put there
                _take_back(published, folder)
            raise
        return published


def _take_back(files: list[Path], folder: Path):
    """Remove this run's own new files and, when nothing else is in it, its new folder."""
    try:
        for file in files:
            file.unlink(missing_ok=True)
        folder.rmdir()
    except OSError:
        pass                                        # the drive is gone: the problem being reported says enough


def facts(clip: media.Clip, part: logic.Part) -> str:
    """The line under the name on a sheet."""
    video = clip.video
    said = [f'{video.width}×{video.height}', words.clock(clip.seconds), words.size(clip.size)]
    if part.start > 0.05 or logic.length(clip) - part.end > 0.05:
        said.append(texts.SHEET_PART.format(start=words.clock(part.start), end=words.clock(part.end)))
    return ' · '.join(said)


@in_words
def save_sheet(job, clip: media.Clip, part: logic.Part, across: int, down: int, kind: str, guard, *, moved=None) -> Path:
    clip = current(clip, job.token)
    times = logic.sheet_times(clip, part, across, down)
    layout = logic.sheet_layout(clip, len(times), across)
    guard.check_room(layout.width * layout.height * 3)
    cells: list = [None] * len(times)
    done = 0

    def keep(number, image, shown):
        nonlocal done
        digits = 2 if clip.seconds < 600 else 0
        cells[number] = paint.Cell(_scaled(image, layout.cell), words.clock(shown, digits))
        done += 1
        job.report(min(90.0, done / len(times) * 90))
        if moved is not None:
            moved(done, len(times))
    with guard.workspace(FOLDER) as workspace:
        _grab(job, clip, times, workspace, keep)
        made = paint.sheet(layout, Path(clip.path).name, facts(clip, part), cells)
        temp = workspace / f'sheet.{kind}'
        paint.save(made, temp, kind)
        job.token.check()
        name = f'{texts.FILE_SHEET.format(name=logic.stem(clip))}.{kind}'
        return guard.finalize(temp, guard.folder(FOLDER), name, source=clip.path, kind='sheet', cancel=job.token)


def _scaled(image, cell):
    """The frame at the cell's size, so a long sheet does not keep every full-size frame in memory."""
    return image.scaled(cell[0], cell[1], Qt.AspectRatioMode.IgnoreAspectRatio,
                                       Qt.TransformationMode.SmoothTransformation)
