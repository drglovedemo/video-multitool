"""macOS: making the app the one that opens a kind of video, with the documented call (``NSWorkspace``,
``setDefaultApplicationAtURL:toOpenContentType:completionHandler:``, macOS 12 and later), and asking which app does so now. If macOS wants
the person's word for it, macOS itself asks. No Qt. Mac only."""
from __future__ import annotations

import os
import time
from pathlib import Path

from core import objc

WAIT_S = 4                  # macOS carries it out a moment later


def _type(extension: str):
    """The Mac's own name for this kind of file; for one it does not know, the name it makes up for it."""
    objc.framework('UniformTypeIdentifiers')
    return objc.send(objc.cls('UTType'), 'typeWithFilenameExtension:', objc.string(extension.lstrip('.')))


def _workspace():
    objc.framework('AppKit')
    return objc.send(objc.cls('NSWorkspace'), 'sharedWorkspace')


def opens_with(extension: str) -> str:
    """The app (its ``.app``) that opens such files now; '' when there is none."""
    with objc.pool():
        return objc.path_of(objc.send(_workspace(), 'URLForApplicationToOpenContentType:', _type(extension)))


def make_standard(extension: str, app: Path | str) -> None:
    with objc.pool():
        objc.send(_workspace(), 'setDefaultApplicationAtURL:toOpenContentType:completionHandler:', objc.file_url(app), _type(extension), None)


def same(one, other) -> bool:
    return bool(one and other) and os.path.realpath(one) == os.path.realpath(other)


def set_all(extensions, app: Path | str, wait: float = WAIT_S) -> dict[str, str]:
    """Make ``app`` the one for every type. Returns what opened each type before, for those that changed hands."""
    before = {extension: opens_with(extension) for extension in extensions}
    asked = [extension for extension in extensions if not same(before[extension], app)]
    for extension in asked:
        make_standard(extension, app)
    end = time.monotonic() + wait
    while time.monotonic() < end and not all(same(opens_with(extension), app) for extension in asked):
        time.sleep(0.1)
    return {extension: before[extension] for extension in asked if same(opens_with(extension), app)}
