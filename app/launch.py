"""What starts this copy of the app: from source, the project's own ``pythonw.exe`` with ``run.pyw``; as a
packaged build (PyInstaller, ``packager/``), the app's own program. Start with Windows and "Open with" write this
command into Windows, so it must name whichever copy set them up. No Qt here.
"""
from __future__ import annotations

import sys
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent      # the project folder (in a packaged build: its ``_internal`` folder)


def packaged() -> bool:
    """True in a packaged build: PyInstaller sets ``sys.frozen`` (a function, so tests can pretend)."""
    return bool(getattr(sys, 'frozen', False))


def program() -> tuple[Path, Path | None]:
    """``(program, script)``: the packaged app's own program and no script, or the project's pythonw.exe and run.pyw."""
    if packaged():
        return Path(sys.executable), None
    from .shortcut import pythonw
    return pythonw(), ROOT / 'run.pyw'


def command_line(program: Path, script: Path | None, *args: str) -> str:
    """A Windows command line: the program and the script in quotes (folders can have spaces), then ``args``
    as given."""
    return ' '.join([f'"{program}"'] + ([f'"{script}"'] if script else []) + list(args))


def start_new_copy(also=()):
    """Start another copy of the app the way the user starts it, on its own (Restart now after a new
    language). The caller then quits; the new copy waits for nothing (``also``: files for a page, that came at the last moment), so this copy must already have stopped listening
    for other copies (``single.Incoming.stop_listening``)."""
    from core import hidden
    program_path, script = program()
    bundle = mac_bundle()
    args = ['open', '-n', str(bundle), *(['--args', *also] if also else [])] if bundle else [str(program_path), *([str(script)] if script else []), *also]
    return hidden.on_its_own(args, cwd=str(ROOT))


def mac_bundle() -> Path | None:
    """The packaged Mac app's own ``Video Multitool.app`` (its program is in ``Contents/MacOS``), else None. Where it really is: macOS runs an app
    that still has its download mark from a random read-only place, also from Applications (``running_bundle``)."""
    bundle = running_bundle()
    if bundle is None or '/AppTranslocation/' not in bundle.as_posix():
        return bundle
    return _original(str(bundle)) or bundle


@cache
def _original(bundle: str) -> Path | None:
    """Only asks: the mark stays. None when this macOS does not say (the call is not in Apple's documentation)."""
    try:
        import ctypes

        from core import objc
        ask = objc.framework('Security').SecTranslocateCreateOriginalPathForURL
        ask.restype, ask.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p]
        with objc.pool():
            found = Path(objc.path_of(ask(objc.file_url(bundle), None)))
        return found if found.suffix == '.app' and found.is_dir() else None
    except (AttributeError, OSError):
        return None


def running_bundle() -> Path | None:
    """Where the packaged Mac app's files are read from at this moment."""
    if not packaged():
        return None
    parents = Path(sys.executable).parents
    return parents[2] if len(parents) > 2 and parents[2].suffix == '.app' else None
