"""Exception types shared by all tools. Messages are written for the user to read."""
from __future__ import annotations

import errno
import os
import shutil
import sys
from pathlib import PurePath

from . import texts
from .identity import PREFIX


class MultitoolError(Exception):
    """Base class: anything the app can explain to the user. ``names_files``: its sentence may name a file of the user's, so
    the log gets only the kind of problem. ``details``: a program's or the system's own words, for the Details window and the
    log; they never stand in the sentence."""
    names_files = False

    def __init__(self, *args, details: str = ''):
        super().__init__(*args)
        self.details = details


class Cancelled(MultitoolError):
    """The user cancelled the job."""

    def __init__(self, message=None):
        super().__init__(texts.CANCELLED if message is None else message)


class ToolMissing(MultitoolError):
    """ffmpeg or ffprobe could not be found."""


class ToolNotFound(ToolMissing):
    """No path is set in Settings and the program is nowhere to be found (Settings → Advanced says so in its own
    words)."""


class ProcessFailed(MultitoolError):
    """An external program exited with an error. Its text is the program's own: what reaches the user goes through
    ``plain_failure`` first."""


class TooSlow(ProcessFailed):
    """An external program had not answered when its time was up; it may still work."""


class UnsafePath(MultitoolError):
    """A write was attempted outside the output folder, or on a file the tool does not own."""
    names_files = True


class MediaError(MultitoolError):
    """A file could not be read as a video, a picture or sound."""
    names_files = True


class ConversionError(MultitoolError):
    """FFmpeg could not produce the requested output."""
    names_files = True


class FileProblem(MultitoolError):
    """An expected problem with a file or drive (disk full, access denied, file in use…)."""
    names_files = True


# Which text (in ``core.texts``, so it follows the language in use) per kind of problem; {name} is the file it
# happened to.
_DISK_FULL, _ACCESS, _IN_USE, _TOO_LONG, _READ_ONLY = 'DISK_FULL', 'ACCESS', 'IN_USE', 'TOO_LONG', 'READ_ONLY'
_GONE, _LOST, _DRIVE, _BAD_NAME = 'FILE_GONE', 'CONNECTION_LOST', 'DRIVE_ERROR', 'BAD_NAME'
_TOO_LARGE = 'TOO_LARGE'
# Windows error codes (OSError.winerror). Checked first: Windows also sets an errno, but a less exact one
# (a file in use shows up as "permission denied").
_WINDOWS = {112: _DISK_FULL, 39: _DISK_FULL, 5: _ACCESS, 32: _IN_USE, 33: _IN_USE, 206: _TOO_LONG,
            19: _READ_ONLY, 223: _TOO_LARGE,
            # not there: file, folder, drive letter, drive not ready, network path or name, device unplugged
            2: _GONE, 3: _GONE, 15: _GONE, 21: _GONE, 53: _GONE, 67: _GONE, 433: _GONE, 1167: _GONE,
            # network: unexpected error, name gone, resource gone, timed out, unreachable, aborted
            59: _LOST, 64: _LOST, 55: _LOST, 121: _LOST, 1231: _LOST, 1236: _LOST,
            # drive: bad checksum, device not working, I/O error, damaged folder or file system
            23: _DRIVE, 31: _DRIVE, 1117: _DRIVE, 1392: _DRIVE, 1393: _DRIVE,
            123: _BAD_NAME, 161: _BAD_NAME}
# errno values (macOS, Linux; Windows sets them too). Some names don't exist everywhere.
_ERRNO = {code: text for name, text in (('ENOSPC', _DISK_FULL), ('EDQUOT', _DISK_FULL), ('EACCES', _ACCESS),
                                         ('EPERM', _ACCESS), ('EBUSY', _IN_USE), ('ETXTBSY', _IN_USE),
                                         ('ENAMETOOLONG', _TOO_LONG), ('EROFS', _READ_ONLY), ('EFBIG', _TOO_LARGE),
                                         ('ENOENT', _GONE), ('ENXIO', _GONE), ('ENODEV', _GONE),
                                         ('ETIMEDOUT', _LOST), ('ESTALE', _LOST), ('ENOTCONN', _LOST),
                                         ('ENETDOWN', _LOST), ('ENETUNREACH', _LOST), ('EHOSTDOWN', _LOST),
                                         ('EHOSTUNREACH', _LOST), ('EIO', _DRIVE))
          if (code := getattr(errno, name, None)) is not None}


