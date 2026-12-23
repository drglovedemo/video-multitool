"""Reading what a file tells, and saving a copy that no longer does. No Qt.

A copy is only saved after it has been read again: nothing private in it, none of the old words anywhere in its bytes,
and the same picture and sound. A video or sound file that could be looked at fully must give a copy that can be too.
"""
from __future__ import annotations

import mmap
from dataclasses import dataclass
from pathlib import Path

from core import media
from core.errors import any_file_problem

from . import films, pictures, texts
from .findings import Finding, PrivateError

FOLDER = 'Without private info'          # the page's folder in the output folder (tool.py says the same)
TELLING = 5                              # characters: shorter words turn up anywhere by chance


@dataclass(frozen=True)
class Report:
    path: Path
    picture: bool
    findings: tuple[Finding, ...]
    partial: bool = False       # some of the file could not be looked at: "nothing found" would not be true


def choose(paths) -> Path:
    found, _skipped = media.collect(paths, kinds=('video', 'image', 'audio'))
    if not found:
        raise PrivateError(texts.NOT_HERE)
    return found[0]


def _is_picture(path: Path) -> bool:
    return media.kind_of(path) == 'image'


def read(path: Path, cancel=None) -> Report:
    try:
        if _is_picture(path):
            _data, _cleaned, findings = pictures.clean(path)
            whole = True
        else:
            _info, _kept, findings, whole = films.scan(path, cancel)
    except OSError as error:
        raise any_file_problem(error) from None
    return Report(path, _is_picture(path), tuple(findings), not whole)


def left_in(path: Path, findings) -> list[str]:
    """Which of the old words are still somewhere in the file."""
    if not path.stat().st_size:
        return []
    with path.open('rb') as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as data:
        return [one.says for one in findings
                if len(one.raw) >= TELLING and any(data.find(one.raw.encode(coding)) >= 0
                                                   for coding in ('utf-8', 'utf-16-le', 'utf-16-be'))]


def _check(copy: Path, findings, again) -> None:
    still = [f'{texts.KINDS[one.kind]}: {one.says}' for one in again] or left_in(copy, findings)
    if still:
        raise PrivateError(texts.STILL_THERE.format(what='; '.join(still[:4])))


def save(guard, path: Path, check=lambda: None, cancel=None) -> Path:
    """A checked copy without the details, in the page's folder. Nothing is written over."""
    name = f'{texts.FILE_NAME.format(name=path.stem)}{path.suffix}'
    try:
        with guard.workspace(FOLDER) as temp:
            made = temp / f'copy{path.suffix}'
            if _is_picture(path):
                data, cleaned, findings = pictures.clean(path)
                guard.check_room(len(cleaned))
                made.write_bytes(cleaned)
                check()
                _old, _again, again = pictures.clean(made)
                _check(made, findings, again)
                try:
                    unchanged = pictures.pixels(data) == pictures.pixels(made.read_bytes())
                except (OSError, ValueError, SyntaxError, RuntimeError, EOFError):
                    unchanged = False
            else:
                info, kept, findings, whole = films.scan(path, cancel)
                guard.check_room(path.stat().st_size)
                films.copy(path, made, info, kept, cancel)
                _info, _kept, again, whole_copy = films.scan(made, cancel)
                _check(made, findings, again)
                if whole and not whole_copy:            # it could not be proven
                    raise PrivateError(texts.NOT_WRITTEN.format(name=path.name))
                unchanged = films.same(path, made, info, kept, cancel)
            if not unchanged:
                raise PrivateError(texts.CHANGED)
            check()
            return guard.finalize(made, guard.folder(FOLDER), name, source=path, kind='private_info')
    except OSError as error:
        raise any_file_problem(error) from None
