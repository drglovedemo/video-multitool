"""Whisper on this computer: which files it needs, fetching them once the person has agreed, and taking them away again. No Qt.

Fixed versions only, from the projects' own pages, each checked against the SHA-256 written here:
- the programs of whisper.cpp (MIT): on Windows its official build. On a Mac the app brings them along, built from the same version by
  ``packager/whisper_mac.py``, because the project offers none ready to use there;
- a Whisper model (MIT) and the silence detector Silero (MIT), as files for whisper.cpp.

They live in a ``speech`` folder beside settings.json. Everything is fetched into a hidden folder in there, checked, tried out, and only
then moved to its place: a stopped or broken download leaves nothing behind.
"""
from __future__ import annotations

import hashlib
import http.client
import os
import shutil
import ssl
import tempfile
import threading
import time
import urllib.error
import zipfile
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path, PurePosixPath
from urllib.parse import urljoin, urlparse

from core import identity, proc, settings, system, web
from core.errors import MultitoolError, any_file_problem

from . import texts

VERSION = 'v1.9.6'
BUILD = 'b5907'                         # the same source, as whisper.cpp numbers its builds
WHISPER, DETECTOR = 'whisper-cli', 'whisper-vad-speech-segments'
WORK = '.fetching-'
CHUNK = 256 * 1024
WAIT = 30                               # seconds without an answer: the connection counts as lost
SPARE = 50 * 1024 * 1024                # free space beyond the files themselves
MAC_PROGRAMS = Path(__file__).with_name('mac')
# What the programs need from Microsoft's C++ runtime. Not every computer has it; Qt brings a copy.
_fetching = threading.Lock()            # one at a time: the setup window and "Write from speech" may both ask for it
_RUNTIME = ('msvcp140.dll', 'vcruntime140.dll', 'vcruntime140_1.dll')


@dataclass(frozen=True)
class File:
    name: str                           # as it is kept; for the programs the folder they are unpacked into
    url: str
    size: int
    sha256: str
    exact: str = ''                     # models: what whisper-cli calls it when it works out the time of each word


_MODELS = 'https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/'
MODELS = {
    'small': File('ggml-small-q5_1.bin', _MODELS + 'ggml-small-q5_1.bin', 190085487,
                  'ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb', 'small'),
    'turbo': File('ggml-large-v3-turbo-q5_0.bin', _MODELS + 'ggml-large-v3-turbo-q5_0.bin', 574041195,
                  '394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2', 'large.v3.turbo')}
SILENCE = File('ggml-silero-v6.2.0.bin',
               'https://huggingface.co/ggml-org/whisper-vad/resolve/9ffd54a1e1ee413ddf265af9913beaf518d1639b/ggml-silero-v6.2.0.bin', 885098,
               '2aa269b785eeb53a82983a20501ddf7c1d9c48e33ab63a41391ac6c9f7fb6987')
WINDOWS = File(f'whisper-{BUILD}', f'https://github.com/ggml-org/whisper.cpp/releases/download/{BUILD}/whisper-bin-x64.zip', 9168428,
               'ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b')


@dataclass(frozen=True)
class Programs:
    whisper: Path
    detector: Path
    model: Path
    silence: Path
    exact: str


class EngineProblem(MultitoolError):
    """Whisper could not be fetched or started. The sentence says why; nothing was left behind. ``detail`` is for the log."""

    def __init__(self, message: str, detail: str = ''):
        super().__init__(message)
        self.detail = detail


def folder() -> Path:
    return settings.config_path().parent / 'speech'


def _programs() -> Path:
    return folder() / WINDOWS.name if system.IS_WINDOWS else MAC_PROGRAMS


def _exe(name: str) -> Path:
    return _programs() / (f'{name}.exe' if system.IS_WINDOWS else name)


def _has_programs() -> bool:
    return all(_exe(name).is_file() for name in (WHISPER, DETECTOR))


def can_run() -> bool:
    """Is there a Whisper for this computer at all? Not on a Mac whose copy of the app came without the programs."""
    return system.IS_WINDOWS or _has_programs()


def _there(file: File) -> bool:
    try:
        return (folder() / file.name).stat().st_size == file.size
    except OSError:
        return False


def missing(model: str) -> tuple[File, ...]:
    """What has to be fetched before ``model`` can be used. Fast: the page asks this on the window's thread."""
    found = [file for file in (MODELS[model], SILENCE) if not _there(file)]
    if system.IS_WINDOWS and not _has_programs():
        found.append(WINDOWS)
    return tuple(found)


def ready(model: str) -> Programs:
    if not can_run() or missing(model):
        raise EngineProblem(texts.NOT_FETCHED)
    return Programs(_exe(WHISPER), _exe(DETECTOR), folder() / MODELS[model].name, folder() / SILENCE.name, MODELS[model].exact)


def models() -> tuple[str, ...]:
    """The models that are here."""
    return tuple(name for name, file in MODELS.items() if _there(file))


def size() -> int:
    """Bytes in the folder, for "Remove"."""
    try:
        return sum(path.stat().st_size for path in folder().rglob('*') if path.is_file())
    except OSError:
        return 0


# ----- taking away -----

def remove(model: str | None = None) -> None:
    """One model, or everything (also when no other model is left)."""
    if _fetching.locked():
        raise EngineProblem(texts.FETCHING_NOW)
    others = [name for name in models() if name != model]
    try:
        if model is not None and others:
            (folder() / MODELS[model].name).unlink(missing_ok=True)
        elif folder().exists():
            _clear(folder())
    except OSError as error:
        raise any_file_problem(error) from error


