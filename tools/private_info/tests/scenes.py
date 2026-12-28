"""Pictures of "Remove private info" for ``design/shots_qt.py`` (and the shared layout tests). Everything is made up."""
from __future__ import annotations

from PySide6.QtWidgets import QApplication

from . import samples


def _settle(page):
    from design import clips
    clips.wait_for(lambda: page.reading is None and not page.saving())
    QApplication.processEvents()


def _page(window):
    window.show_tool('private_info')
    page = window.tool_widgets['private_info']
    _settle(page)
    page.entries, page.note, page.problem, page.stopped = [], '', '', False
    page._refresh()
    return page


def _open(window, path):
    page = _page(window)
    page.accept_files([path])
    _settle(page)
    return page


def empty(window, _temp):
    _page(window)


def photo(window, temp):
    _open(window, samples.picture(temp, 'IMG_0001.jpg'))


def video(window, temp):
    path = temp / 'trip.mp4'
    _open(window, path if path.exists() else samples.film(temp))


def saved(window, temp):
    page = _open(window, samples.picture(temp, 'a photo with a very long name that keeps going and going, spring 2.jpg'))
    page.save()
    _settle(page)


def nothing(window, temp):
    path = temp / 'plain.png'
    samples.plain().save(path)
    _open(window, path)


def cannot(window, temp):
    path = temp / 'scan.tiff'
    samples.plain().save(path)
    _open(window, path)


def unread(window, temp):
    path = temp / 'camera.mp4'
    if not path.exists():
        samples.camera_box(samples.film(temp, 'camera.mp4'))
    _open(window, path)


def partial(window, temp):
    path = temp / 'programme.ts'
    if not path.exists():
        samples.stream(temp, 'programme.ts')
    _open(window, path)


def _several(temp):
    folder = temp / 'a trip'
    folder.mkdir(exist_ok=True)
    if not list(folder.iterdir()):
        for number in range(1, 4):
            samples.phone_photo(folder / f'IMG_000{number}.jpg')
        samples.plain().save(folder / 'drawing.png')
        samples.plain().save(folder / 'scan of an old photo.tiff')
        samples.film(folder)
    return folder


def several(window, temp):
    page = _open(window, _several(temp))
    page.tree.topLevelItem(1).setExpanded(True)


def several_saved(window, temp):
    page = _open(window, _several(temp))
    page.save()
    _settle(page)


SCENES = {'private_info-empty': empty, 'private_info-photo': photo, 'private_info-video': video,
          'private_info-saved': saved, 'private_info-nothing': nothing, 'private_info-cannot': cannot,
          'private_info-unread': unread, 'private_info-partial': partial,
          'private_info-several': several, 'private_info-several-saved': several_saved}
