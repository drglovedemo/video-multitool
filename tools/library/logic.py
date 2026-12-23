"""The list behind the page: which videos the chosen folders hold and what each one says about itself. No Qt.

What was read is kept in ``library.json`` beside the settings, so that thousands of files are there at once the next time; a file
that has changed is read again. The file is only a memory: without it everything is read anew.
"""
from __future__ import annotations

import json
import os
import re
import threading
import unicodedata
from dataclasses import asdict, dataclass, field, fields
from functools import cached_property, lru_cache
from pathlib import Path

from core import media, parallel, settings, tags
from core.errors import Cancelled, MultitoolError, any_file_problem

from . import texts

DEFAULTS = {'places': []}
KNOWN_FILE = 'library.json'
VERSION = 1
AT_ONCE = 4                 # files read at the same time


def key_of(path) -> str:
    return os.path.normcase(str(path))


@dataclass
class Video:
    """One line of the list."""
    path: Path
    size: int = 0
    changed: int = 0                # when the file was last changed (ns)
    ready: bool = False             # its details have been read
    away: bool = False              # its folder or drive is not there now
    problem: str = ''               # why it cannot be read
    title: str = ''
    year: str = ''
    show: str = ''
    season: int | None = None
    episode: int | None = None
    cover: bool = False
    seconds: float | None = None
    codec: str = ''
    words: str = field(default='', repr=False, compare=False)       # what the search looks through

    @cached_property
    def key(self) -> str:
        """The same for every way to write the path, so it stays right when ``look`` finds the file in other capitals."""
        return key_of(self.path)

    @property
    def name(self) -> str:
        """What the list calls it: its title, else its file name."""
        return self.title or self.path.stem


KEPT = tuple(each.name for each in fields(Video) if each.name not in ('path', 'ready', 'away', 'problem', 'words'))


# ----- what was read before -----

class Known:
    """``library.json``: {path: what was read}. Read and written in the background only."""

    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else settings.current().path.with_name(KNOWN_FILE)
        self._lock = threading.Lock()

    def load(self) -> dict[str, Video]:
        """Damaged, from a newer version or not there: nothing is known, and all is read again."""
        try:
            saved = json.loads(self.path.read_text('utf-8'))
            if saved['version'] != VERSION:
                return {}
            found = {}
            for path, values in saved['videos'].items():
                video = Video(Path(path), ready=True, **{name: values[name] for name in KEPT})
                if _sane(video):
                    found[video.key] = video
            return found
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return {}

    def save(self, videos) -> bool:
        data = {'version': VERSION, 'videos': {str(video.path): {name: value for name, value in asdict(video).items() if name in KEPT}
                                               for video in videos if video.ready and not video.problem}}
        with self._lock:
            temp = self.path.with_suffix('.tmp')
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                temp.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), 'utf-8')
                os.replace(temp, self.path)
                return True
            except (OSError, ValueError):       # ValueError: a name that is no text; next time they are read again
                return False


def _sane(video: Video) -> bool:
    return (all(type(getattr(video, name)) is str for name in ('title', 'year', 'show', 'codec'))
            and all(type(getattr(video, name)) is int for name in ('size', 'changed'))
            and all(getattr(video, name) is None or type(getattr(video, name)) is int for name in ('season', 'episode'))
            and (video.seconds is None or type(video.seconds) in (int, float)) and type(video.cover) is bool)


# ----- the folders -----

def usable_places(saved) -> list[str]:
    return [place for place in saved if isinstance(place, str) and place.strip()] if isinstance(saved, list) else []


def is_inside(path, folder) -> bool:
    path, folder = key_of(path), key_of(folder)
    return path == folder or path.startswith(folder.rstrip('\\/') + os.sep)


def with_places(places: list[str], added) -> tuple[list[str], list[str]]:
    """The folders (or single files) with these added: (all, the new ones). One inside another counts once."""
    result, fresh = list(places), []
    for path in added:
        path = str(path)
        if any(is_inside(path, place) for place in result):
            continue
        result = [place for place in result if not is_inside(place, path)] + [path]
        fresh = [place for place in fresh if place in result] + [path]
    return result, fresh


