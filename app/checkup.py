"""Settings → Advanced → Check the app, in the downloaded app (the source version has the real tests there, ``app.selftest``): does
everything that the app needs work on this computer? A background job of a few seconds; it uses a small clip of its own, never the
user's files. Its result is text that can be copied: no path in it.
"""
from __future__ import annotations

import importlib
import platform
import tempfile
import traceback
from dataclasses import dataclass

from core import applog, media, proc, safety, settings, shown_version
from core.encode import tracks
from core.errors import Cancelled, MediaError, MultitoolError, ProcessFailed, ToolMissing, explain, technical

from . import registry, startcheck
from .settings.advanced import texts

ROOM = 1_000_000_000            # less free space than this is worth a word
TIME_LIMIT_S = 60


@dataclass(frozen=True)
class Finding:
    title: str
    problem: str = ''           # '' = it works; else what is wrong and what to do
    details: str = ''


@dataclass(frozen=True)
class Result:
    findings: list[Finding]

    @property
    def problems(self) -> list[Finding]:
        return [finding for finding in self.findings if finding.problem]

    def summary(self) -> str:
        if not self.problems:
            return texts.CHECK_ALL_GOOD
        return '\n'.join([texts.CHECK_PROBLEMS.format(count=len(self.problems)), *(one.problem for one in self.problems)])

    def text(self) -> str:
        """Everything, to copy and send along."""
        lines = [f'Video Multitool {shown_version()} · {platform.platform()}', '']
        lines += [f'{"✗" if one.problem else "✓"} {one.title}' + (f': {one.problem}' if one.problem else '') for one in self.findings]
        lines += [f'\n{one.title}\n{one.details}' for one in self.problems if one.details]
        return applog.without_paths('\n'.join(lines))


# ---------- the checks: each says nothing when all is well, else raises ----------

def pages(job):
    """Every page and part of the app loads."""
    broken = [f'{tool.name}\n{tool.error}' for tool in registry.discover() if tool.spec is None]
    for name in startcheck.module_names():
        job.token.check()
        try:
            importlib.import_module(name)
        except Exception:
            broken.append(f'{name}\n{traceback.format_exc(limit=4)}')
    if broken:
        raise MultitoolError(texts.CHECK_PAGES_BROKEN, details='\n'.join(broken))


def playing(_job):
    """What Player and the previews need."""
    for part in (startcheck.media_backend, startcheck.picture_kinds, startcheck.equalizer, startcheck.large_pictures):
        try:
            part()
        except Exception as error:
            raise MultitoolError(texts.CHECK_PLAYING_BROKEN, details=technical(error)) from None


def making(job):
    """ffmpeg starts, makes a clip of one second in the output folder, and ffprobe reads it. The folder is left as it was."""
    with safety.current_guard().workspace() as work:
        made = work / 'check.mp4'
        _need(proc.run, [proc.exe('ffmpeg'), '-hide_banner', '-loglevel', 'error', '-nostdin', '-f', 'lavfi', '-i', 'testsrc2=size=320x240:rate=25',
                  '-f', 'lavfi', '-i', 'sine=frequency=440', '-t', '1', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt',
                  'yuv420p', *tracks.encoder('aac', 1, 96), '-threads', '2', str(made)], cancel=job.token, timeout=TIME_LIMIT_S)
        clip = _need(media.read, made, cancel=job.token)
        if clip.video is None or not clip.audio:
            raise MultitoolError(texts.CHECK_MAKING_BROKEN, details='the clip has no picture or no sound')


def _need(step, *args, **options):
    """A step of ``making``: when a program of the app gives up here, it is the program that is broken, not a video."""
    try:
        return step(*args, **options)
    except (ToolMissing, Cancelled):
        raise
    except (ProcessFailed, MediaError) as error:
        raise MultitoolError(texts.CHECK_MAKING_BROKEN, details=technical(error)) from None


def room(_job):
    safety.current_guard().check_room(ROOM)


def saving(_job):
    """The settings can be saved."""
    folder = settings.config_path().parent
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=folder) as out:
        out.write(b'x' * 1000)
        out.flush()
    if not settings.current().flush():
        raise MultitoolError(texts.CHECK_SAVING_BROKEN)


CHECKS = {'pages': pages, 'playing': playing, 'making': making, 'room': room, 'saving': saving}


def run(job) -> Result:
    findings = []
    for number, (key, check) in enumerate(CHECKS.items()):
        title = texts.CHECK_TITLES[key]
        job.report(100 * number / len(CHECKS), title)
        try:
            check(job)
        except Cancelled:
            raise
        except MultitoolError as error:
            findings.append(Finding(title, str(error), error.details))
        except Exception as error:
            findings.append(Finding(title, str(explain(error) or texts.CHECK_FAILED), traceback.format_exc(limit=4)))
        else:
            findings.append(Finding(title))
        job.log(f'{title}: {"!" if findings[-1].problem else "OK"}')
    return Result(findings)
