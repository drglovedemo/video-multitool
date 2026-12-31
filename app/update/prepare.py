"""Getting a new version ready next to this one. No Qt: ``app.update.runner`` runs ``prepare`` in a
background job.

1. ``where.this_copy`` says what gets replaced: the folder holding ``Video Multitool.exe`` (Windows) or the
   ``Video Multitool.app`` (Mac). Only a packaged copy can update itself.
2. ``cannot_write`` checks that the folder can be replaced (a copy in Program Files cannot, nor one macOS runs from
   its read-only download place).
3. ``prepare``: a hidden temporary folder is made NEXT TO that folder (the same drive, so the swap is a rename);
   the release's zip is downloaded into it over https with certificates checked (``app.setup.install.Web``),
   compared with the SHA-256 GitHub lists, unpacked (Mac: ``ditto``, which keeps the app's links and signature;
   its signature is then checked), and the new copy is started once with its start-up check
   (``identity.ENV_CHECK``, temporary settings, off-screen). It must report the expected version and that every
   part loaded.
4. ``ready.json`` notes what was made ready and a fingerprint of every file, so a later start can go straight to
   Restart now (``find_ready``).
Anything that fails, and Cancel, deletes the temporary folder: nothing is changed. Only when the app is closed while it gets a version ready in
the background the download stays there, with ``download.json`` beside it: the next start goes on with it (``keep``, ``find_begun``), and the
checksum is compared over all of it. Replacing the running copy happens
only after Video Multitool closes (``app.update.swap``).
"""
from __future__ import annotations

import dataclasses
import errno
import hashlib
import json
import os
import shutil
import subprocess
import time
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

from core import hidden, identity, settings, system, words
from core.errors import MultitoolError
from core.safety import file_sha256

from . import releases, texts
from .where import NAME, Copy, program_in, this_copy  # noqa: F401  (this_copy: for the callers' convenience)

WORK_PREFIX = f'.{NAME}-update-'               # the temporary folder next to the app (hidden on a Mac)
READY_FILE = 'ready.json'                      # in that folder once all checks passed: a later start may use it
BEGUN_FILE = 'download.json'                   # in that folder from the start: whose download lies in it
MOVING = 'moving'                              # in that folder when it is one of a move to Programs (app/moving/work.py), which clears its own away
PROBE = '.update-probe-'                        # an empty file, made and deleted to see whether the app's folder can be written
OWN_NAMES = (f'{identity.APP_NAME}.exe', '_internal', 'desktop.ini', 'thumbs.db')      # all there may be in the app's folder on Windows
ARCHIVE = 'download.zip'                       # the app's own name, never one from the internet
LEFTOVER_AFTER_S = 600                         # a temporary folder this old, with no update running, is a leftover
MAX_UNPACKED = 1500 * 1024 * 1024              # the Windows app unpacks to ~250 MB
NOT_NOW = (403, 408, 429)                      # a site's answers for "too much was asked, or too slowly"
LOCKED_FOR_S = 5                               # so long a file of the new copy may be in use before that counts
OTHERS_FOR_S = 30 * 24 * 3600                  # what another account of this computer made ready is left alone this long
SPARE = 100 * 1024 * 1024                      # bytes: free space beyond the download and what comes out of it
UNPACKED = 3                                   # what comes out of a download is at most so many times as large
CHECK_TIMEOUT_S = 180                          # a first start can be slow while a virus scanner looks at it
SOURCE_ENV = identity.ENV_UPDATE_SOURCE        # testing only: a folder with releases.json and zips, instead of GitHub
# A started copy gets no console window (Windows) and its own process group (Mac), as in ``core.proc``.
_OWN_GROUP = {} if os.name == 'nt' else {'start_new_session': True}         # see core.proc.kill_tree


class UpdateFailed(MultitoolError):
    """The update stopped; the message says why in plain words. Nothing was changed."""


class NoRoom(UpdateFailed):
    """Too little space: nothing was downloaded."""


class CannotReplace(UpdateFailed):
    """The app's folder cannot be replaced by this user: the releases page is offered instead."""


