"""Finding media files and reading what is in them with ffprobe (read-only)."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from . import proc, texts
from .errors import MediaError
from .identity import HIDDEN_PREFIXES

# File types picked up when a folder is added, and offered in "Open with" (a file added by itself is always tried).
VIDEO = frozenset('.mp4 .m4v .mov .mkv .webm .avi .wmv .asf .flv .f4v .3gp .3g2 .ts .m2ts .mts .mpg .mpeg .m2v .vob .ogv '
                  '.mxf .divx'.split())
AUDIO = frozenset('.mp3 .m4a .m4b .aac .flac .ogg .oga .opus .wav .aif .aiff .aifc .wma .wv .ape .ac3 .eac3 .dts .mka '
                  '.caf .amr .au .w64 .mp2 .tta'.split())
IMAGE = frozenset('.png .jpg .jpeg .webp .bmp .gif .tif .tiff .heic .heif .avif'.split())
_KINDS = {'video': VIDEO, 'audio': AUDIO, 'image': IMAGE}


def suffixes_of(kinds) -> frozenset[str]:
    """The file types of these kinds ('video', 'audio', 'image'), as ``ToolSpec.accepts`` names them."""
    return frozenset().union(*(_KINDS[kind] for kind in kinds))


def kind_of(path) -> str | None:
    """'video', 'audio' or 'image' by the file's type; None for anything else."""
    suffix = os.path.splitext(str(path))[1].lower()
    return next((kind for kind, suffixes in _KINDS.items() if suffix in suffixes), None)


def folder_files(path, suffixes) -> tuple[Path, list[Path]]:
    """An added folder, resolved, and the files inside it at any depth whose extension is in ``suffixes``
    (Mac ``._`` copies and hidden work files (``identity.HIDDEN_PREFIXES``) left out), sorted by path, each as a full resolved path.

    The folder is resolved once and the names found are joined to it: ``Path.resolve()`` on every file was
    ~70 % of the time on Windows. A file that is itself a link is still resolved on its own, and a Windows
    junction is entered by its real path (as resolving each file did). Like ``Path.rglob('*')``, linked folders are not
    entered and folders that can't be read are skipped."""
    folder = Path(path).resolve()
    found = []
    pending = [str(folder)]
    junctions = {os.path.normcase(str(folder))}
    while pending:
        try:
            with os.scandir(pending.pop()) as entries:
                for entry in entries:
                    if entry.name.startswith(HIDDEN_PREFIXES):      # temporary files and folders of this app and its sibling
                        continue
                    try:
                        if entry.is_junction():
                            real = str(Path(entry.path).resolve())
                            if os.path.normcase(real) not in junctions:      # one that loops back is entered once
                                junctions.add(os.path.normcase(real))
                                pending.append(real)
                        elif entry.is_dir(follow_symlinks=False):
                            pending.append(entry.path)
                        elif (not entry.name.startswith('._')
                              and os.path.splitext(entry.name)[1].lower() in suffixes and entry.is_file()):
                            found.append(Path(entry.path).resolve() if entry.is_symlink() else Path(entry.path))
                    except OSError:
                        continue
        except OSError:
            continue
    found.sort(key=lambda p: str(p).casefold())
    return folder, found


def _same_file(a: Path, b: Path) -> bool:
    """For two paths that differ at most in capitals: "Maße.mp4" and "Masse.mp4" look alike that way but are two files."""
    if os.path.normcase(a) == os.path.normcase(b):
        return True
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


class Places:
    """Files (with something about each) found again by their place, also when it is written with other capitals."""

    def __init__(self, files=()):
        self._alike: dict[str, list[tuple]] = {}
        for path, value in files:
            self.add(path, value)

    def add(self, path, value=True):
        self._alike.setdefault(str(path).casefold(), []).append((path, value))

    def get(self, path):
        return next((value for other, value in self._alike.get(str(path).casefold(), ()) if _same_file(path, other)), None)

    def __contains__(self, path) -> bool:
        return self.get(path) is not None


def collect(paths, kinds=('video',)) -> tuple[list[Path], list[str]]:
    """Files as given (each once), plus the files of these ``kinds`` inside folders at any depth. Also returns what could
    not be found, as words for the user."""
    suffixes = suffixes_of(kinds)
    files, skipped, seen = [], [], Places()
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            found = folder_files(path, suffixes)[1]
        elif path.is_file():
            found = [path.resolve()]
        else:
            skipped.append(texts.MEDIA_NOT_FOUND.format(name=path.name))
            continue
        for resolved in found:
            if resolved not in seen:
                seen.add(resolved)
                files.append(resolved)
    return files, skipped


