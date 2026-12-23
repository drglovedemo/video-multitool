"""Pictures of the colour palette for ``design/shots_qt.py`` (and the shared layout tests)."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw
from PySide6.QtWidgets import QApplication

COLOURS = ((28, 52, 84), (214, 96, 56), (236, 200, 120), (72, 134, 108), (240, 236, 226), (122, 70, 108), (60, 60, 60),
           (150, 190, 220), (190, 40, 60), (110, 160, 50))


def bands(temp: Path, name: str, colours=COLOURS, size=(960, 540)) -> Path:
    """A made-up picture of bands, the first the widest."""
    path = temp / name
    picture = Image.new('RGB', size, colours[0])
    draw = ImageDraw.Draw(picture)
    left, total = 0, sum(range(1, len(colours) + 1))
    for number, colour in enumerate(colours):
        width = size[0] * (len(colours) - number) // total
        draw.rectangle((left, 0, left + width, size[1]), fill=colour)
        left += width
    picture.save(path)
    return path


def _settle(page):
    from design import clips
    clips.wait_for(lambda: not page.reading() and not page.saving())
    QApplication.processEvents()


def _page(window):
    window.show_tool('palette')
    page = window.tool_widgets['palette']
    _settle(page)
    page.source, page.colours, page.problem, page.copied, page.saved = None, [], '', '', None
    page.count.setValue(6)
    page.formats.set_value('png')
    page._refresh()
    return page


def _open(window, path, count: int = 6):
    page = _page(window)
    page.count.setValue(count)
    page.accept_files([path])
    _settle(page)
    return page


def empty(window, _temp):
    _page(window)


def picture(window, temp):
    _open(window, bands(temp, 'poster.png'))


def most(window, temp):
    """The narrowest swatches, a long name, a code just copied."""
    page = _open(window, bands(temp, 'a picture with a very long name that goes on and on and on, summer holiday.png'), 10)
    page.copy(page.colours[0].code)


def tall(window, temp):
    _open(window, bands(temp, 'tall.png', COLOURS[:2], size=(300, 900)))


def video(window, temp):
    from conftest import ffmpeg
    path = temp / 'test pattern.mp4'
    if not path.exists():
        ffmpeg('-f', 'lavfi', '-i', 'testsrc2=size=640x360:rate=10:duration=6', '-pix_fmt', 'yuv420p', path)
    _open(window, path)


def unreadable(window, temp):
    path = temp / 'broken.jpg'
    path.write_bytes(b'not a picture')
    _open(window, path)


def saved(window, temp):
    page = _open(window, bands(temp, 'poster.png'))
    page.save()
    _settle(page)


SCENES = {'palette-empty': empty, 'palette-picture': picture, 'palette-most': most, 'palette-tall': tall,
          'palette-video': video, 'palette-unreadable': unreadable, 'palette-saved': saved}
