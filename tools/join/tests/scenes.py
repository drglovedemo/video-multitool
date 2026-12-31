"""Pictures of Join for ``design/shots_qt.py``."""
from __future__ import annotations

import shutil
import time
from dataclasses import replace
from types import SimpleNamespace

LONG = 'Holiday at the lake with everybody, second day, the long walk around the northern shore before the rain came.webm'


def _page(window):
    window.show_tool('join')
    page = window.tool_widgets['join']
    for job in window.jobs.active():
        job.cancel()
    page.job = None
    page.clear_list()
    return page


def _filled(window, temp, paths=None):
    from design import clips
    page = _page(window)
    paths = paths or clips.samples(temp)
    page.accept_files(paths)
    clips.wait_for(lambda: len(page.list.rows) == len(paths) and all(row.ready or row.error for row in page.list.rows)
                   and not page._soon.isActive())
    clips.wait_for_frames()
    return page


def _busy(job):
    while True:
        job.token.check()
        time.sleep(0.05)


def empty(window, _temp):
    _page(window)


def differ(window, temp):
    _filled(window, temp)


def match(window, temp):
    from design import clips
    first = clips.samples(temp)[0]
    others = [first.with_name(name) for name in ('Morning, part 2.webm', LONG)]
    for other in others:
        shutil.copyfile(first, other)
    _filled(window, temp, [first, *others])


def reading(window, temp):
    page = _filled(window, temp)
    row = page.list.rows[2]
    row.look = None
    row.release()
    page._changed()


def unreadable(window, temp):
    from design import clips
    broken = temp / 'Interview.mp4'
    broken.write_bytes(b'nothing' * 100)
    _filled(window, temp, [*clips.samples(temp)[:2], broken])


def working(window, temp):
    page = _filled(window, temp)
    page.job = window.jobs.submit('Join 5 clips', 'Join', _busy, ask_before_close=False)
    page._refresh()
    page._moved(47.0, 160)


def done(window, temp):
    page = _filled(window, temp)
    page.job = SimpleNamespace(state='Done', active=False, error='', problem=None, result=SimpleNamespace(
        path=page.list.rows[0].path.with_name('Cape Kiwanda drone, joined.mp4'), size=612_000_000, seconds=640.0, notes=()))
    page._over()


def failed(window, temp):
    from tools.join import plan, texts
    page = _filled(window, temp)
    page.job = SimpleNamespace(state='Failed', active=False, error='', result=None,
                               problem=plan.ClipProblem(1, texts.DAMAGED.format(time='0:48'), 48.0))
    page._over()


def short_sound(window, temp):
    """The pictures match, the sound cannot be copied."""
    match(window, temp)
    page = window.tool_widgets['join']
    for row in page.list.rows:
        row.look = replace(row.look, leads=(0.0,), tails=(((1.0, 1.02),),))
    page._changed()


def subtitles(window, temp):
    """The longest that is ever said about what happens."""
    from core.media import SubtitleTrack
    page = _filled(window, temp)
    row = page.list.rows[1]
    clip = replace(row.look.clip, subtitles=(SubtitleTrack(2, 'subrip', True),))
    row.look = replace(row.look, clip=replace(clip, audio=clip.audio * 2))
    page._changed()


def left(window, temp):
    """The app starts again after a crash."""
    from core import moves, unfinished
    from tools.join import leftover, texts
    page = _page(window)
    page.before = leftover.Before(['a.mp4'] * 12, None, unfinished.Left(temp / 'none.json', [], {}, 12))
    page.offer_words.setText(texts.LEFT.format(count=12))
    page._show()
    moves.finish(page)
    page.before = None                  # (for the next picture)


def gone(window, temp):
    """A clip of the list of the last start is no longer there."""
    from design import clips
    page = _page(window)
    paths = clips.samples(temp)[:2]
    page._add_rows([*paths, temp / 'A clip that was moved away.mp4'])
    clips.wait_for(lambda: len(page.list.rows) == 3 and all(row.ready or row.error for row in page.list.rows)
                   and not page._soon.isActive())
    clips.wait_for_frames()


SCENES = {f'join-{scene.__name__}': scene
          for scene in (empty, reading, match, short_sound, differ, subtitles, unreadable, gone, working, done, failed, left)}
