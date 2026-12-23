"""What the parts of the proof share. Nothing here comes from the code that writes the files (``core.tags``) except lists of
names and numbers (see ``core.proof``): a mistake in the writer's own reading of a file must not be repeated by the check."""
from __future__ import annotations

from dataclasses import dataclass

from ..errors import MultitoolError
from ..tags import texts

SMALL = 1 << 30             # bytes of an index taken into memory at most


class Unproven(MultitoolError):
    """The two files are not proven to be the same but for the edited details. ``what``: a key of ``texts.DIFFERS``;
    ``why``: for tests and the log, never a file's name."""

    def __init__(self, what: str, why: str = ''):
        super().__init__(texts.NOT_PROVEN.format(what=texts.DIFFERS[what]))
        self.what, self.why = what, why
        if why:
            self.add_note(f'Not proven: {why}')         # a failing test shows it under the error


@dataclass(frozen=True)
class Same:
    """These bytes of the new file have to be exactly those of the old one. ``what``: what differs if they are not."""
    new: int
    old: int
    length: int
    what: str = 'data'


def need(true, what: str, why: str):
    if not true:
        raise Unproven(what, why)


def take(file, start: int, end: int) -> bytes:
    need(0 <= start <= end and end - start <= SMALL, 'build', 'a huge or impossible part')
    file.seek(start)
    data = file.read(end - start)
    need(len(data) == end - start, 'reading', 'the file ends early')
    return data


def only_words(data: bytes) -> bool:
    """Readable text and nothing else (a program's name, XMP): it holds no places in the file, whatever moves."""
    try:
        text = data.rstrip(b'\0').decode('utf-8')
    except UnicodeDecodeError:
        return False
    return all(sign.isprintable() or sign in '\t\r\n\ufeff' for sign in text)


def empty(file, start: int, end: int) -> bool:
    file.seek(start)
    while start < end:
        block = file.read(min(1 << 22, end - start))
        if not block or any(block):
            return False
        start += len(block)
    return True
