"""The only place where this project starts other programs: the app, its tests and its tools.

On Windows a console program (ffmpeg, git, python) opens a black window of its own unless it is told not to. Everything
started here gets a console without a window, and so does whatever it starts in turn. Not DETACHED_PROCESS: that gives
no console at all, and a console program started further down then opens a visible one. ``tests/test_hidden.py`` fails when a
program is started anywhere else. No Qt and nothing else of the app here.
"""
from __future__ import annotations

import os
import subprocess

NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0


def popen(args, *, flags: int = 0, **options) -> subprocess.Popen:
    """``subprocess.Popen`` without a window. ``flags``: more of Windows' creation flags."""
    if os.name == 'nt':
        options['creationflags'] = NO_WINDOW | flags
    return subprocess.Popen(args, **options)


def run(args, **options) -> subprocess.CompletedProcess:
    """``subprocess.run`` without a window. A program without an ``input`` gets no keyboard to wait for."""
    if os.name == 'nt':
        options['creationflags'] = NO_WINDOW
    if 'input' not in options:
        options.setdefault('stdin', subprocess.DEVNULL)
    return subprocess.run(args, **options)


def on_its_own(args, **options) -> subprocess.Popen:
    """Start a program that goes on after this one ends (the update helper, a restarted copy)."""
    options = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True) | options
    if os.name != 'nt':
        return popen(args, start_new_session=True, **options)
    flags = subprocess.CREATE_NEW_PROCESS_GROUP
    try:                    # leave a job the app may run in (some launchers end their job's programs when they close)
        return popen(args, flags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **options)
    except OSError:
        return popen(args, flags=flags, **options)
