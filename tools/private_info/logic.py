"""Reading what a file tells, and saving a copy that no longer does. No Qt.

A copy is only saved after it has been read again: nothing private in it, none of the old words anywhere in its bytes
(but for what its subtitles say), and the same picture and sound. A video or sound file that could be looked at fully must give a copy that can be too.
"""
from __future__ import annotations

import mmap
from dataclasses import dataclass
from pathlib import Path

from core import intake, media
from core.errors import any_file_problem

from . import films, pictures, plain, texts
from .findings import Finding, PrivateError

FOLDER = 'Without private info'          # the page's folder in the output folder (tool.py says the same)
TELLING = 5                              # characters: shorter words turn up anywhere by chance


@dataclass(frozen=True)
class Report:
    path: Path
    picture: bool
    findings: tuple[Finding, ...]
    partial: bool = False       # some of the file could not be looked at: "nothing found" would not be true
    profile: str = ''           # the name of a picture's colour profile, which stays, when it could say something


def choose(paths) -> tuple[list[Path], str]:
    """(every picture, video and sound file of these files and folders, what was left out and why)."""
    taken = intake.take(paths, ('video', 'image', 'audio'))
    if not taken.files:
        raise PrivateError(taken.nothing())
    return taken.files, taken.note()


def _is_picture(path: Path) -> bool:
    return media.kind_of(path) == 'image'


def read(path: Path, cancel=None) -> Report:
    try:
        profile = ''
        if _is_picture(path):
            _data, _cleaned, findings = pictures.clean(path)
            whole, profile = True, pictures.own_profile(path)
        else:
            _info, _kept, findings, whole = films.scan(path, cancel)
    except OSError as error:
        raise any_file_problem(error) from None
    return Report(path, _is_picture(path), tuple(findings), not whole, profile)


def _count(data, word: bytes) -> int:
    found, place = 0, data.find(word)
    while place >= 0:
        found, place = found + 1, data.find(word, place + len(word))
    return found


def left_in(path: Path, findings, spoken: bytes = b'') -> list[str]:
    """Which of the old words are still somewhere in the file. ``spoken``: the parts that stay and may have words, such as the
    subtitles: a film's title may be said in them, and a picture's colour profile names the maker of the phone. The file may have a word
    as often as they do, and not once more."""
    if not path.stat().st_size:
        return []
    with path.open('rb') as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as data:
        return [one.says for one in findings
                if len(one.raw) >= TELLING and any(_count(data, word) > _count(spoken, word) for word in
                                                   map(one.raw.encode, ('utf-8', 'utf-16-le', 'utf-16-be')))]


def _check(copy: Path, findings, again, spoken: bytes = b'') -> None:
    still = [f'{texts.KINDS[one.kind]}: {one.says}' for one in plain.lines(again)] or left_in(copy, findings, spoken)
    if still:
        raise PrivateError(texts.STILL_THERE.format(what='; '.join(still[:4])))


def name_of(path: Path, longest: int) -> str:
    """A very long name is cut before "(clean)", which has to stay."""
    room = longest - len(texts.FILE_NAME.format(name='')) - len(path.suffix)
    return f'{texts.FILE_NAME.format(name=path.stem[:max(1, room)].rstrip(". "))}{path.suffix}'


def save(guard, path: Path, check=lambda: None, cancel=None) -> Path:
    """A checked copy without the details, in the page's folder. Nothing is written over."""
    try:
        with guard.workspace(FOLDER) as temp:
            made = temp / f'copy{path.suffix}'
            if _is_picture(path):
                data, cleaned, findings = pictures.clean(path)
                guard.check_room(len(cleaned))
                made.write_bytes(cleaned)
                check()
                _old, _again, again = pictures.clean(made)
                _check(made, [one for one in findings if one.kind != 'device'], again)
                _check(made, [one for one in findings if one.kind == 'device'], (), pictures.profiles(made))
                try:
                    unchanged = pictures.pixels(data) == pictures.pixels(made.read_bytes())
                except (OSError, ValueError, SyntaxError, RuntimeError, EOFError):
                    unchanged = False
            else:
                info, kept, findings, whole = films.scan(path, cancel)
                guard.check_room(path.stat().st_size)
                films.copy(path, made, info, kept, cancel)
                new, _kept, again, whole_copy = films.scan(made, cancel)
                _check(made, findings, again, films.spoken(made, new, temp, cancel) if findings else b'')
                if whole and not whole_copy:            # it could not be proven
                    raise PrivateError(texts.NOT_WRITTEN.format(name=path.name))
                unchanged = films.same(path, made, info, kept, cancel)
            if not unchanged:
                raise PrivateError(texts.CHANGED)
            check()
            folder = guard.folder(FOLDER)
            return guard.finalize(made, folder, name_of(path, guard.longest_name(folder)), source=path, kind='private_info')
    except OSError as error:
        raise any_file_problem(error) from None
