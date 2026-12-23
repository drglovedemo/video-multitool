"""Saving a palette as a picture or as text. No Qt. Nothing is saved until the person asks."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from core import fonts
from core.errors import any_file_problem

from . import texts
from .colours import Colour, percentages

FOLDER = 'Palettes'                 # the page's folder in the output folder (tool.py says the same)
FORMATS = ('png', 'txt')
WIDTH, MARGIN, BLOCK, GAP = 1600, 48, 200, 16       # px of the PNG
PICTURE_HIGH = 900                  # px at most for the picture above the colours
CODE_SIZE, SHARE_SIZE = 30, 24
PAPER, INK, FAINT = (255, 255, 255), (20, 20, 20), (110, 110, 110)        # of the saved sheet, not of the app's look


def as_text(colours: list[Colour]) -> str:
    return ''.join(f'{colour.code}  rgb({colour.red}, {colour.green}, {colour.blue})  {share} %\n'
                   for colour, share in zip(colours, percentages(colours)))


def sheet(picture: Image.Image, colours: list[Colour]) -> Image.Image:
    """The picture with its colours under it, each with its code and share."""
    shown = picture.copy()
    shown.thumbnail((WIDTH - 2 * MARGIN, PICTURE_HIGH), Image.Resampling.LANCZOS)
    top = MARGIN + shown.height + MARGIN // 2
    made = Image.new('RGB', (WIDTH, top + BLOCK + 2 * (CODE_SIZE + 6) + MARGIN), PAPER)
    made.paste(shown, ((WIDTH - shown.width) // 2, MARGIN), shown if shown.mode == 'RGBA' else None)
    draw = ImageDraw.Draw(made)
    mono = ImageFont.truetype(str(fonts.FOLDER / 'SplineSansMono-Regular.ttf'), CODE_SIZE)
    small = ImageFont.truetype(str(fonts.FOLDER / 'SplineSansMono-Regular.ttf'), SHARE_SIZE)
    each = (WIDTH - 2 * MARGIN - GAP * (len(colours) - 1)) / len(colours)
    for number, (colour, share) in enumerate(zip(colours, percentages(colours))):
        left = round(MARGIN + number * (each + GAP))
        right = round(MARGIN + number * (each + GAP) + each)
        draw.rectangle((left, top, right - 1, top + BLOCK - 1), fill=colour.rgb, outline=FAINT)
        draw.text((left, top + BLOCK + 8), colour.code, font=mono, fill=INK)
        draw.text((left, top + BLOCK + 14 + CODE_SIZE), f'{share} %', font=small, fill=FAINT)
    return made


def save(guard, source: Path, picture: Image.Image, colours: list[Colour], format_: str, check=lambda: None) -> Path:
    name = f'{texts.FILE_NAME.format(name=source.stem)}.{format_}'
    try:
        with guard.workspace(FOLDER) as temp:
            made = temp / f'palette.{format_}'
            if format_ == 'png':
                sheet(picture, colours).save(made, 'PNG')
            else:
                made.write_text(as_text(colours), encoding='utf-8')
            check()
            return guard.finalize(made, guard.folder(FOLDER), name, source=source, kind='palette')
    except OSError as error:
        raise any_file_problem(error) from None