def _not_the_apps(folder: Path) -> list[str]:
    """What else lies in the app's folder on Windows: an update replaces that folder whole, so nothing of the user's may be
    in it (the program may have been unpacked among other files)."""
    if folder.suffix == '.app':
        return []
    for probe in folder.glob(PROBE + '*'):              # its own, when a virus scanner held it for a moment
        _try_to_delete(probe)
    own = {name.casefold() for name in OWN_NAMES}
    return sorted(entry.name for entry in os.scandir(folder) if entry.name.casefold() not in own and not entry.name.startswith(PROBE))


def _try_to_delete(file: Path) -> None:
    for _ in range(5):
        try:
            file.unlink(missing_ok=True)
            return
        except OSError:
            time.sleep(0.1)


def cannot_write(copy: Copy) -> str | None:
    """Why ``copy.folder`` cannot be replaced by this user (plain words), or None when it can."""
    if system.IS_MAC and '/AppTranslocation/' in copy.folder.as_posix():
        return texts.TRANSLOCATED
    probe_folder = None
    try:
        if others := _not_the_apps(copy.folder):
            return texts.NOT_ALONE.format(folder=copy.folder, names=', '.join(others[:3]) + ('…' if others[3:] else ''))
        probe_folder = system.temp_folder(WORK_PREFIX, copy.folder.parent)
        inside = copy.folder / f'{PROBE}{uuid.uuid4().hex[:8]}'
        inside.write_bytes(b'')
        _try_to_delete(inside)
    except OSError as error:
        reason = error.strerror or str(error)
        return texts.NOT_WRITABLE.format(folder=copy.folder, reason=reason)
    finally:
        if probe_folder is not None:
            shutil.rmtree(probe_folder, ignore_errors=True)
    return None


# ---------- where releases come from ----------

RETRY_WAITS_S = (2, 5)              # a dropped or timed-out connection is tried again after these waits


class GitHub:
    """The real source: GitHub's API for the list, GitHub's release downloads for the zips (https only, certificates
    checked, size limit: ``app.setup.install.Web``). A connection that fails (no answer, timed out, dropped, cut off,
    a server error) is tried twice more before the update gives up: such drops are usually brief."""

    def __init__(self, log=lambda text: None, waits=RETRY_WAITS_S):
        from app.setup.install import Web       # loaded only now: it brings the internet code along
        self.web = Web()
        self.log = log
        self.waits = tuple(waits)

    def listing(self, cancel=None) -> str:
        return self._again(lambda: self.web.text(releases.RELEASES_API, cancel), cancel)

    def save(self, url: str, path: Path, progress, cancel) -> str:
        if not url.startswith(releases.DOWNLOADS) or urlparse(url).scheme != 'https':
            raise UpdateFailed(texts.NOT_GITHUB.format(url=url))

        def there() -> int:
            return path.stat().st_size if path.exists() else 0
        return self._again(lambda: self.web.save(url, path, progress, cancel, resume=True), cancel, there)     # on from where the last try ended

    def _again(self, attempt, cancel=None, there=lambda: 0):
        """``there()``: how much has come. A try that brought something is none of the three: a line that drops often still gets it all."""
        from app.setup.install import SetupFailed
        waits, tries, last = [*self.waits, None], 0, there()
        while True:
            wait, tries = waits[tries], tries + 1
            try:
                return attempt()
            except SetupFailed as error:
                if not only_the_line(error):            # e.g. 404: no use
                    raise
                if (now := there()) > last:
                    wait, tries, last = waits[0], 1 if len(waits) > 1 else 0, now
                if wait is None:
                    self.log(texts.LOG_GAVE_UP.format(reason=error.reason, tries=tries))
                    raise
                self.log(texts.LOG_RETRY.format(reason=error.reason, seconds=wait))
                until = time.monotonic() + wait
                while time.monotonic() < until:
                    if cancel is not None:
                        cancel.check()
                    time.sleep(0.1)


def only_the_line(error: BaseException) -> bool:
    """Whether it failed because of the connection (or the site's own trouble), so that the same will work at another time."""
    import urllib.error
    cause = error.__cause__
    return bool(getattr(error, 'unreachable', False)) and not (isinstance(cause, urllib.error.HTTPError) and cause.code < 500 and cause.code not in NOT_NOW)


