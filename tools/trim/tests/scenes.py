"""Pictures of Trim for ``design/shots_qt.py``."""
from __future__ import annotations


def _page(window):
    window.show_tool('trim')
    return window.tool_widgets['trim']


def empty(window, _temp):
    _page(window)


def _open(window, temp):
    from design import clips
    page = _page(window)
    if page.clip is None:
        page.accept_files([clips.samples(temp)[0]])
        clips.wait_for(lambda: page.clip is not None and page.keyframes is not None)
        clips.wait_for_frames()
    page.parts.all = []
    page.limit.clear()
    page.becomes.set_value('separate')
    page._way_changed('separate')
    return page


def _mark(page, *places):
    from tools.trim import logic
    page.parts.all = [logic.Part(start * page.clip.seconds, end * page.clip.seconds) for start, end in places]
    page._changed()


def _go(page, share):
    from design import clips
    page._go(share * page.clip.seconds)
    clips.wait_for(lambda: not page.player.busy)
    clips.wait_for_frames()


def exact(window, temp):
    page = _open(window, temp)
    page.how.set_value('exact')
    _mark(page, (0.14, 0.32), (0.55, 0.76))
    _go(page, 0.3)


def unmarked(window, temp):
    page = _open(window, temp)
    page.how.set_value('exact')
    _mark(page)
    _go(page, 0.3)


def volume(window, temp):
    """Listening softly. In a low window the line stands over the speaker."""
    page = _open(window, temp)
    _mark(page, (0.14, 0.32))
    _go(page, 0.3)
    page.volume.listening.set_volume(40)
    if page.volume.small:
        page.volume.over.open()


def lossless(window, temp):
    page = _open(window, temp)
    page.how.set_value('lossless')
    _mark(page, (0.14, 0.32), (0.55, 0.76))
    _go(page, 0.63)


def many(window, temp):
    """Narrow parts side by side: the words give way."""
    page = _open(window, temp)
    page.how.set_value('lossless')
    _mark(page, (0.02, 0.05), (0.06, 0.12), (0.2, 0.24), (0.25, 0.31), (0.5, 0.7), (0.93, 1.0))
    _go(page, 0.6)


def saved(window, temp):
    from core import encode
    from tools.trim import logic
    exact(window, temp)
    page = _page(window)
    page.outcome = logic.Outcome(tuple(encode.Made(page.clip.path, 81_000_000, part.end - part.start, ()) for part in page.parts))
    page._refresh()


def together(window, temp):
    page = _open(window, temp)
    page.how.set_value('exact')
    page.limit.setText('100 MB')
    _mark(page, (0.14, 0.32), (0.55, 0.76))
    page._way_changed('together')
    page.becomes.set_value('together')
    _go(page, 0.3)


def cut_out(window, temp):
    together(window, temp)
    page = _page(window)
    page.limit.clear()
    page.becomes.set_value('cut_out')
    page._way_changed('cut_out')


def wrong_time(window, temp):
    """A typed time that cannot be: it stays, and nothing is saved."""
    together(window, temp)
    mark = _page(window).strip._times[0][1]
    mark.edit()
    mark.field.setText('1:75')
    _page(window).press()


def damaged(window, temp):
    from core.widgets import set_role
    from tools.trim import texts
    unmarked(window, temp)
    page = _page(window)
    page.rate.setText(texts.STOPS.format(time='0:04'))
    set_role(page.rate, 'warning')


def split(window, temp):
    """The small window by itself: pictures are taken of the page, so it lies on it here."""
    from PySide6.QtCore import Qt
    from tools.trim.split_window import SplitWindow
    page = _open(window, temp)
    _mark(page, (0.14, 0.32))
    small = SplitWindow(page.clip, page.parts.length, True, page)
    small.setWindowFlags(Qt.WindowType.Widget)
    small.setAutoFillBackground(True)
    small.move(250, 120)
    small.show()


SCENES = {'trim-together': together, 'trim-cut-out': cut_out, 'trim-damaged': damaged, 'trim-wrong-time': wrong_time, 'trim-empty': empty, 'trim-volume': volume, 'trim-unmarked': unmarked, 'trim-exact': exact, 'trim-lossless': lossless, 'trim-many': many, 'trim-saved': saved, 'trim-split': split}
