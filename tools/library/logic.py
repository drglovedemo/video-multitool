"""The list behind the page: which videos the chosen folders hold and what each one says about itself. No Qt.

What was read is kept in ``library.json`` beside the settings, so that thousands of files are there at once the next time; a file
that has changed is read again. A file that is no video is remembered too, and read again only when it has changed or somebody
asks for it. The file is only a memory: without it everything is read anew.
"""
from __future__ import annotations

import json
import os
import re
import threading
import unicodedata
from dataclasses import dataclass, field, fields, replace
from fractions import Fraction
from functools import cached_property, lru_cache
from pathlib import Path

from core import media, parallel, settings, tags
from core import texts as core_texts
from core.errors import Cancelled, MultitoolError, any_file_problem

from . import texts

DEFAULTS = {'places': [], 'keep_folders': False, 'file_names': ''}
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
    gone: bool = False              # only the file is not there: with ``away``, for a file that was added by itself
    problem: str = ''               # why it cannot be read
    title: str = ''
    year: str = ''
    show: str = ''
    season: int | None = None
    episode: int | None = None
    cover: bool = False
    seconds: float | None = None
    codec: str = ''
    width: int = 0                  # of the picture, as it is seen
    height: int = 0
    added: int = 0                  # when the file came to this drive (ns)
    probe: dict = field(default_factory=dict, repr=False)      # what a picture out of it takes to be made (``probe_of``)
    old: bool = False               # known from a version that did not ask for all of this: to be read once more
    sha: str = field(default='', repr=False)        # of a copy, as the app wrote it: two versions can have one size and one date
    copy: Video | None = field(default=None, repr=False)        # the copy with details this app made of it (``copies.py``)
    copy_away: bool = False         # there is a copy, but its drive is not there now
    as_it_was: bool = False         # though there is a copy, the original is meant
    kept: bool = False              # no longer there; in the list only because of its edits that were not saved
    words: str = field(default='', repr=False, compare=False)       # what the search looks through

    @cached_property
    def key(self) -> str:
        """The same for every way to write the path, so it stays right when ``look`` finds the file in other capitals."""
        return key_of(self.path)

    @property
    def name(self) -> str:
        """What the list calls it: its title, else its file name."""
        return self.title or self.path.stem

    @property
    def now(self) -> Video:
        """The file this line means: the app's own copy with the saved details, once there is one, else the file itself."""
        return self if self.copy is None or self.as_it_was or self.away or not usable_copy(self, self.copy) else self.copy


KEPT = tuple(each.name for each in fields(Video) if each.name not in ('path', 'ready', 'away', 'gone', 'problem', 'old', 'words', 'copy',
                                                                      'copy_away', 'as_it_was', 'kept'))
LATER = {'width', 'height', 'added', 'probe', 'sha'}   # not in a memory that an earlier version wrote


def usable_copy(video: Video, copy: Video) -> bool:
    """Whether what lies under the copy's name can still be a copy of this video: its picture and length are the same."""
    return (copy.ready and not copy.problem and (copy.codec, copy.width, copy.height) == (video.codec, video.width, video.height)
            and abs((copy.seconds or 0) - (video.seconds or 0)) <= 1)


def renewed(video: Video, fresh: Video) -> Video:
    """The line again after the file it means (``video.now``) was read anew."""
    if video.now is not video:
        return replace(video, copy=replace(fresh, sha=video.copy.sha))
    same = (fresh.size, fresh.changed) == (video.size, video.changed)
    return replace(fresh, copy=video.copy, as_it_was=video.as_it_was) if same else fresh        # (a copy of what it was before)


class Gone(MultitoolError):
    """The file is not there any more, though its folder is."""
    names_files = True