class Folder:
    """Testing only (``SOURCE_ENV``): releases.json and the zips in a folder on this computer, so
    the whole update can be tried without publishing anything. Download addresses are file names in that folder."""

    def __init__(self, folder):
        self.folder = Path(folder)

    def listing(self) -> str:
        return (self.folder / 'releases.json').read_text('utf-8')

    def save(self, url: str, path: Path, progress, cancel) -> str:
        source = self.folder / PurePosixPath(urlparse(url).path).name
        digest, total, done = hashlib.sha256(), source.stat().st_size, 0
        path.unlink(missing_ok=True)
        with open(source, 'rb') as data, open(path, 'xb') as out:
            while piece := data.read(1024 * 1024):
                cancel.check()
                out.write(piece)
                digest.update(piece)
                done += len(piece)
                progress(done, total)
        return digest.hexdigest()


def source(log=lambda text: None):
    """Where releases come from: GitHub, or the test folder named by ``SOURCE_ENV``."""
    folder = os.environ.get(SOURCE_ENV)
    if folder:
        log(texts.LOG_TEST_SOURCE.format(folder=folder))
        return Folder(folder)
    return GitHub(log)


def check(web, current: str, log=lambda text: None) -> releases.Release | None:
    """The newest release for this computer if it is newer than ``current`` (reads the list once)."""
    try:
        found = releases.newest(web.listing(), current, releases.this_system())
    except ValueError as error:
        raise UpdateFailed(texts.NOT_A_LIST) from error
    except OSError as error:
        raise UpdateFailed(str(error)) from error
    if found is None:
        log(texts.LOG_NOTHING_NEWER.format(current=current))
    else:
        log(texts.LOG_CHECKED.format(newest=found.version, current=current))
    return found


# ---------- getting it ready ----------

@dataclass(frozen=True)
class Prepared:
    release: releases.Release
    copy: Copy              # the running app, to be replaced
    work: Path              # the temporary folder next to it
    new: Path               # the checked new copy inside ``work``
    files: str = ''         # its ``fingerprint`` as it was checked ('': it could not be taken)


def _progress(report):
    last = [None]

    def call(done: int, total: int | None):
        mb = done // (1024 * 1024)
        key = int(done * 100 / total) if total else mb
        if key == last[0]:
            return
        last[0] = key
        if total:
            report(done * 85 / total, texts.STEP_DOWNLOADING.format(done=mb, total=max(1, round(total / 1048576))))
        else:
            report(None, texts.STEP_DOWNLOADING_SIZE_UNKNOWN.format(done=mb))
    return call


def unpack_zip(archive: Path, target: Path, top: str, cancel=None) -> Path:
    """Unpack a Windows release zip into ``target``; return its ``top`` folder. Every name must stay inside ``top``
    (no absolute paths, no ``..``) and the whole must stay a sensible size."""
    def bad(problem):
        return UpdateFailed(texts.BAD_ARCHIVE.format(problem=problem))
    try:
        with zipfile.ZipFile(archive) as bundle:
            members = bundle.infolist()
            if sum(m.file_size for m in members) > MAX_UNPACKED:
                raise bad(texts.ARCHIVE_TOO_BIG)
            for member in members:
                name = member.filename.replace('\\', '/')
                parts = PurePosixPath(name).parts
                if (not parts or parts[0] != top or name.startswith('/') or ':' in name
                        or any(part in ('', '.', '..') for part in parts)):
                    raise bad(texts.ARCHIVE_UNSAFE.format(name=member.filename))
            for member in members:
                if cancel is not None:
                    cancel.check()
                destination = target.joinpath(*PurePosixPath(member.filename.replace('\\', '/')).parts)
                if member.is_dir():
                    destination.mkdir(parents=True, exist_ok=True)
                    continue
                destination.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(member) as data, open(destination, 'xb') as out:
                    shutil.copyfileobj(data, out, 1024 * 1024)        # zipfile checks each file's CRC at the end
    except (zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError, EOFError, NotImplementedError) as error:
        raise bad(texts.ARCHIVE_DAMAGED) from error
    return target / top


