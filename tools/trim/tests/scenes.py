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


SCENES = {'trim-empty': empty, 'trim-unmarked': unmarked, 'trim-exact': exact, 'trim-lossless': lossless, 'trim-many': many, 'trim-saved': saved}