def _clear(place: Path) -> None:
    """Delete one of this file's own folders. A virus scanner may hold a program that just ran for a moment."""
    for attempt in range(5):
        try:
            shutil.rmtree(place)
            return
        except FileNotFoundError:
            return
        except OSError:
            if attempt == 4:
                raise
            time.sleep(0.4)


# ----- fetching -----

class _SecureOnly(web.Redirects):
    """Hugging Face and GitHub both send downloads on to another server: only over https."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlparse(urljoin(req.full_url, newurl)).scheme != 'https':
            raise urllib.error.URLError('not https')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url: str, cancel=None):
    """The answer to a request, which can be cancelled while it waits. It says nothing about the person or their files. Tests put a stand-in here."""
    return web.opener(_SecureOnly()).open(web.Request(url, agent=identity.FILE_NAME, cancel=cancel), timeout=WAIT)


def fetch(model: str, *, progress=None, cancel=None, log=None) -> None:
    """Fetch what ``model`` still needs. ``progress(percent)``. All or nothing. While another one runs this one waits: it may
    bring the same files."""
    while not _fetching.acquire(timeout=0.2):
        if cancel:
            cancel.check()
    try:
        _fetch(model, progress, cancel, log)
    except EngineProblem as error:
        if log and error.detail:
            log(error.detail)
        raise
    finally:
        _fetching.release()


def _fetch(model: str, progress, cancel, log) -> None:
    files = missing(model)
    if not files:
        return
    tell = progress or (lambda percent: None)
    total, before = sum(file.size for file in files), 0
    try:
        folder().mkdir(parents=True, exist_ok=True)
        for old in folder().glob(WORK + '*'):               # the app or the computer was switched off during a download
            shutil.rmtree(old, ignore_errors=True)
        if shutil.disk_usage(folder()).free < total + SPARE:
            raise EngineProblem(texts.NO_ROOM.format(size=round((total + SPARE) / 1e6)))
        work = Path(tempfile.mkdtemp(prefix=WORK, dir=folder()))
    except OSError as error:
        raise any_file_problem(error) from error
    moved: list[Path] = []
    try:
        for file in files:
            _save(file, work / file.name, lambda done, start=before: tell(98 * (start + done) / total), cancel)
            before += file.size
        for file in files:
            if file is WINDOWS:
                _unpack(work, file)
        if cancel:
            cancel.check()
        for file in files:
            target = folder() / file.name
            if target.is_dir():
                _clear(target)                              # half a folder: something in it was deleted
            os.replace(work / file.name, target)
            moved.append(target)
        tell(100)
    except BaseException as error:
        for target in moved:
            _clear(target) if target.is_dir() else target.unlink(missing_ok=True)
        if isinstance(error, OSError):
            raise any_file_problem(error) from error
        raise
    finally:
        shutil.rmtree(work, ignore_errors=True)
        if not any(folder().iterdir()):
            folder().rmdir()
    if log:
        log(f'Speech: fetched {len(files)} files')


def _save(file: File, path: Path, tell, cancel) -> None:
    host = urlparse(file.url).hostname
    digest, done = hashlib.sha256(), 0
    try:
        with _open(file.url, cancel) as answer, open(path, 'xb') as out:
            read = getattr(answer, 'read1', answer.read)        # what has come, not a whole piece: a slow line says something too
            while piece := read(CHUNK):
                if cancel:
                    cancel.check()
                done += len(piece)
                if done > file.size:
                    raise EngineProblem(texts.WRONG_FILE, f'{host}: {file.name} is larger than {file.size} bytes')
                out.write(piece)
                digest.update(piece)
                tell(done)
    except urllib.error.HTTPError as error:
        raise EngineProblem(texts.REFUSED, f'{host}: {file.name}: answer {error.code}') from error
    except (urllib.error.URLError, ssl.SSLError, ConnectionError, TimeoutError, http.client.HTTPException) as error:
        raise EngineProblem(texts.NOT_REACHED, f'{host}: {file.name}: {error!r}') from error
    if done < file.size:
        raise EngineProblem(texts.NOT_REACHED, f'{host}: {file.name} ended after {done} of {file.size} bytes')
    if digest.hexdigest() != file.sha256:
        raise EngineProblem(texts.WRONG_FILE, f'{host}: {file.name} has another SHA-256: {digest.hexdigest()}')


def _wanted(name: str) -> bool:
    return name in (f'{WHISPER}.exe', f'{DETECTOR}.exe', 'whisper.dll') or name.startswith('ggml') and name.endswith('.dll')


def _unpack(work: Path, file: File) -> None:
    """The archive gives way to a folder with only the programs that are used. No path of the archive reaches the disk."""
    archive, place = work / 'programs.zip', work / file.name
    os.rename(place, archive)
    place.mkdir()
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            name = PurePosixPath(member.filename.replace('\\', '/')).name
            if _wanted(name):
                with bundle.open(member) as source, open(place / name, 'xb') as out:
                    shutil.copyfileobj(source, out, CHUNK)
    for name in _RUNTIME:
        if (found := _runtime(name)) is not None:
            shutil.copyfile(found, place / name)
    for name in (WHISPER, DETECTOR):
        result = proc.run([place / f'{name}.exe', '--help'], timeout=120, check=False)
        if result.returncode or 'usage' not in result.stdout + result.stderr:
            raise EngineProblem(texts.DOES_NOT_START, f'{name}: exit code {result.returncode}: {result.stderr.strip()[-400:]}')


def _runtime(name: str) -> Path | None:
    found = find_spec('PySide6')
    if found is None or not found.origin:
        return None
    qt = Path(found.origin).parent
    return next((path for path in (qt / name, qt.parent / name) if path.is_file()), None)
