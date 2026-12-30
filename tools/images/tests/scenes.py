"""Pictures of the image converter for ``design/shots_qt.py`` (and the shared layout tests). Every file is made up."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw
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
    clips.wait_for(lambda: not page.reading and not page.converting and not page.looker.busy)
    QApplication.processEvents()


def _page(window, format_: str = 'jpg'):
    window.show_tool('images')
    page = window.tool_widgets['images']
    _settle(page)
    page.clear_list()
    page.formats.set_value(format_)
    page.level.set_value('good')
    page.shape.choose('')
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


def wide_scene(temp: Path) -> Path:
    """A made-up wide picture with something in it to frame: hills, a sun, a small house."""
    path = temp / 'evening over the hills.jpg'
    if not path.exists():
        made = Image.new('RGB', (1920, 1080), (238, 190, 140))
        draw = ImageDraw.Draw(made)
        draw.ellipse((1240, 260, 1500, 520), fill=(250, 236, 200))
        draw.polygon([(0, 760), (500, 480), (1100, 800), (1920, 520), (1920, 1080), (0, 1080)], fill=(96, 110, 120))
        draw.polygon([(0, 900), (800, 700), (1920, 940), (1920, 1080), (0, 1080)], fill=(52, 66, 74))
        draw.rectangle((620, 640, 760, 750), fill=(190, 84, 60))
        draw.polygon([(600, 640), (690, 570), (780, 640)], fill=(80, 40, 36))
        made.save(path, quality=90)
    return path


def shaped(window, temp):
    """A wide picture cut to a square, its frame moved to the side."""
    page = _page(window)
    page.accept_files([wide_scene(temp), samples(temp)])
    _settle(page)
    page.shape.choose('1:1')
    _settle(page)
    page._placed(0.8)


def shaped_other(window, temp):
    """The side at its fullest: a tall shape and both boxes."""
    shaped(window, temp)
    page = window.tool_widgets['images']
    page.shape.choose('9:16')
    page.side.choose(-1)
    page.limit.choose(-1)


def shaped_done(window, temp):
    shaped(window, temp)
    page = window.tool_widgets['images']
    page.start()
    _settle(page)


def shaped_fits(window, temp):
    """The chosen picture has the shape already."""
    page = _listed(window, temp)
    page.shape.choose('4:3')
    _settle(page)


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
          'images-one-done': one_done, 'images-problem': problem, 'images-working': working,
          'images-shaped': shaped, 'images-shaped-other': shaped_other, 'images-shaped-done': shaped_done, 'images-shaped-fits': shaped_fits}
