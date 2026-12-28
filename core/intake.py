"""What was handed to a page: which of the files it can use, and one clear sentence about the rest. No Qt.

    taken = intake.take(paths, ('video',))          # in a job: folders are gone through
    taken.files                                     # Episode 2 before Episode 10; files given one by one stay as given
    taken.said(added=3, already=1)                  # the line for the bottom bar

A file by itself is always tried, unless its ending says plainly that it is something else: a subtitle file, a playlist, a text, a
picture on a page of videos. Those are left out and named.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from . import media, page_texts as texts

SUBTITLES = frozenset('.srt .vtt .ass .ssa .sub .idx .sbv .smi .ttml'.split())
PLAYLIST = frozenset('.m3u .m3u8 .pls .xspf .wpl .asx'.split())
OTHER = frozenset('.txt .md .rtf .pdf .doc .docx .odt .xls .xlsx .csv .ppt .pptx .htm .html .url .webloc .lnk .zip .rar .7z .tar .gz .exe '
                  '.msi .dmg .pkg .bat .cmd .ps1 .sh .py .js .json .xml .ini .cfg .log .nfo .torrent .db .ttf .otf .svg .psd'.split())
_KINDS = {'subtitles': SUBTITLES, 'playlist': PLAYLIST, 'other': OTHER}
# What is tried on a page although it is not of the page's kind: an .ogg can hold a video, a video holds sound, a GIF moves.
_TRIED = {'video': ('video', 'audio'), 'audio': ('audio', 'video'), 'image': ('image',), 'subtitles': ('subtitles',),
          'playlist': ('playlist',)}
_ORDER = 'image', 'video', 'audio', 'subtitles', 'playlist'        # in a sentence


def kind_of(path) -> str | None:
    """'video', 'audio', 'image', 'subtitles', 'playlist' or 'other' (a text, a program...) by the file's ending; None for one that
    nobody knows, which is worth a try."""
    suffix = os.path.splitext(str(path))[1].lower()
    return media.kind_of(path) or next((kind for kind, suffixes in _KINDS.items() if suffix in suffixes), None)


def tried(path, kinds) -> bool:
    """Is this file, given by itself, worth a try on a page that takes these ``kinds``?"""
    kind = kind_of(path)
    if kind is None or kind == 'image' and 'video' in kinds and str(path).lower().endswith('.gif'):
        return True
    return any(kind in _TRIED[wanted] for wanted in kinds)


def wanted(kinds, *, nor: bool = False) -> str:
    """The kinds in words: "pictures, videos and music"; ``nor``: "pictures, videos or music"."""
    names = [texts.WANTED[kind] for kind in _ORDER if kind in kinds]
    return (texts.NOR if nor else texts.AND).format(first=', '.join(names[:-1]), last=names[-1]) if len(names) > 1 else names[0]


@dataclass
class Taken:
    kinds: tuple[str, ...]
    files: list[Path] = field(default_factory=list)         # each once, resolved
    left_out: list[Path] = field(default_factory=list)      # there, but of a kind the page has no use for
    missing: list[str] = field(default_factory=list)        # as given; no longer there

    def left(self, kind: str) -> list[Path]:
        """Those left out that are of this kind: a page may have a use for one after all."""
        return [path for path in self.left_out if kind_of(path) == kind]

    def note(self) -> str:
        """What was not used and why, in one sentence for each reason; '' when all of it was."""
        from .bus import missing_note
        said = ''
        if len(self.left_out) == 1:
            path = self.left_out[0]
            said = texts.LEFT_OUT_ONE[kind_of(path) or 'other'].format(name=path.name, wanted=wanted(self.kinds))
        elif self.left_out:
            said = texts.LEFT_OUT.format(count=len(self.left_out), wanted=wanted(self.kinds))
        return ' '.join(filter(None, (said, missing_note(self.missing))))

    def nothing(self) -> str:
        """Why there is nothing: the note, or that there was none of it in the folders."""
        return self.note() or texts.NONE_THERE.format(wanted=wanted(self.kinds, nor=True))

    def said(self, added: int, already: int = 0) -> str:
        """The whole line after adding: how many, how many were in the list before, and the note."""
        from .bus import intake_note
        return ' '.join(filter(None, (intake_note(added, already, 0), self.note()))) if added or already else self.nothing()


def take(paths, kinds=('video',)) -> Taken:
    """Files as given (each once), plus the files of these ``kinds`` inside folders at any depth, in the order people count in."""
    kinds = tuple(kinds)
    suffixes = frozenset().union(*(_KINDS.get(kind) or media.suffixes_of((kind,)) for kind in kinds))
    taken, seen = Taken(kinds), media.Places()
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            found = media.folder_files(path, suffixes)[1]
        elif not path.is_file():
            taken.missing.append(str(raw))
            continue
        elif not tried(path, kinds):
            taken.left_out.append(path)
            continue
        else:
            found = [path.resolve()]
        for resolved in found:
            if resolved not in seen:
                seen.add(resolved)
                taken.files.append(resolved)
    return taken
