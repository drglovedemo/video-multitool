"""The work of the page: a preview of the code, and saving it. No Qt (only reading an SVG back needs it, in ``readback``).

Nothing is saved that cannot be read back: the file is made in a workspace, read as it is on the drive, and only then given
its name. Neither the text in a code nor a password is ever written to a log.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from core.errors import any_file_problem

from . import content, draw, readback, texts

FOLDER = 'QR codes'                     # the page's folder in the output folder (tool.py says the same)
PREVIEW_PIXELS = 1024
HOST_LONGEST = 40                       # of a link's site name, in a file's name
FORMATS = ('png', 'svg')


def _colour(red: int, green: int, blue: int) -> str:
    return f'#{red:02x}{green:02x}{blue:02x}'


# The code's own colours until the person picks others: part of the picture that is made, not of the app's look (theme.py).
BLACK, WHITE = _colour(0, 0, 0), _colour(255, 255, 255)


@dataclass(frozen=True)
class Request:
    """Everything a code is made from."""
    payload: str = field(repr=False)
    kind: str = content.TEXT
    host: str = field(default='', repr=False)
    dark: str = BLACK
    light: str = WHITE
    logo: Image.Image | None = field(default=None, compare=False, repr=False)
    format: str = 'png'
    size: int = 1024


@dataclass(frozen=True)
class Preview:
    """``picture``: the code as it would be saved (None when it cannot be made). ``problem``: why it cannot be saved."""
    picture: Image.Image | None = None
    problem: str = ''
    warnings: tuple[str, ...] = ()


def _unreadable(request: Request) -> str:
    return texts.UNREADABLE_LOGO if request.logo is not None else texts.UNREADABLE


def preview(request: Request) -> Preview:
    """Made and read back the way the saved file will be, at ``PREVIEW_PIXELS``."""
    try:
        code = draw.make(request.payload, logo=request.logo is not None)
    except draw.QrError as error:
        return Preview(problem=str(error))
    warnings = tuple(draw.colour_warnings(request.dark, request.light) + ([texts.DENSE] if code.dense else []))
    picture = draw.png(code, request.dark, request.light, PREVIEW_PIXELS, request.logo)
    problem = draw.colour_problem(request.dark, request.light)
    if not problem and not readback.holds(picture, request.payload):
        problem = _unreadable(request)
    return Preview(picture=picture, problem=problem, warnings=warnings)


def file_name(request: Request) -> str:
    host = request.host[:HOST_LONGEST].rstrip('.')
    named = texts.FILE_NAME_LINK.format(host=host) if request.kind == content.LINK and host else \
        texts.FILE_NAMES[request.kind]
    return f'{named}.{request.format}'


def save(guard, request: Request, check=lambda: None) -> Path:
    """Make the file, read it back, give it its name in the output folder. ``check``: raises when the person stopped it."""
    problem = draw.colour_problem(request.dark, request.light)
    if problem:
        raise draw.QrError(problem)
    code = draw.make(request.payload, logo=request.logo is not None)
    check()
    try:
        with guard.workspace(FOLDER) as temp:
            made = temp / f'code.{request.format}'
            if request.format == 'svg':
                made.write_text(draw.svg(code, request.dark, request.light, request.logo), encoding='utf-8')
            else:
                draw.png(code, request.dark, request.light, request.size, request.logo).save(made, 'PNG')
            check()
            if not readback.saved_file_holds(made, request.payload, squares=code.width + 2 * draw.QUIET):
                raise draw.QrError(_unreadable(request))
            check()
            return guard.finalize(made, guard.folder(FOLDER), file_name(request), kind='qr')
    except OSError as error:
        raise any_file_problem(error) from None