def lasting(video: Video) -> bool:
    """Whether its problem is the file itself, not a drive, a right or a program that may be there the next time. The sentence is
    compared, so in another language the file is read again and says it in that one."""
    name = video.path.name
    return video.problem in (core_texts.MEDIA_NOT_MEDIA.format(name=name), core_texts.MEDIA_EMPTY.format(name=name), texts.NO_PICTURE)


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
                video = Video(Path(path), ready=True, old=not LATER <= values.keys(),
                              **{name: values[name] for name in KEPT if name in values or name not in LATER})
                if _sane(video):
                    found[video.key] = video
            unreadable = saved.get('unreadable')
            for path, (size, changed, problem) in (unreadable if isinstance(unreadable, dict) else {}).items():
                video = Video(Path(path), size, changed, ready=True, problem=problem)
                if _sane(video) and lasting(video):
                    found[video.key] = video
            return found
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return {}

    def save(self, videos) -> bool:
        videos = [each for video in videos for each in (video, video.copy) if each is not None and each.ready and not each.kept]
        data = {'version': VERSION, 'videos': {str(video.path): {name: getattr(video, name) for name in KEPT if not (video.old and name in LATER)}
                                               for video in videos if not video.problem},
                # Beside the others: an earlier version of the app, which does not know this, reads these files itself.
                'unreadable': {str(video.path): [video.size, video.changed, video.problem] for video in videos if lasting(video)}}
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
    return (all(type(getattr(video, name)) is str for name in ('title', 'year', 'show', 'codec', 'problem', 'sha'))
            and all(type(getattr(video, name)) is int for name in ('size', 'changed', 'width', 'height', 'added'))
            and all(getattr(video, name) is None or type(getattr(video, name)) is int for name in ('season', 'episode'))
            and (video.seconds is None or type(video.seconds) in (int, float)) and type(video.cover) is bool
            and isinstance(video.probe, dict))


# ----- the folders -----

def usable_places(saved) -> list[str]:
    return [place for place in saved if isinstance(place, str) and place.strip()] if isinstance(saved, list) else []


def _above(path) -> list[str]:
    """This place and every folder above it, written so that they can be compared."""
    key, found = key_of(path), []
    while True:
        found.append(key.rstrip('\\/'))
        higher = os.path.dirname(key)
        if higher == key:
            return found
        key = higher


class Inside:
    """``path in Inside(places)``: whether it is one of these folders or files, or in one of them, however many there are."""

    def __init__(self, places):
        self._places = {_above(place)[0] for place in places}
        self._folders: dict[str, bool] = {}         # those asked about: thousands of files lie in a few

    def __contains__(self, path) -> bool:
        key = key_of(path)
        if key.rstrip('\\/') in self._places:
            return True
        folder = os.path.dirname(key)
        if folder not in self._folders:
            self._folders[folder] = not self._places.isdisjoint(_above(folder))
        return self._folders[folder]

    def add(self, place):
        self._places.add(_above(place)[0])
        self._folders.clear()


def with_places(places: list[str], added) -> tuple[list[str], list[str]]:
    """The folders (or single files) with these added: (all, the new ones). One inside another counts once."""
    known, fresh = Inside(places), []
    for path in map(str, added):
        if path not in known:
            known.add(path)
            fresh.append(path)
    if not fresh:
        return list(places), []
    new = {_above(path)[0] for path in fresh}
    fresh = [path for path in fresh if new.isdisjoint(_above(path)[1:])]
    return [place for place in places if new.isdisjoint(_above(place))] + fresh, fresh


def usable(paths) -> list[tuple[Path, bool]]:
    """Which of these can be added: (path, whether it is a folder). Asks the disk about each, so off the window's thread."""
    found = []
    for path in paths:
        folder = os.path.isdir(path)
        if folder or media.kind_of(path) == 'video' and os.path.isfile(path):
            found.append((Path(os.path.abspath(path)), folder))
    return found


def sorted_out(paths) -> tuple[list[Path], list[Path], list[Path]]:
    """Which of these files are there, which are gone from a folder that is there, and which are in a folder that is away. Asks the
    disk about each."""
    there, gone, away, folders = [], [], [], {}
    for path in map(Path, paths):
        if os.path.exists(path):
            there.append(path)
            continue
        if path.parent not in folders:
            folders[path.parent] = path.parent.is_dir()
        (gone if folders[path.parent] else away).append(path)
    return there, gone, away


def check_there(path):
    """Gone when only the file is missing; an ordinary problem when its folder is not there either."""
    _there, gone, away = sorted_out([path])
    if gone:
        raise Gone(texts.GONE.format(name=gone[0].name))
    if away:
        raise MultitoolError(texts.AWAY_TIP)


def lost_files(missing) -> list[str]:
    """Of the places that are not there: the single files whose folder is there. They were deleted, moved or renamed."""
    return [place for place in missing if media.kind_of(place) == 'video' and os.path.isdir(os.path.dirname(place))]


