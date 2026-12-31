"""Pictures of Convert for ``design/shots_qt.py``."""
from __future__ import annotations

import time
from types import SimpleNamespace

from PySide6.QtCore import QItemSelectionModel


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

    from tools.convert import videos
    page = _page(window)
    page.list.clearSelection()
    page.list._by_key = False
    if len(page.rows) != 5:
        page.clear_list()
        page.accept_files(clips.samples(temp))
        clips.wait_for(lambda: len(page.rows) == 5 and all(row.state != videos.READING for row in page.rows.values()))
        clips.wait_for_frames()
    _foreseen(page)
    page.turn.setVisible(False)
    return page, list(page.rows.values())


def _foreseen(page):
    """The rows say what will become of them with the choices made now."""
    from design import clips
    clips.wait_for(lambda: page.command.engine is not None)
    page._foresee_all()


def ready(window, temp):
    page, listed = _filled(window, temp)
    page.command.preset.set_value('smaller')
    page.command._set('preset', 'smaller')
    _foreseen(page)
    for row in listed:
        row.set_state('ready')
    page.command.under.setVisible(False)
    page._refresh()


def three(window, temp):
    """Not enough to fill the page."""
    ready(window, temp)
    page = window.tool_widgets['convert']
    page._leave(list(page.rows.values())[3:])


def selected(window, temp):
    """Two of them are selected, one of these is done: what the buttons do is about these two."""
    ready(window, temp)
    page = window.tool_widgets['convert']
    listed = list(page.rows.values())
    for row in listed[1:3]:
        row.set_state('done', percent=100, made=SimpleNamespace(path=row.path, size=round(row.clip.size * 0.12), notes=()))
    page.list.setCurrentIndex(page.list.videos.index(0, 0))
    for number in (0, 1):
        page.list.selectionModel().select(page.list.videos.index(number, 0), QItemSelectionModel.SelectionFlag.Select)
    page.list.setFocus()
    page.list.by_key()


def many(window, temp):
    """Two thousand, some of them done, looked at from the middle."""
    page, listed = _filled(window, temp)
    clips_ = [row.clip for row in listed]
    page.clear_list()
    page.command.preset.set_value('smaller')
    page.command._set('preset', 'smaller')
    page._found([(temp / f'Holiday {number:04}.mp4', ()) for number in range(1, 2001)])
    for number, row in enumerate(page.rows.values()):
        row.set_clip(clips_[number % 5])
        if number < 1001:
            row.set_state('done', percent=100, made=SimpleNamespace(path=row.path, size=round(row.clip.size * 0.12), notes=()))
    page.list.verticalScrollBar().setValue(page.list.verticalScrollBar().maximum() // 2)
    page._refresh()
    from design import clips
    clips.wait_for_frames()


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
    page._refresh()
    page.command.show_working(True)
    window.jobs.submit('Convert', 'Convert', _busy, ask_before_close=False)
    window.bus.status.emit('convert', 'Converting 2 of 5. About 4 minutes left.')


def options(window, temp):
    page, _ = _filled(window, temp)
    page.command.preset.set_value('custom')
    if page.command.under.isHidden():
        page.command.toggle_more()
    _foreseen(page)


def as_it_is(window, temp):
    """Custom with nothing lost: only the kind of file changes, and what that kind cannot hold is said before the work."""
    page, listed = _filled(window, temp)
    for row in listed:
        row.set_state('ready')
    page.command.preset.set_value('custom')
    page.command.choice.update(preset='custom', quality='same')
    page.command._pick_format('webm')
    if page.command.under.isHidden():
        page.command.toggle_more()
    _foreseen(page)


def only_sound(window, temp):
    as_it_is(window, temp)
    page = window.tool_widgets['convert']
    page.command._pick_format('mp3')
    _foreseen(page)


def finished(window, temp):
    """How videos end: smaller, copied, only a part saved, damaged with a part that can be saved, only the sound."""
    from core.encode import Damaged, texts as notes
    from tools.convert import texts
    page, (first, second, third, fourth, fifth) = _filled(window, temp)
    page.command._pick_format('mp4')
    page.command.preset.set_value('smaller')
    page.command._set('preset', 'smaller')
    if not page.command.under.isHidden():
        page.command.toggle_more()

    def done(row, share, *said, name=None):
        row.set_state('done', percent=100, made=SimpleNamespace(path=name or row.path, size=round(row.clip.size * share), notes=said))
    done(first, 0.12, notes.PLACE_LEFT)
    done(second, 1, notes.ALREADY_FITS.format(limit='100 MB'), notes.PLACE_LEFT)
    third.fail(Damaged(third.clip.seconds * 0.6))
    done(fourth, 0.5, texts.SAVED_UP_TO.format(time='0:08'))
    done(fifth, 0.03, name=fifth.path.with_suffix('.mp3'))
    page._refresh()


def its_turn(window, temp):
    """Another page makes a video: these wait until that is over."""
    from core import texts as core_texts
    page, listed = _filled(window, temp)
    for row in listed:
        row.set_state('waiting')
    page.command.under.setVisible(False)
    page.turn.set_words(core_texts.JOB_WAITING.format(title='Kayak weekend on the river'))
    page.turn.setVisible(True)
    page._refresh()
    page.command.show_working(True)


def after_a_crash(window, temp):
    """The first start after one: what was not finished is offered."""
    from core import moves, unfinished
    from tools.convert import leftover, texts
    page = _page(window)
    page.clear_list()
    page.before = leftover.Before(['a.mp4'] * 7, {}, dict(page.command.choice), 12, unfinished.Left(temp / 'none.json', [], {}, 12))
    page.offer_words.setText(texts.LEFT_SOME.format(count=7, total=12))
    page.put_back.setText(texts.PUT_BACK.format(count=7))
    page._refresh()
    moves.finish(page)
    page.before = None                  # (for the next picture)


def beside(window, temp):
    """Next to the originals, with the options open."""
    options(window, temp)
    window.tool_widgets['convert'].command.beside.setChecked(True)
    _foreseen(window.tool_widgets['convert'])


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
    page._refresh()
    page.command.show_working(True)


SCENES = {'convert-empty': empty, 'convert-ready': ready, 'convert-three': three, 'convert-selected': selected, 'convert-working': working, 'convert-options': options,
          'convert-as-it-is': as_it_is, 'convert-sound': only_sound, 'convert-finished': finished,
          'convert-after-a-crash': after_a_crash, 'convert-its-turn': its_turn, 'convert-beside': beside,
          'convert-beside-working': beside_working, 'convert-many': many}
