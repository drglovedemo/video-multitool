"""Making the videos: one after the other in one job, each checked before it gets its name."""
from __future__ import annotations

from pathlib import Path

from core import encode, words
from core.encode.progress import Meter
from core.encode.run import explain
from core.errors import Cancelled, MediaError, MultitoolError, ProcessFailed, any_file_problem

from . import logic, pictures, texts

_WEIGHTS = {'pictures': 0.04, 'encode': 0.8, 'check': 0.16}     # shares of the work


def make(order: logic.Order, guard, folder: str, *, progress=None, cancel=None, log=None) -> encode.Made:
    """Make this one video. Nothing is left behind when it fails or is stopped."""
    order.clip.path.stat()                  # an OSError when it is gone: ``make_all`` says so in plain words
    if not order.clip.current():
        raise MediaError(texts.SONG_CHANGED)
    if not order.pictures:
        raise MediaError(texts.NO_PICTURE_NOTE)
    guard.check_room(order.bytes)
    meter = Meter(progress, list(_WEIGHTS.values()))
    with guard.workspace(folder) as workspace:
        _draw(order, workspace, meter.step(0), cancel)
        result = workspace / logic.RESULT
        try:
            encode.run(logic.command(order), seconds=order.seconds, progress=meter.step(1), cancel=cancel, log=log, cwd=workspace)
        except ProcessFailed as error:
            raise explain(error, order.clip.path, f'{order.name}.mp4') from error
        try:
            made = encode.check(result, seconds=order.seconds, picture_seconds=order.seconds, sound_seconds=order.seconds,
                                size=order.look.size, sound=True, tolerance=0.1, progress=meter.step(2), cancel=cancel, log=log)
        except encode.TooShort as error:                # the song was read to its end before: now it is not
            raise encode.Damaged(order.start + error.made) from error
        path = guard.finalize(result, guard.folder(folder), f'{order.name}.mp4', source=order.clip.path, kind='video', cancel=cancel)
    if progress:
        progress(100.0, 0.0)
    return encode.Made(path, made.size, made.seconds, ())


def _draw(order, workspace: Path, advance, cancel):
    shown = order.shown
    for number, picture in enumerate(shown):
        if cancel:
            cancel.check()
        frame = pictures.compose(pictures.load(picture, cancel), order.look)
        try:
            (workspace / logic.PICTURE_NAME.format(number=number)).write_bytes(pictures.png(frame))
        except OSError as error:
            raise any_file_problem(error) from error
        advance((number + 1) / len(shown) * 100)


def make_all(job, orders: dict, guard, folder: str, tell) -> int:
    """The job. ``orders``: {key: Order}. ``tell``: ``began(key)``, ``moved(key, percent, line)``, ``ended(key, outcome)``,
    called from this thread. One that fails does not stop the others. Returns how many were made."""
    remaining = [None]

    def whole(percent, left):
        remaining[0] = left
        job.report(percent)
    meter = Meter(whole, [max(0.1, order.seconds) for order in orders.values()])
    made = 0
    for number, (key, order) in enumerate(orders.items()):
        job.token.check()
        tell.began(key)
        step = meter.step(number)

        def progress(percent, _left=None, step=step, key=key, number=number):
            step(percent)
            tell.moved(key, percent, line(number, len(orders), remaining[0]))
        progress(0.0)
        try:
            outcome = make(order, guard, folder, progress=progress, cancel=job.token, log=job.log)
            made += 1
        except Cancelled:
            raise
        except MultitoolError as error:
            outcome = error
        except OSError as error:
            outcome = any_file_problem(error)
        tell.ended(key, outcome)
        step(100.0)
    failed = len(orders) - made
    job.report(message=texts.SUMMARY_FAILED.format(done=made, failed=failed) if failed else texts.SUMMARY.format(count=made))
    return made


def line(number: int, count: int, left: float | None) -> str:
    """For the bottom bar."""
    said = texts.STATUS_ONE if count == 1 else texts.STATUS_MANY.format(number=number + 1, count=count)
    return f'{said} {words.about_left(left)}'.strip()