def _file_name(error: OSError) -> str:
    raw = error.filename if error.filename is not None else error.filename2
    if raw is None or isinstance(raw, int):
        return texts.A_FILE
    path = PurePath(os.fsdecode(raw))
    # A file inside the app's own temporary folder has a meaningless name: name the folder it is in.
    for parent in path.parents:
        if parent.name.startswith(PREFIX):
            return texts.A_TEMPORARY_FILE.format(folder=parent.parent.name or parent.parent)
    return path.name or str(path)


_SMALL_FILES = {'FAT', 'FAT16', 'FAT32', 'MSDOS'}      # drives, mostly USB sticks and cards, whose files end at 4 GB
_ROOM_LEFT = 64 * 1024 * 1024       # bytes: with so much free, a drive that takes no more is not full


def drive_kind(folder) -> str:
    """How the drive of a folder is formatted: 'NTFS', 'FAT32', 'APFS'… '' where the system does not say."""
    try:
        import ctypes
        if os.name == 'nt':
            root = PurePath(os.path.abspath(folder)).anchor
            name = ctypes.create_unicode_buffer(64)
            done = ctypes.windll.kernel32.GetVolumeInformationW(ctypes.c_wchar_p(root), None, 0, None, None, None, name, len(name))
            return name.value.upper() if done else ''
        if sys.platform == 'darwin':
            about = ctypes.create_string_buffer(4096)           # struct statfs: the kind is 16 letters from byte 72 on
            done = ctypes.CDLL(None).statfs(os.fsencode(os.path.abspath(folder)), about) == 0
            return about.raw[72:88].split(b'\0')[0].decode('ascii', 'replace').upper() if done else ''
    except (OSError, AttributeError, ValueError):
        pass
    return ''


def _file_limit_reached(folder) -> bool:
    """The drive says it is full, but it is not: it is one that holds no file larger than 4 GB."""
    try:
        return drive_kind(folder) in _SMALL_FILES and shutil.disk_usage(folder).free >= _ROOM_LEFT
    except OSError:
        return False


def file_problem(error: OSError, folder=None) -> FileProblem | None:
    """The plain-language FileProblem for an expected disk or permission error, else None (a bug). ``folder``: where it was being written,
    if the error does not say it."""
    kind = _WINDOWS.get(getattr(error, 'winerror', None)) or _ERRNO.get(error.errno)
    if kind is None and error.errno == errno.EINVAL and isinstance(error.filename, (str, bytes)):
        kind = _BAD_NAME                    # opening a name Windows does not accept says only "invalid argument"
    if kind is None:
        return None
    if kind is _DISK_FULL:
        if folder is None and isinstance(error.filename, (str, bytes)):
            folder = os.path.dirname(os.fsdecode(error.filename))
        if folder and _file_limit_reached(folder):
            kind = _TOO_LARGE
    problem = FileProblem(getattr(texts, kind).format(name=_file_name(error)))
    problem.__cause__ = error
    return problem


def any_file_problem(error: OSError) -> FileProblem:
    """``file_problem``, or for an error it does not know a FileProblem with the system's own words."""
    problem = file_problem(error)
    if problem is None:
        reason = error.strerror or str(error) or type(error).__name__
        problem = FileProblem(texts.UNKNOWN_FILE_PROBLEM.format(name=_file_name(error), reason=reason))
        problem.__cause__ = error
    return problem


# How ffmpeg and ffprobe say that the source is cut off or damaged.
_SOURCE_DAMAGED = ('Invalid data found', 'moov atom not found', 'EBML header parsing failed', 'partial file', 'Truncated')


def plain_failure(error: ProcessFailed) -> ConversionError:
    """What to tell the user when ffmpeg gave up: what happened and what to do, with ffmpeg's own words in ``details``."""
    said = str(error).strip()
    damaged = any(sign in said for sign in _SOURCE_DAMAGED)
    problem = ConversionError(texts.SOURCE_DAMAGED if damaged else texts.NOT_MADE, details=error.details or said)
    problem.__cause__ = error
    return problem


def technical(error: BaseException) -> str:
    """The part of an error for the log and the Details window: a program's or the system's own words, or else its text."""
    if isinstance(error, MultitoolError):
        return error.details or str(error)
    return f'{type(error).__name__}: {error}'


def explain(error: BaseException) -> MultitoolError | None:
    """``error`` itself if it is a MultitoolError, its FileProblem if it is an expected OSError, else None."""
    if isinstance(error, MultitoolError):
        return error
    if isinstance(error, OSError):
        return file_problem(error)
    return None
