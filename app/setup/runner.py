"""Runs program installs as background jobs and tells the setup window and Settings → Advanced when anything
changes. One install per group at a time (ffmpeg and ffprobe are one group). The work itself is ``app.setup.install``,
imported only when an install starts, so nothing of it is loaded while the window starts.
"""
from __future__ import annotations

import importlib
import traceback

from PySide6.QtCore import QObject, Signal

from core import applog, programs, settings
from core.jobs import DONE, Job
from core.toolkit import Context, Extra

from . import sources, texts

TOOL = 'Setup'          # the jobs' tool name in Activity
# What the app can do for a program now (``Installs.offer``); '' = nothing
INSTALL, REINSTALL, UPDATE = 'install', 'reinstall', 'update'


def missing_programs(unit: str) -> list[str]:
    """The group's programs that are not found anywhere (fast: nothing is started)."""
    return programs.missing(sources.UNITS[unit])


def can_install(unit: str) -> bool:
    return sources.recipe(unit) is not None


def broken_path(program: str) -> str:
    """The path set in Settings for a program when that path no longer leads anywhere, else ''."""
    configured = (settings.current().get('tool_paths') or {}).get(program) or ''
    if configured and programs.find(program) is None:
        return configured
    return ''


class Installs(QObject):
    """``progress``: a running install moved on; ``changed``: one started or ended (look at every program again);
    ``checked``: the list of programs that do not start changed."""
    progress = Signal()
    changed = Signal()
    checked = Signal()

    def __init__(self, ctx: Context, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self._jobs: dict[str, Job] = {}
        self.broken: set[str] = set()       # programs that are there but did not start when last checked

    def set_broken(self, names) -> None:
        """A check (Settings, or after start-up) found: these programs are there but do not start."""
        broken = set(names)
        if broken != self.broken:
            self.broken = broken
            self.checked.emit()

    def offer(self, program: str) -> str:
        """What the app can do for a program: INSTALL one that is missing, REINSTALL a copy of its own that does not
        start, or UPDATE its own copy. A path set in Settings, whether it works or not, is the user's choice and left
        alone, and so is a copy found on PATH that works. Fast: nothing is started."""
        if not can_install(sources.unit_of(program)):
            return ''
        if programs.find(program) is None:
            return INSTALL
        if (settings.current().get('tool_paths') or {}).get(program):
            return ''
        own = programs.installed(program) is not None
        if program in self.broken:
            return REINSTALL if own else INSTALL
        return UPDATE if own else ''

    def needed(self, unit: str) -> list[str]:
        """The group's programs that have to be installed (again) before they work."""
        missing = missing_programs(unit)
        return [name for name in sources.UNITS[unit] if name in missing or name in self.broken and self.offer(name)]

    def job(self, unit: str) -> Job | None:
        """The group's latest install job (running or ended), if there was one."""
        return self._jobs.get(unit)

    def running(self, unit: str) -> bool:
        job = self._jobs.get(unit)
        return job is not None and job.active

    def start(self, unit: str, update: bool = False) -> Job:
        """Install the group's missing and broken programs in the background, or with ``update`` get the newest version
        of the ones the app may update (a running install is returned as it is). The app's own copy is only replaced by
        a new one that was downloaded, checked and started first (``install``)."""
        if self.running(unit):
            return self._jobs[unit]
        # A program whose path in Settings is gone may still have its own copy here: that one is not downloaded again
        wanted = [name for name in self.needed(unit) if name in self.broken or programs.installed(name) is None]
        if update:
            wanted = [name for name in sources.UNITS[unit] if name in wanted or self.offer(name) == UPDATE]

        def work(job):
            from . import install            # loaded only now: it brings the internet and zip code along
            placed = install.install(unit, only=wanted, replace=True, newest=update, cancel=job.token,
                                     report=job.report, log=job.log)
            if placed:                      # the bottom bar keeps a finished job's last words
                job.report(100, texts.JOB_INSTALLED.format(unit=texts.UNIT_NAMES[unit]))
            return placed

        title = texts.JOB_TITLE_UPDATE if update else texts.JOB_TITLE
        return self._begin(unit, title.format(unit=texts.UNIT_NAMES[unit]), work, wanted)

    def _begin(self, unit: str, title: str, work, wanted: list[str]) -> Job:
        job = self.ctx.jobs.submit(title, TOOL, work, start=False)
        job.setup_programs = wanted
        job.changed.connect(self.progress)
        job.finished.connect(self._ended)
        self._jobs[unit] = job
        self.changed.emit()         # before it starts: one that ends at once must have been seen running
        job.start()
        return job

    # ----- what a page brings: optional -----
    def extras(self) -> dict[str, Extra]:
        """What the pages can download for themselves and this computer can use (``ToolSpec.extra``). One that fails to load
        has no row."""
        found = {}
        for spec in self.ctx.bus.tools:
            if not spec.extra:
                continue
            try:
                module, _, name = spec.extra.partition(':')
                extra = getattr(importlib.import_module(module), name)
                if extra.offered():
                    found[extra.id] = extra
            except Exception:
                self.ctx.log(applog.without_paths(traceback.format_exc()))
        return found

    def fetch(self, extra: Extra) -> Job:
        """Download one of them in the background (a running download is returned as it is)."""
        if self.running(extra.id):
            return self._jobs[extra.id]
        name, total = extra.texts()[0], extra.size()

        def work(job):
            last = None
            job.report(None, texts.STATUS_CONNECTING)       # until the first piece has come

            def told(percent):
                nonlocal last
                if int(percent) != last:
                    last = int(percent)
                    job.report(percent, texts.STATUS_TESTING if percent >= 98 else texts.STATUS_DOWNLOADING.format(
                        done=round(total * percent / 98 / 1e6), total=max(1, round(total / 1e6))))
            extra.fetch(progress=told, cancel=job.token, log=job.log)
            job.report(100, texts.JOB_INSTALLED.format(unit=name))
        return self._begin(extra.id, texts.JOB_TITLE.format(unit=name), work, [])

    def cancel(self, unit: str) -> None:
        job = self._jobs.get(unit)
        if job is not None:
            job.cancel()

    def _ended(self, _result=None):
        """A job ended (on the window's thread). After an install, a Settings path that no longer exists is
        cleared, so the app's new copy is the one used (``core.proc.exe`` stops at a set path)."""
        for unit, job in list(self._jobs.items()):
            if job.active or getattr(job, 'setup_handled', False):
                continue
            job.setup_handled = True
            if job.state == DONE and unit in sources.UNITS:
                self.broken -= set(job.setup_programs)
                self._clear_broken_paths(unit)
        self.changed.emit()

    def _clear_broken_paths(self, unit: str) -> None:
        paths = dict(self.ctx.settings.get('tool_paths') or {})
        cleared = False
        for program in sources.UNITS[unit]:
            gone = broken_path(program)
            if gone and programs.installed(program) is not None:
                paths[program] = ''
                cleared = True
                self.ctx.log(texts.LOG_CLEARED_PATH.format(program=program))
        if cleared:
            self.ctx.settings.set('tool_paths', paths)