def look(places, known: dict[str, Video], cancel=None) -> tuple[list[Video], list[str]]:
    """The videos in these folders, in their order, and the folders that are not there. What has not changed since it was read is
    taken from ``known``; the videos of a folder that is away stay listed as they were."""
    videos, missing, seen = [], [], set()
    for place in places:
        if cancel is not None:
            cancel.check()
        if not os.path.exists(place):
            missing.append(place)
            found = [video for video in known.values() if is_inside(video.path, place)]
            for video in sorted(found, key=lambda video: str(video.path).casefold()):
                if video.key not in seen:
                    seen.add(video.key)
                    video.away = True
                    videos.append(video)
            continue
        paths = media.folder_files(place, media.VIDEO)[1] if os.path.isdir(place) else [Path(place)]
        for path in paths:
            if (key := key_of(path)) in seen:
                continue
            seen.add(key)
            try:
                stat = os.stat(path)
            except OSError:                     # gone since the folder was read
                continue
            old = known.get(key)
            if old is not None and old.ready and not old.problem and (old.size, old.changed) == (stat.st_size, stat.st_mtime_ns):
                old.path, old.away = path, False
                videos.append(old)
            else:
                videos.append(Video(path, stat.st_size, stat.st_mtime_ns))
    return videos, missing


# ----- one file -----

def details_of(clip) -> tuple[tags.Details, bool]:
    """The details, and whether this app reads them itself. Else, where the file is built in an unusual way or of another kind,
    they are ffprobe's."""
    if tags.family(clip.path):
        try:
            return tags.read(clip.path), True
        except MultitoolError:
            pass
    return tags.from_clip(clip), False


def read_video(path, cancel=None) -> Video:
    """A line of the list, read from the file. A file that cannot be read says why in ``problem``."""
    path, video = Path(path), Video(Path(path), ready=True)
    try:
        stat = os.stat(path)
        video.size, video.changed = stat.st_size, stat.st_mtime_ns
        clip = media.read(path, cancel=cancel)
        if clip.video is None:
            video.problem = texts.NO_PICTURE
        details, own = details_of(clip)
        video.title, video.year, video.show = details.title, details.year, details.show
        video.season, video.episode = details.season, details.episode
        video.cover = details.cover is not None if own else bool(clip.covers)
        video.seconds, video.codec = clip.seconds, clip.video.codec if clip.video else ''
    except Cancelled:
        raise
    except MultitoolError as error:
        video.problem = str(error)
    except OSError as error:
        video.problem = str(any_file_problem(error))
    return video


def read_all(videos, tell, cancel):
    """Read these files, four at a time; ``tell(video)`` for each, from several threads."""
    parallel.run_all(lambda _number, video: tell(read_video(video.path, cancel)), videos, workers=AT_ONCE, cancel=cancel)
    cancel.check()


# ----- searching and sorting -----

def plain(text: str) -> str:
    """Without capitals and accents: "Canción" is found with "cancion"."""
    return ''.join(sign for sign in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(sign))


def matches(video: Video, wanted: str) -> bool:
    """Every word of the search is somewhere in its title, show, year, codec, file name or folder."""
    if not video.words:
        from .plays import codec_name
        video.words = plain('\n'.join((video.title, video.show, video.year, codec_name(video.codec), str(video.path))))
    return all(word in video.words for word in plain(wanted).split())


@lru_cache(maxsize=50_000)          # a long list is sorted again and again while it is read
def _natural(text: str) -> tuple:
    """"Episode 2" before "Episode 10"."""
    return tuple((0, int(part), '') if part.isdecimal() and len(part) < 20 else (1, 0, part) for part in re.split(r'(\d+)', plain(text)) if part)


SORTS = {
    'cover': lambda video: None if not video.cover else 0,
    'title': lambda video: _natural(video.name),
    'year': lambda video: video.year or None,
    'show': lambda video: (*_natural(video.show), (2, _number(video.season), ''), (2, _number(video.episode), ''))
    if video.show else None,
    'season': lambda video: None if video.season is None else (video.season, _number(video.episode)),
    'episode': lambda video: video.episode,
    'length': lambda video: video.seconds,
    'codec': lambda video: video.codec or None,
    'size': lambda video: video.size,
    'file': lambda video: _natural(video.path.name),
    'folder': lambda video: _natural(str(video.path.parent)),
}


def _number(value: int | None) -> int:
    return -1 if value is None else value


def arranged(videos, wanted: str = '', column: str = '', down: bool = False) -> list[Video]:
    """What the list shows. Videos without a value in the sorted column come last, whichever way it is sorted."""
    found = [video for video in videos if matches(video, wanted)] if wanted.strip() else list(videos)
    if column not in SORTS:
        return found
    pairs = [(SORTS[column](video), video) for video in found]
    having = sorted((pair for pair in pairs if pair[0] is not None), key=lambda pair: pair[0], reverse=down)
    return [video for _, video in having] + [video for value, video in pairs if value is None]
