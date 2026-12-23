"""Pictures of Convert for ``design/shots_qt.py``."""
from __future__ import annotations

import time
from types import SimpleNamespace


def _page(window):
    window.show_tool('convert')
    for job in window.jobs.active():
        job.cancel()
    return window.tool_widgets['convert']


def _busy(job):
    """Stands in for the converting: the bottom bar shows a page's line only while a job runs."""
    while True:
        job.token.check()
        time.sleep(0.05)


def empty(window, _temp):
    _page(window).clear_list()


def _filled(window, temp):
    from design import clips

    from tools.convert import rows
    page = _page(window)
    if not page.rows:
        page.accept_files(clips.samples(temp))
        clips.wait_for(lambda: len(page.rows) == 5 and all(row.state != rows.READING for row in page.rows.values()))
        clips.wait_for_frames()
    return page, list(page.rows.values())


def ready(window, temp):
    page, listed = _filled(window, temp)
    for row in listed:
        row.set_state('ready')
    page.command.under.setVisible(False)
    page._refresh()


def working(window, temp):
    """One done, one being converted, one failed, two waiting: nothing is really converted."""
    from core.encode import Damaged
    page, (first, second, third, *others) = _filled(window, temp)
    first.set_state('done', percent=100, made=SimpleNamespace(path=first.path, size=round(first.clip.size * 0.12), notes=()))
    second.set_state('working')
    second.moved(62, 19)
    third.percent = 40
    third.fail(Damaged(third.clip.seconds * 0.4))
    for row in others:
        row.set_state('waiting')
    page.command.show_working(True)
    window.jobs.submit('Convert', 'Convert', _busy, ask_before_close=False)
    window.bus.status.emit('convert', 'Converting 2 of 5. About 4 minutes left.')


def options(window, temp):
    page, _ = _filled(window, temp)
    page.command.preset.set_value('custom')
    if page.command.under.isHidden():
        page.command.toggle_more()


def beside(window, temp):
    """Next to the originals, with the options open."""
    options(window, temp)
    window.tool_widgets['convert'].command.beside.setChecked(True)


def beside_working(window, temp):
    """The same with the options folded in: one that ended in the output folder after all, one refused, one at work."""
    from core.errors import FileProblem
    from tools.convert import texts
    page, (first, second, third, *others) = _filled(window, temp)
    page.command.beside.setChecked(True)
    if not page.command.under.isHidden():
        page.command.toggle_more()
    first.set_state('done', percent=100, made=SimpleNamespace(path=first.path, size=round(first.clip.size * 0.12),
                                                              notes=(texts.BESIDE_NOT,)))
    second.fail(FileProblem(texts.BESIDE_CANNOT))
    third.set_state('working')
    third.moved(62, 19)
    for row in others:
        row.set_state('waiting')
    page.command.show_working(True)


SCENES = {'convert-empty': empty, 'convert-ready': ready, 'convert-working': working, 'convert-options': options, 'convert-beside': beside,
          'convert-beside-working': beside_working}