def unpack_mac(archive: Path, target: Path, cancel) -> Path:
    """Unpack the Mac release zip with ``ditto`` (as Finder does: it keeps the app's links and signature)."""
    from core import proc
    from core.errors import ProcessFailed, ToolMissing, technical
    target.mkdir()
    try:
        proc.run(['/usr/bin/ditto', '-x', '-k', archive, target], cancel=cancel, timeout=600)
    except (ProcessFailed, ToolMissing) as error:
        raise UpdateFailed(texts.UNPACK_FAILED.format(reason=texts.ARCHIVE_DAMAGED), details=technical(error)) from error
    return target / f'{NAME}.app'


def check_signature(app: Path, cancel) -> None:
    """Mac: the new app's signature must be intact (the build is signed ad hoc; this proves nothing in it changed)."""
    from core import proc
    from core.errors import ProcessFailed, ToolMissing, technical
    try:
        result = proc.run(['/usr/bin/codesign', '--verify', '--deep', '--strict', app], cancel=cancel, timeout=300,
                          check=False)
    except (ProcessFailed, ToolMissing) as error:
        raise UpdateFailed(texts.NOT_SIGNED, details=technical(error)) from error
    if result.returncode:
        raise UpdateFailed(texts.NOT_SIGNED, details=(result.stderr or result.stdout).strip()[:300])


def child_env(own_folder: Path | None) -> dict:
    """The environment for a new copy of the app started from this one: without what PyInstaller set up for this
    copy (its folder on PATH, Qt's plugin folder, its ``_PYI``/``_MEI`` notes), so the new copy loads only its own
    files. ``PYINSTALLER_RESET_ENVIRONMENT`` tells the new copy's starter that it is a program of its own."""
    own = str(own_folder) if own_folder else None

    def ours(value: str) -> bool:
        return bool(own) and os.path.normcase(value).startswith(os.path.normcase(own))
    env = {}
    for key, value in os.environ.items():
        if key.upper().startswith(('_PYI', '_MEI')) or key in (SOURCE_ENV, identity.ENV_CHECK):
            continue
        if own and os.pathsep in value:
            value = os.pathsep.join(part for part in value.split(os.pathsep) if not ours(part))
        elif ours(value):
            continue
        env[key] = value
    env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    return env


