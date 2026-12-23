"""Pictures of GIFs & frames for ``design/shots_qt.py`` and for the test of cut-off words."""
from __future__ import annotations


def _page(window):
    window.show_tool('gifs')
    return window.tool_widgets['gifs']


def empty(window, _temp):
    _page(window)


def _open(window, temp, video: int = 0, share: float = 0.3, **choice):
    """The page with a sample video, the choices set and nothing marked."""
    from design import clips
    page = _page(window)
    path = clips.samples(temp)[video]
    if page.clip is None or page.clip.path != path:
        page.accept_files([path])
        clips.wait_for(lambda: page.clip is not None and page.clip.path == path)
    from tools.gifs import logic
    page.choice.update(logic.DEFAULTS, **choice)
    page.options.mode.set_value(page.choice['mode'])
    page.options.which.set_value(page.choice['which'])
    page.options.format.set_value(page.choice['format'])
    page.options.limit.setText(page.choice['limit'])
    for key in ('every', 'across', 'down'):
        getattr(page.options, key).setValue(page.choice[key])
    page.options.picture.set_value(page.choice['picture'])
    if page.job is not None and page.job.active:           # the stand-in of the picture before
        page.job.cancel()
        clips.wait_for(lambda: not page.job.active, 10)
    page.ctx.bus.status.emit('gifs', '')
    page.marked, page.outcome, page.job = None, None, None
    page._changed()
    _go(page, share)
    return page


def _go(page, share):
    from design import clips
    page._go(share * page.clip.seconds)
    clips.wait_for(lambda: not page.player.busy)
    clips.wait_for_frames()


def _mark(page, start: float, end: float):
    from tools.gifs import logic
    page.marked = logic.Part(start * page.clip.seconds, end * page.clip.seconds)
    page._changed()


def gif(window, temp):
    page = _open(window, temp)
    _mark(page, 0.14, 0.42)
    _go(page, 0.3)


def fit(window, temp):
    page = _open(window, temp, format='webp', loop='once', limit='2')
    _mark(page, 0.2, 0.5)
    _go(page, 0.3)


def stills(window, temp):
    page = _open(window, temp, mode='stills', which='every', every=1, picture='jpg')
    _mark(page, 0.1, 0.8)
    _go(page, 0.4)


def frame(window, temp):
    _open(window, temp, share=0.55, mode='stills')


def sheet(window, temp):
    _open(window, temp, mode='sheet')


def _stand_in_job(page):
    """A job that only says where it is, so the picture always shows the same moment."""
    import threading

    from core.jobs import RUNNING
    from design import clips
    from tools.gifs import texts
    release = threading.Event()

    def work(job):
        job.report(55)
        for _ in range(250):            # ends by itself after the picture is taken
            if release.wait(0.02) or job.token.cancelled:
                break

    page.job = page.ctx.jobs.submit(texts.JOB_GIF, texts.TITLE, work, ask_before_close=False)
    clips.wait_for(lambda: page.job.state == RUNNING, 10)
    return release


def working(window, temp):
    from design import clips
    from tools.gifs import texts
    page = _open(window, temp)
    _mark(page, 0.14, 0.42)
    release = _stand_in_job(page)
    page._refresh()
    page._moved(55.0, f'{texts.STATUS_ANIMATION.format(kind="GIF")}')
    clips.wait_for(lambda: False, 0.2)
    del release                         # the job ends by itself


def done(window, temp):
    from design import clips
    page = _open(window, temp, size=320, rate=10.0)
    _mark(page, 0.2, 0.34)
    page.press()
    clips.wait_for(lambda: page.outcome is not None, 180)
    clips.wait_for_frames()


def notes(window, temp):
    """The most the page has to say after making one."""
    from tools.gifs import texts
    from tools.gifs.ui import Outcome
    done(window, temp)
    page = window.tool_widgets['gifs']
    page.outcome = Outcome(page.outcome.said, (texts.MADE_SMALLER.format(width=240, height=134, rate='10'),
                                               texts.SMALL_DAMAGE, texts.NOTHING_MOVES), page.outcome.paths)
    page._refresh()


def failed(window, temp):
    from tools.gifs import texts
    from tools.gifs.ui import Outcome
    page = _open(window, temp, limit='0.02')
    _mark(page, 0.1, 0.6)
    page.outcome = Outcome(texts.CANNOT_FIT.format(width=240, height=134, rate='10', limit='20 KB', smallest='310 KB') + ' '
                           + texts.CANNOT_FIT_PART.format(seconds='1.5'), wrong=True)
    page._refresh()


def too_long(window, temp):
    page = _open(window, temp, video=3)
    _mark(page, 0.0, 1.0)


def long_name(window, temp):
    page = _open(window, temp, video=3)
    _mark(page, 0.1, 0.5)


SCENES = {'gifs-empty': empty, 'gifs-gif': gif, 'gifs-fit': fit, 'gifs-stills': stills, 'gifs-frame': frame,
          'gifs-sheet': sheet, 'gifs-working': working, 'gifs-done': done, 'gifs-notes': notes, 'gifs-failed': failed,
          'gifs-too-long': too_long, 'gifs-long-name': long_name}
