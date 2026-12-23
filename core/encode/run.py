"""One ffmpeg run with progress. Nothing it hands to a log names a file."""
from __future__ import annotations

import errno
import os
import re
from dataclasses import dataclass, field

from .. import proc
from ..errors import ConversionError, FileProblem, MultitoolError, ProcessFailed, file_problem
from . import texts
from .progress import Meter

COMMON = ('-hide_banner', '-nostdin', '-y', '-v', 'level+warning', '-nostats', '-stats_period', '0.25',
          '-progress', 'pipe:1')
_FAULT = re.compile(r'\[(?:error|fatal|panic)\]')
# A stored piece of picture ("vist") or sound ("aist") of the source that ffmpeg could not read, or not all of it.
_LOST = re.compile(r'\[([va])ist#.*(?:Error submitting packet to decoder|Decoding error|corrupt decoded frame)')
_ANY_PATH = re.compile(r'(?:\b[A-Za-z]\\*:[\\/]+|(?<![\w/])/(?:Users|home|Volumes|private|tmp|var)/)[^\'":\n]*')
_KEPT = 200             # lines remembered; a damaged file can write a hundred thousand


@dataclass
class Report:
    """How a run went. ``lost_pictures`` and ``lost_sounds``: stored pieces of the source that
    could not be decoded, or only in part."""
    seconds: float = 0.0
    faults: list[str] = field(default_factory=list)
    lost_pictures: int = 0
    lost_sounds: int = 0
    lost_from: float | None = None      # how far the result was when the first one came up: the damage is there or soon after


def source(path) -> list[str]:
    """The arguments that open a file, and only a file: a playlist inside it cannot reach the internet."""
    return ['-protocol_whitelist', 'file,pipe', '-i', os.path.abspath(path)]


def _scrubber(args):
    """Takes the names of files out of ffmpeg's words."""
    names = set()
    for before, arg in zip(['', *args], args):
        if before == '-i' or os.path.isabs(arg):
            names |= {arg, os.path.basename(arg)}
    ordered = sorted(filter(None, names), key=len, reverse=True)

    def scrub(line: str) -> str:
        for name in ordered:
            line = line.replace(name, '<file>')
        return _ANY_PATH.sub('<file>', line)
    return scrub


def run(args, *, seconds: float | None = None, progress=None, cancel=None, log=None, cwd=None) -> Report:
    """Run ffmpeg (``args``: without the program and without ``COMMON``) at below-normal priority.

    ``seconds``: how long the result will be, for ``progress(percent, seconds_left)``. ``cwd``: the workspace, so that the
    results in ``args`` can be plain names. ProcessFailed when ffmpeg gives up."""
    args = [str(arg) for arg in args]
    scrub, report = _scrubber(args), Report()
    log = log or (lambda line: None)
    advance = Meter(progress).step(0)

    def on_stdout(line):
        if line.startswith('out_time_us='):
            try:
                report.seconds = max(report.seconds, int(line.split('=', 1)[1]) / 1_000_000)
            except ValueError:              # "N/A" until the first picture is done
                return
            if seconds:
                advance(min(99.0, report.seconds / seconds * 100))

    logged = 0

    def on_stderr(line):
        nonlocal logged
        lost = _LOST.search(line)
        if lost and report.lost_from is None:
            report.lost_from = report.seconds
        if lost and lost[1] == 'v':
            report.lost_pictures += 1
        elif lost:
            report.lost_sounds += 1
        if logged < _KEPT:
            logged += 1
            log(scrub(line))
        if _FAULT.search(line):
            report.faults.append(scrub(line))
            del report.faults[_KEPT:-_KEPT]       # the first ones and the last ones say most

    log(scrub('ffmpeg ' + ' '.join(args)))
    code = proc.stream([proc.exe('ffmpeg'), *COMMON, *args], on_stdout=on_stdout, on_stderr=on_stderr, cancel=cancel,
                       cwd=cwd, gentle=True)
    if code:
        raise ProcessFailed('\n'.join(report.faults[-8:]) or f'ffmpeg: {code}')
    if progress:
        advance(100.0)
    return report


def explain(error: ProcessFailed, source_path, name: str) -> MultitoolError:
    """The problem in plain words: the drive (full, not allowed), the source that is gone, or ffmpeg's own reason."""
    for text, code in (('No space left on device', errno.ENOSPC), ('Permission denied', errno.EACCES)):
        if text in str(error):
            return file_problem(OSError(code, text, name))
    try:
        with open(source_path, 'rb'):
            pass
    except OSError as gone:
        problem = file_problem(gone)
        if isinstance(problem, FileProblem):
            return problem
    reason = re.sub(r'\[[^\]]*\]\s*', '', str(error).strip().splitlines()[0] if str(error).strip() else '')
    return ConversionError(texts.FFMPEG_FAILED.format(reason=reason[:300]))