def _by_place(places, known: dict[str, Video]) -> dict[str, list[Video]]:
    """The known videos inside each of these places."""
    found = {_above(place)[0]: [] for place in places}
    for video in known.values():
        for above in _above(video.path):
            if above in found:
                found[above].append(video)
    return found


def look(places, known: dict[str, Video], cancel=None, *, again: bool = False) -> tuple[list[Video], list[str]]:
    """The videos in these folders, in their order, and the folders that are not there. What has not changed since it was read is
    taken from ``known``; the videos of a folder that is away stay listed as they were. ``again``: files that could not be read are
    tried once more, though they have not changed."""
    videos, missing, seen, kept = [], [], set(), None
    for place in places:
        if cancel is not None:
            cancel.check()
        if not os.path.exists(place):
            missing.append(place)
            gone = bool(lost_files([place]))
            kept = _by_place(places, known) if kept is None else kept
            for video in sorted(kept[_above(place)[0]], key=lambda video: str(video.path).casefold()):
                if video.key not in seen:
                    seen.add(video.key)
                    video.away, video.gone = True, gone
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
            good = old is not None and old.ready and (not old.problem or lasting(old) and not again)
            if good and (old.size, old.changed) == (stat.st_size, stat.st_mtime_ns):
                old.path, old.away, old.gone, old.kept, old.added = path, False, False, False, _added(stat)
                videos.append(old)
            else:
                videos.append(Video(path, stat.st_size, stat.st_mtime_ns, added=_added(stat)))
    return videos, missing


def _added(stat) -> int:
    """When a file came to its drive, as far as the system says it: a copy is as old as the copying, not as the film."""
    return getattr(stat, 'st_birthtime_ns', stat.st_ctime_ns)


def differs(places, known: dict[str, Video], missing, cancel=None, link=lambda videos: None) -> bool:
    """Whether looking through the folders would change the list. Reads no file. ``known`` is not to be used by anybody else. ``link(videos)``
    finds their copies (``copies.link``)."""
    def told(videos):
        return {video.key: (video.size, video.changed, video.away, video.gone,
                            video.copy and (video.copy.path, video.copy.size, video.copy.changed, video.copy.sha)) for video in videos}
    before = told(known.values())
    videos, away = look(places, known, cancel)
    link(videos)
    return set(away) != set(missing) or before != told(videos)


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
        video.size, video.changed, video.added = stat.st_size, stat.st_mtime_ns, _added(stat)
        clip = media.read(path, cancel=cancel)
        if clip.video is None:
            video.problem = texts.NO_PICTURE
        details, own = details_of(clip)
        video.title, video.year, video.show = details.title, details.year, details.show
        video.season, video.episode = details.season, details.episode
        video.cover = details.cover is not None if own else bool(clip.covers)
        video.seconds, video.codec = clip.seconds, clip.video.codec if clip.video else ''
        video.width, video.height = (clip.video.width, clip.video.height) if clip.video else (0, 0)
        video.probe = probe_of(clip)
    except Cancelled:
        raise
    except MultitoolError as error:
        video.problem = str(error)
    except OSError as error:
        video.problem = str(any_file_problem(error))
    return video


def probe_of(clip) -> dict:
    """What ``core.frames`` has to know of a file for a small picture out of it, so that ffprobe is not asked a second time."""
    if (track := clip.video) is None:
        return {}
    stream = next((stream for stream in clip.info.get('streams', ()) if stream.get('index') == track.index), {})
    return {'container': clip.container, 'zero': (clip.info.get('format') or {}).get('start_time'), 'index': track.index, 'hdr': track.hdr,
            'coded': [track.coded_width, track.coded_height], 'fps': str(track.fps) if track.fps else '', 'variable': track.variable,
            'start': track.start, 'seconds': track.seconds,
            'stream': {name: stream[name] for name in ('avg_frame_rate', 'r_frame_rate', 'color_space', 'color_transfer', 'color_primaries')
                       if name in stream}}