def start_check(command: list, expected: str, work: Path, own_folder: Path | None, cancel) -> dict:
    """Start the new copy once, off-screen, with temporary settings and its own single-copy name, and require its
    report to say version ``expected`` with every part loaded. Returns the report."""
    from core import proc
    work.mkdir()
    (work / 'settings.json').write_bytes(json.dumps({'output_root': str(work / 'Output')}).encode())
    report = work / 'report.json'
    env = child_env(own_folder)
    env.update({identity.ENV_CONFIG: str(work / 'settings.json'), identity.ENV_CHECK: str(report),
                identity.ENV_INSTANCE: f'{identity.APP_ID}UpdateCheck-{uuid.uuid4().hex[:8]}',
                identity.ENV_MOTION: 'off', 'QT_QPA_PLATFORM': 'offscreen'})
    cancel.check()
    started = time.time()
    try:
        process = hidden.popen([str(part) for part in command], env=env, cwd=str(work), stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, **_OWN_GROUP)
    except OSError as error:
        raise UpdateFailed(texts.CHECK_FAILED.format(problem=error)) from error
    cancel.attach(process)
    try:
        out, err = process.communicate(timeout=CHECK_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        proc.kill_tree(process)
        process.communicate()
        raise UpdateFailed(texts.CHECK_FAILED.format(problem=texts.CHECK_TOO_SLOW.format(seconds=CHECK_TIMEOUT_S)))
    finally:
        cancel.detach(process)
    cancel.check()
    if not report.is_file():
        output = ' '.join((err or out or b'').decode('utf-8', 'replace').split())[-300:]
        raise UpdateFailed(texts.CHECK_FAILED.format(
            problem=texts.CHECK_NO_REPORT.format(code=process.returncode, output=output)))
    data = json.loads(report.read_bytes())
    if data.get('version') != expected:
        raise UpdateFailed(texts.CHECK_FAILED.format(
            problem=texts.CHECK_WRONG_VERSION.format(found=data.get('version'), expected=expected)))
    broken = sorted(data.get('failed') or {})
    if broken or data.get('tool_errors'):
        names = ', '.join(broken) or f'{data.get("tool_errors")} tool page(s)'
        raise UpdateFailed(texts.CHECK_FAILED.format(problem=texts.CHECK_PARTS_MISSING.format(names=names)))
    data['seconds'] = data.get('shown_at', started) - started
    return data


def remove_tree(folder: Path) -> None:
    """Delete one of the update's own temporary folders. On Windows a virus scanner may hold a file that was just
    started for a moment, so it tries a few times; anything left is deleted at a later start (``sweep``)."""
    for _ in range(5):
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            return
        time.sleep(0.4)


def _whose() -> str:
    """This account's settings, as a sign: another account of the computer may use the same app folder."""
    return hashlib.sha256(os.path.normcase(str(settings.config_path())).encode('utf-8', 'surrogatepass')).hexdigest()[:16]


def _hide(folder: Path) -> None:
    """A name with a dot is not hidden on Windows: the folder would lie there beside the app, and be tidied away by hand."""
    if system.IS_WINDOWS:
        import ctypes
        ctypes.windll.kernel32.SetFileAttributesW(str(folder), 0x2)


def _begin(release: releases.Release, copy: Copy, log) -> Path:
    """The temporary folder for this version: the one of a download that was cut off by closing the app, else a new one."""
    if (work := find_begun(release, copy)) is not None:
        for name in ('new', 'check'):
            remove_tree(work / name)
        log(texts.LOG_GOES_ON.format(file=release.file))
        return work
    work = system.temp_folder(WORK_PREFIX, copy.folder.parent)
    _hide(work)
    (work / BEGUN_FILE).write_bytes(json.dumps({'release': dataclasses.asdict(release), 'install': str(copy.folder), 'whose': _whose()}).encode())
    return work


def _check_room(release: releases.Release, folder: Path, there: int = 0) -> None:
    """Before anything is downloaded, not after an hour. ``there``: so much of it takes up room already."""
    try:
        free = shutil.disk_usage(folder).free
    except OSError:                         # a drive that does not say: writing will tell
        return
    needed = release.size * (1 + UNPACKED) + SPARE - there
    if free < needed:
        raise NoRoom(texts.NO_ROOM.format(needed=words.size(needed), free=words.size(free)))


def _download(release: releases.Release, archive: Path, web, cancel, report, log) -> None:
    """The whole download, compared with GitHub's checksum. What an earlier start left is only used if all of it is right in the end."""
    before = archive.stat().st_size if archive.exists() else 0
    if before and before == release.size:                                   # it was closed after the download
        actual = file_sha256(archive, cancel)
        if actual == release.sha256.lower():
            return
        archive.unlink()
        before = 0
    elif before > release.size > 0:
        archive.unlink()
        before = 0
    report(None, texts.STEP_CONNECTING)                                     # until the first piece has come
    log(texts.LOG_SOURCE.format(file=release.file, url=release.url))
    actual = web.save(release.url, archive, _progress(report), cancel)
    report(86, texts.STEP_CHECKING)
    if actual.lower() != release.sha256.lower() and before:                 # the part from before was no part of it: once from the start
        log(texts.LOG_FROM_THE_START.format(file=release.file))
        archive.unlink(missing_ok=True)
        report(None, texts.STEP_CONNECTING)
        actual = web.save(release.url, archive, _progress(report), cancel)
        report(86, texts.STEP_CHECKING)
    if actual.lower() != release.sha256.lower():
        raise UpdateFailed(texts.BAD_CHECKSUM.format(file=release.file))


def prepare(release: releases.Release, copy: Copy, *, web, cancel, report=lambda progress, message=None: None,
            log=lambda text: None, keep=lambda error: False) -> Prepared:
    """Download, check, unpack and test ``release`` next to ``copy``. Raises UpdateFailed (or Cancelled); then the
    temporary folder is gone again. ``keep(error)``: asked when it was cancelled or failed, whether what has been
    downloaded stays for another time (the app closes, there is no internet just now)."""
    if not release.sha256:
        raise UpdateFailed(texts.NO_CHECKSUM.format(file=release.file))
    begun = find_begun(release, copy)
    _check_room(release, copy.folder.parent, (begun / ARCHIVE).stat().st_size if begun else 0)
    work = _begin(release, copy, log)
    try:
        archive = work / ARCHIVE
        _download(release, archive, web, cancel, report, log)
        log(texts.LOG_CHECKSUM_OK.format(file=release.file, sha256=release.sha256))
        cancel.check()
        report(88, texts.STEP_UNPACKING)
        if copy.folder.suffix == '.app':
            new = unpack_mac(archive, work / 'new', cancel)
        else:
            new = unpack_zip(archive, work / 'new', NAME, cancel)
        if not program_in(new).is_file():
            raise UpdateFailed(texts.BAD_ARCHIVE.format(problem=texts.ARCHIVE_NO_APP.format(
                name=program_in(new).relative_to(work / 'new').as_posix())))
        cancel.check()
        if new.suffix == '.app':
            check_signature(new, cancel)
            log(texts.LOG_SIGNATURE_OK)
        report(93, texts.STEP_TESTING)
        result = start_check([program_in(new)], release.version, work / 'check', copy.folder, cancel)
        log(texts.LOG_TEST_OK.format(version=release.version, modules=len(result.get('imported') or []),
                                     seconds=result['seconds']))
        remove_tree(work / 'check')
        ready = remember(Prepared(release, copy, work, new), cancel, log)
        for name in (ARCHIVE, BEGUN_FILE):              # not before: closed until here, the next start need not download it again
            _try_to_delete(work / name)
        log(texts.LOG_READY.format(version=release.version, folder=new))
        report(100, texts.STEP_READY)
        return ready
    except BaseException as error:
        if not (keep(error) and (work / ARCHIVE).is_file()):
            remove_tree(work)
        if isinstance(error, OSError) and (getattr(error, 'winerror', None) in (112, 39) or error.errno == errno.ENOSPC):
            raise NoRoom(texts.DRIVE_FULL) from error       # something else filled it meanwhile: no reason to give this version up
        raise


def find_begun(release: releases.Release, copy: Copy) -> Path | None:
    """The folder with a download of exactly ``release`` for ``copy`` that closing the app cut off, or None."""
    try:
        folders = sorted(p for p in copy.folder.parent.iterdir() if p.name.startswith(WORK_PREFIX))
    except OSError:
        return None
    for work in folders:
        try:
            if work.is_symlink() or any(os.path.lexists(work / name) for name in ('old', 'failed', 'started', READY_FILE)) \
                    or (work / 'new').is_symlink() or os.path.isjunction(work / 'new') \
                    or (work / ARCHIVE).is_symlink() or not (work / ARCHIVE).is_file():
                continue
            note = json.loads((work / BEGUN_FILE).read_bytes())
            made = note['release']
            if note['install'] == str(copy.folder) and note['whose'] == _whose() \
                    and (made['version'], made['sha256'], made['url']) == (release.version, release.sha256, release.url):
                return work
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            pass                                        # no note, or not one of ours
    return None


def fingerprint(folder: Path, cancel=None) -> str:
    """One SHA-256 over every file, link and folder name in ``folder`` and every file's contents."""
    whole = hashlib.sha256()
    for path in sorted(folder.rglob('*'), key=lambda p: p.relative_to(folder).as_posix()):
        if cancel is not None:
            cancel.check()
        if path.is_symlink():                           # the Mac app holds links: where they point is what counts
            kind = ['link', os.readlink(path)]
        elif path.is_dir():
            kind = ['folder']
        else:
            with open(path, 'rb') as data:
                kind = ['file', hashlib.file_digest(data, 'sha256').hexdigest(), path.stat().st_mode & 0o111]
        whole.update(json.dumps([path.relative_to(folder).as_posix(), *kind]).encode() + b'\n')
    return whole.hexdigest()


def remember(ready: Prepared, cancel=None, log=lambda text: None) -> Prepared:
    """Note in the temporary folder that ``ready`` passed every check. Without the note the update still works now;
    only a later start would have to download it again. The same again, with the fingerprint."""
    try:
        ready = dataclasses.replace(ready, files=fingerprint(ready.new, cancel))
        note = {'release': dataclasses.asdict(ready.release), 'install': str(ready.copy.folder), 'files': ready.files, 'whose': _whose()}
        (ready.work / READY_FILE).write_bytes(json.dumps(note).encode())
    except OSError as error:
        log(texts.LOG_NOT_REMEMBERED.format(reason=error))
    return ready


def still_ready(ready: Prepared) -> bool:
    """Whether the new copy is exactly what was tested: it may have waited for weeks. Reads all its files; OSError when one of them is in use."""
    end = time.monotonic() + LOCKED_FOR_S
    while True:
        try:
            return program_in(ready.new).is_file() and (not ready.files or fingerprint(ready.new) == ready.files)
        except (FileNotFoundError, NotADirectoryError):
            return False
        except OSError:                                 # a virus scanner is just looking at it
            if time.monotonic() > end:
                raise
            time.sleep(0.2)


def drop(work: Path) -> None:
    """A version that was made ready and is not wanted any more; another account's own one stays."""
    if not _is_anothers(work):
        remove_tree(work)


def find_ready(release: releases.Release, copy: Copy, busy=lambda: False, log=lambda text: None) -> Prepared | None:
    """``release`` as an earlier session made it ready next to ``copy`` (Later was chosen, or the app was closed), or
    None. Strict, because the start-up test is not run again: made for this very app folder and download (version and
    checksum), never touched by a finishing step that got as far as moving folders, and not one file changed since."""
    if busy():
        return None
    try:
        folders = sorted(p for p in copy.folder.parent.iterdir() if p.name.startswith(WORK_PREFIX))
    except OSError:
        return None
    for work in folders:
        try:
            if work.is_symlink() or any((work / name).exists() for name in ('old', 'failed', 'started')):
                continue
            note = json.loads((work / READY_FILE).read_bytes())
            made = note['release']
            if (note['install'] != str(copy.folder) or not release.sha256 or made['version'] != release.version
                    or made['sha256'] != release.sha256):
                continue
            new = work / 'new' / (f'{NAME}.app' if copy.folder.suffix == '.app' else NAME)
            if program_in(new).is_file() and fingerprint(new) == note['files']:
                log(texts.LOG_READY_EARLIER.format(version=release.version, folder=new))
                return Prepared(release, copy, work, new, note['files'])
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            pass                                        # no note, or not one of ours: as if it were not there
        else:
            log(texts.LOG_READY_CHANGED.format(version=release.version, folder=work))
    return None


def _is_anothers(work: Path) -> bool:
    """Whether another account of this computer is getting an update ready there, or has."""
    for name in (READY_FILE, BEGUN_FILE):
        try:
            return json.loads((work / name).read_bytes()).get('whose', _whose()) != _whose()
        except (OSError, ValueError, AttributeError, RecursionError):
            continue
    return False


def sweep(copy: Copy, keep: Path | None = None, begun: releases.Release | None = None, busy=lambda: False, log=lambda text: None) -> list[Path]:
    """Delete temporary update folders left next to the app (an update that was not finished, or an old copy the
    finishing step could not delete). Never while a finishing step may still be working (``busy``), never ``keep``
    (this session's prepared update), never the download of ``begun`` that is to go on, never a folder younger than
    ``LEFTOVER_AFTER_S``."""
    if busy():
        return []
    goes_on = find_begun(begun, copy) if begun is not None else None
    removed, now = [], time.time()
    try:
        leftovers = [p for p in copy.folder.parent.iterdir() if p.name.startswith(WORK_PREFIX)]
    except OSError:
        return []
    for leftover in leftovers:
        try:
            if (not leftover.is_dir() or leftover.is_symlink() or (leftover / MOVING).exists() or (keep and leftover == keep) or leftover == goes_on
                    or -LEFTOVER_AFTER_S < (age := now - leftover.stat().st_mtime) < LEFTOVER_AFTER_S     # (not one from the future)
                    or age < OTHERS_FOR_S and _is_anothers(leftover)):
                continue
        except OSError:
            continue
        remove_tree(leftover)
        if not leftover.exists():
            removed.append(leftover)
            log(texts.LOG_SWEPT.format(folder=leftover))
    return removed