# How ffprobe says that a file holds no audio or video it can make out, and the memory address it puts before its lines.
_NOT_MEDIA = ('Invalid data found when processing input', 'moov atom not found', 'End of file')
_ADDRESS = re.compile(r'\[[^\]\n]* @ [0-9a-fA-Fx]+\]\s*')


def _probe(path, chapters: bool, cancel, level: str) -> tuple[dict, str]:
    """ffprobe's streams and format as JSON, and what it wrote to stderr at ``level``."""
    path = Path(path)
    if not path.is_file():
        raise MediaError(texts.MEDIA_NOT_A_FILE.format(path=path))
    args = [proc.exe('ffprobe'), '-v', level, '-protocol_whitelist', 'file,pipe',
            '-show_format', '-show_streams']
    if chapters:
        args.append('-show_chapters')
    result = proc.run(args + ['-of', 'json', str(path)], cancel=cancel, check=False)
    if result.returncode:
        if not path.stat().st_size:
            raise MediaError(texts.MEDIA_EMPTY.format(name=path.name))
        if any(sign in result.stderr for sign in _NOT_MEDIA):
            raise MediaError(texts.MEDIA_NOT_MEDIA.format(name=path.name))
        reason = _ADDRESS.sub('', result.stderr).strip()[-400:]
        raise MediaError(texts.MEDIA_FFPROBE_FAILED.format(name=path.name, reason=reason))
    try:
        return json.loads(result.stdout or '{}'), result.stderr
    except ValueError as error:
        raise MediaError(texts.MEDIA_FFPROBE_UNREADABLE.format(name=path.name)) from error


def probe(path, *, chapters: bool = False, cancel=None) -> dict:
    return _probe(path, chapters, cancel, 'error')[0]


def _signature(path) -> tuple[int, ...]:
    stat = Path(path).stat()
    return stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino


@dataclass(frozen=True)
class SourceProbe:
    """A source file as ffprobe read it (``info``: as ``probe`` returns it), plus whether ffprobe only guessed the
    length from the bitrate, and the file's size, times and file ID from just before it was read.

    Made once when a file is added to Convert and reused when it is converted, but only while ``current`` says the
    file is unchanged (each program start costs ~50 ms on Windows)."""
    info: dict
    length_guessed: bool
    signature: tuple[int, ...]

    def current(self, path) -> bool:
        try:
            return _signature(path) == self.signature
        except OSError:
            return False

    def stated_length(self, stream_index: int | None = None) -> float | None:
        """See ``stated_length``: the same answer, without running ffprobe again."""
        return None if self.length_guessed else _stated(self.info, stream_index)


def probe_source(path, *, cancel=None) -> SourceProbe:
    """``probe`` with the chapters and ffprobe's warnings, so the stated length can be taken from the same run."""
    signature = _signature(path) if Path(path).is_file() else ()
    info, stderr = _probe(path, True, cancel, 'warning')
    return SourceProbe(info, _GUESSED in stderr.lower(), signature)


def audio_streams(info: dict) -> list[dict]:
    return [s for s in info.get('streams', []) if s.get('codec_type') == 'audio']


def cover_streams(info: dict) -> list[dict]:
    return [s for s in info.get('streams', []) if (s.get('disposition') or {}).get('attached_pic')]


def duration(info: dict) -> float | None:
    for value in ((info.get('format') or {}).get('duration'),
                  *(s.get('duration') for s in audio_streams(info))):
        try:
            if value is not None and float(value) > 0:
                return float(value)
        except (TypeError, ValueError):
            continue
    return None


# What ffprobe says (at -v warning) when it only guessed a file's length from its bitrate.
_GUESSED = 'estimating duration from bitrate'


def _stated(info: dict, stream_index: int | None) -> float | None:
    values = [s.get('duration') for s in info.get('streams', []) if s.get('index') == stream_index]
    values.append((info.get('format') or {}).get('duration'))
    for value in values:
        try:
            if value is not None and float(value) > 0:
                return float(value)
        except (TypeError, ValueError):
            continue
    return None


def stated_length(path, stream_index: int | None = None, cancel=None) -> float | None:
    """The length in seconds the file says it has (that audio stream's, else the whole file's).

    None when unknown, or when ffprobe only guessed it from the bitrate (raw AAC, MP3 without a
    length header): such a guess can be seconds off, so it can't prove anything is missing.
    ``SourceProbe.stated_length`` gives the same answer from a probe already made."""
    result = proc.run([proc.exe('ffprobe'), '-v', 'warning', '-protocol_whitelist', 'file,pipe',
                       '-show_entries', 'stream=index,duration:format=duration', '-of', 'json', str(path)],
                      cancel=cancel, check=False)
    if result.returncode or _GUESSED in result.stderr.lower():
        return None
    try:
        info = json.loads(result.stdout or '{}')
    except ValueError:
        return None
    return _stated(info, stream_index)
