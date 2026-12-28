"""What sound tracks and subtitles are called in a menu."""
from __future__ import annotations

from PySide6.QtCore import QLocale

from core.subtitles.files import language_of

from . import texts

_SHORT = {QLocale.Language.Spanish: 'Español', QLocale.Language.English: 'English'}      # Qt adds the country
_NO_LANGUAGE = QLocale.Language.AnyLanguage, QLocale.Language.C


def track_names(tracks) -> list[str]:
    """What the tracks are called in a menu: the language in its own words, and the track's title."""
    names = []
    for number, track in enumerate(tracks, 1):
        spoken = QLocale.codeToLanguage(track.language) if track.language else QLocale.Language.AnyLanguage
        known = spoken not in _NO_LANGUAGE
        own_word = _own_word(spoken) if known else ''
        words = [own_word, track.title.strip()]
        name = ' · '.join(filter(None, words))
        names.append(name or texts.TRACK.format(number=number))
    return [f'{name} ({number})' if names.count(name) > 1 else name for number, name in enumerate(names, 1)]


def file_names(paths) -> list[str]:
    """What subtitle files are called in a menu: the language in its own words when the name says it, else the file's name."""
    names = []
    for path in paths:
        known = QLocale.codeToLanguage(language_of(path)) if language_of(path) else QLocale.Language.AnyLanguage
        names.append(texts.WORDS_FILE.format(language=_own_word(known)) if known not in _NO_LANGUAGE else path.name)
    return [path.name if names.count(name) > 1 else name for path, name in zip(paths, names)]


def _own_word(known) -> str:
    return _SHORT.get(known) or QLocale(known).nativeLanguageName().capitalize()
