"""Pictures of the image converter for ``design/shots_qt.py`` (and the shared layout tests). Every file is made up."""
from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtWidgets import QApplication


def samples(temp: Path) -> Path:
    """A folder of small made-up pictures; one of them has see-through parts and one is not a picture at all."""
    from tools.images import convert
    convert.register_heif()
    folder = temp / 'holiday pictures'
    if folder.exists():
        return folder
    folder.mkdir()
    plain = Image.radial_gradient('L').resize((1600, 1200)).convert('RGB')
    plain.save(folder / 'IMG_0001.heic', format='HEIF')
    plain.save(folder / 'IMG_0002.jpg', quality=90)
    see_through = plain.convert('RGBA')
    see_through.putalpha(Image.linear_gradient('L').resize(plain.size))
    see_through.save(folder / 'logo with a very long file name that does not end soon, final version 2.png')
    plain.resize((800, 600)).save(folder / 'map.webp')
    (folder / 'notes.jpg').write_bytes(b'not a picture')
    return folder


def _settle(page):
    from design import clips
    clips.wait_for(lambda: not page.reading and not page.converting)
    QApplication.processEvents()


def _page(window, format_: str = 'jpg'):
    window.show_tool('images')
    page = window.tool_widgets['images']
    _settle(page)
    page.clear_list()
    page.formats.set_value(format_)
    page.level.set_value('good')
    page.side.choose(0)
    page.limit.choose(0)
    page._chose('format', format_)
    return page


def _listed(window, temp, format_: str = 'jpg'):
    page = _page(window, format_)
    page.accept_files([samples(temp)])
    _settle(page)
    return page


def empty(window, _temp):
    _page(window)


def listed(window, temp):
    _listed(window, temp)


def other(window, temp):
    """Both "another …" boxes shown, and PNG's words in place of the quality."""
    page = _listed(window, temp, 'png')
    page.side.choose(-1)
    page.limit.choose(-1)


def done(window, temp):
    page = _listed(window, temp)
    page.side.choose(1280)
    page.start()
    _settle(page)


def one_done(window, temp):
    page = _listed(window, temp, 'webp')
    page.limit.choose(200)
    page.start()
    _settle(page)
    row = next(row for row in page.rows.values() if row.result is not None)
    row.item.setSelected(True)


def problem(window, temp):
    page = _listed(window, temp)
    next(row for row in page.rows.values() if row.problem).item.setSelected(True)


def working(window, temp):
    """As it looks while converting (no job is started: the picture would be of a moment)."""
    page = _listed(window, temp)
    rows = page.ready()
    for row in rows[1:]:
        page._show_row(row, waiting=True)
    page.converting = True
    rows[0].working = True
    page._show_row(rows[0])
    page._refresh()
    page.converting = False             # the next scene starts clean


SCENES = {'images-empty': empty, 'images-listed': listed, 'images-other': other, 'images-done': done,
          'images-one-done': one_done, 'images-problem': problem, 'images-working': working}