def clip_of(video: Video) -> media.Clip | None:
    """A ``Clip`` for ``core.frames``, made from what is remembered; None when that is not enough."""
    try:
        said = video.probe
        track = media.VideoTrack(said['index'], video.codec, video.width, video.height, *said['coded'], hdr=said['hdr'],
                                 fps=Fraction(said['fps']) if said['fps'] else None, variable=said['variable'], start=float(said['start']),
                                 seconds=said['seconds'])
        info = {'streams': [{**said['stream'], 'index': said['index']}], 'format': {'start_time': said['zero']}}
        return media.Clip(video.path, video.size, video.seconds, said['container'], track, info=info)
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None


def to_read(video: Video) -> bool:
    """Whether this line, or the copy that belongs to it, is still to be read."""
    return not video.away and (not video.ready or video.old or video.copy is not None and not video.copy.ready)


def _read_line(video: Video, cancel) -> Video:
    fresh = video if video.ready and not video.old else read_video(video.path, cancel)
    copy = video.copy if video.copy is None or video.copy.ready else replace(read_video(video.copy.path, cancel), sha=video.copy.sha)
    return replace(fresh, copy=copy, copy_away=video.copy_away, as_it_was=video.as_it_was)


def read_all(videos, tell, cancel):
    """Read these lines, four at a time; ``tell(video)`` for each, from several threads."""
    parallel.run_all(lambda _number, video: tell(_read_line(video, cancel)), videos, workers=AT_ONCE, cancel=cancel)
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


SORTS = {                           # each gets what the list shows of a video
    'cover': lambda video: None if not video.cover else 0,
    'title': lambda video: _natural(video.name),
    'year': lambda video: video.year or None,
    'show': lambda video: (*_natural(video.show), (2, _number(video.season), ''), (2, _number(video.episode), ''))
    if video.show else None,
    'season': lambda video: None if video.season is None else (video.season, _number(video.episode)),
    'episode': lambda video: video.episode,
    'length': lambda video: video.seconds,
    'codec': lambda video: video.codec or None,
    'picture': lambda video: (video.width * video.height, video.width) if video.width else None,
    'size': lambda video: video.size,
    'added': lambda video: video.added or None,
    'file': lambda video: _natural(video.path.name),
    'folder': lambda video: _natural(str(video.path.parent)),
}


def _number(value: int | None) -> int:
    return -1 if value is None else value


# What the list can be narrowed to: name -> which videos, as (the line, what is shown of it).
ONLY = {'unreadable': lambda video, seen: bool(video.problem) and not video.away,
        'no_cover': lambda video, seen: seen.ready and not seen.problem and not seen.cover,
        'missing': lambda video, seen: video.away}


def same_titles(seen: dict[str, Video]) -> set[str]:
    """Of these (key -> what is shown of it) the keys of all whose title another one has too: maybe the same video twice. One without a title
    counts by its file name; "(Official Video)" and the like do not count."""
    from core.tidynames import clean_title, plain
    found: dict[str, list[str]] = {}
    for key, video in seen.items():
        found.setdefault(plain(clean_title(video.name)) or video.name.casefold(), []).append(key)
    return {key for keys in found.values() if len(keys) > 1 for key in keys}


def arranged(videos, wanted: str = '', column: str = '', down: bool = False, only: str = '', *, seen=lambda video: video.now, some=None,
             stay=frozenset()) -> list[Video]:
    """What the list shows. Videos without a value in the sorted column come last, whichever way it is sorted. ``seen(video)``: what is shown
    of it. ``some``: the keys ``only`` stands for, where the page knows them (not saved, failed). ``stay``: keys that are not hidden."""
    pairs = [(seen(video), video) for video in videos]
    if only == 'same_title':
        some = same_titles({video.key: shown for shown, video in pairs})
        column = column or 'title'          # the same ones under each other
    if some is not None:
        pairs = [pair for pair in pairs if pair[1].key in some or pair[1].key in stay]
    elif only in ONLY:
        pairs = [(shown, video) for shown, video in pairs if ONLY[only](video, shown) or video.key in stay]
    if wanted.strip():
        pairs = [(shown, video) for shown, video in pairs if matches(shown, wanted) or video.key in stay]
    if column not in SORTS:
        return [video for _, video in pairs]
    valued = [(SORTS[column](shown), video) for shown, video in pairs]
    having = sorted((pair for pair in valued if pair[0] is not None), key=lambda pair: pair[0], reverse=down)
    return [video for _, video in having] + [video for value, video in valued if value is None]
