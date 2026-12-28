"""The subtitle files that belong to a video: they lie in its folder and carry its name ("film.srt", "film.en.srt")."""
from __future__ import annotations

import os
from pathlib import Path

from core import media
from core.folders import natural_key

from .cues import KINDS

MOST = 40                       # files offered for one video
# What people and files write in place of the two letters.
_WORDS = {'english': 'en', 'eng': 'en', 'spanish': 'es', 'español': 'es', 'espanol': 'es', 'spa': 'es', 'esp': 'es', 'latino': 'es', 'french': 'fr',
          'fre': 'fr', 'fra': 'fr', 'german': 'de', 'ger': 'de', 'deu': 'de', 'italian': 'it', 'ita': 'it', 'portuguese': 'pt', 'por': 'pt',
          'rus': 'ru', 'pol': 'pl', 'nld': 'nl', 'dut': 'nl', 'jpn': 'ja', 'kor': 'ko', 'zho': 'zh', 'chi': 'zh', 'ara': 'ar', 'heb': 'he',
          'tur': 'tr', 'swe': 'sv', 'nor': 'no', 'dan': 'da', 'fin': 'fi', 'ces': 'cs', 'cze': 'cs', 'hun': 'hu', 'ell': 'el', 'gre': 'el',
          'ukr': 'uk', 'ron': 'ro', 'rum': 'ro', 'cat': 'ca', 'hin': 'hi', 'tha': 'th', 'vie': 'vi', 'ind': 'id'}


def is_one(path) -> bool:
    return os.path.splitext(str(path))[1].lower() in KINDS


def beside(video) -> list[Path]:
    """The subtitle files of this video, the one with exactly its name first. "film.part 2.srt" belongs to "film.part 2.mp4", not to
    "film.mp4", when both videos are there. Reads the folder: for the background."""
    video = Path(video)
    try:
        with os.scandir(video.parent) as entries:
            names = [entry.name for entry in entries if entry.name.casefold().startswith(video.stem.casefold() + '.')]
    except OSError:
        return []
    others = [Path(name).stem.casefold() for name in names
              if media.kind_of(name) == 'video' and Path(name).stem.casefold() != video.stem.casefold()]
    found = [video.with_name(name) for name in names if is_one(name)
             and not any(f'{Path(name).stem.casefold()}.'.startswith(f'{other}.') for other in others)]
    return sorted(found, key=lambda path: (path.stem.casefold() != video.stem.casefold(), natural_key(path)))[:MOST]


def short(language: str) -> str:
    """'en' for "eng", "en-US" and "English"; what is not known stays as it is."""
    word = language.strip().casefold().replace('_', '-').split('-')[0]
    return _WORDS.get(word, word)


def language_of(path) -> str:
    """'en' for "film.en.srt", "film.eng.srt", "film.English.srt", "film.en-US.forced.srt"; '' when the name does not say."""
    for part in reversed(Path(path).stem.split('.')[1:]):
        word = short(part)
        if len(word) == 2 and word.isascii() and word.isalpha():
            return word
    return ''
