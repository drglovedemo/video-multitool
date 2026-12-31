"""Pictures of Song to video for ``design/shots_qt.py``."""
from __future__ import annotations

import time
from types import SimpleNamespace

NAMES = ('Night bus.mp3', 'Copper and rain (slow version).flac', 'Paper boats.wav')
LONG = 'Sunday session, take 14, both guitars and the quiet piano, mixed again after the holidays with the vocals a little lower.mp3'


def _page(window):
    window.show_tool('song_video')
    page = window.tool_widgets['song_video']
    for job in window.jobs.active():
        job.cancel()
    from design import clips
    clips.wait_for(lambda: not window.jobs.active())
    page.choice.update(shape='9:16', fit='blur', colour='black', fade_in=0, fade_out=0)
    page.shape.set_value('9:16')
    page.fit.set_value('blur')
    page._coming.drop()
    page._take_out(set(page.rows))              # (not the Clear button: no words in the bottom bar, no step to undo)
    page.history.start(None)
    return page


def _files(temp):
    from tools.song_video.tests import samples
    folder = temp / 'songs'
    if not folder.exists():
        folder.mkdir()
        for number in range(4):
            samples.painting(folder / f'picture {number + 1}.png', number, (1200, 1200) if number != 2 else (1600, 900))
        samples.beat(folder / NAMES[0], 154, 1, folder / 'picture 1.png')
        samples.beat(folder / NAMES[1], 221, 2, folder / 'picture 2.png')
        samples.beat(folder / NAMES[2], 97, 3)
        samples.beat(folder / LONG, 188, 4, folder / 'picture 4.png')
        (folder / 'broken.mp3').write_bytes(b'nothing to hear' * 50)
    return folder


def _settle(page):
    from design import clips

    from tools.song_video import rows
    clips.wait_for(lambda: page.rows and all(row.state != rows.READING for row in page.rows.values()))
    clips.wait_for(lambda: not page.drawer.busy())


def _filled(window, temp, *names, pictures=()):
    page, folder = _page(window), _files(temp)
    page.accept_files([folder / name for name in names])
    _settle(page)
    if pictures:
        page.accept_files([folder / f'picture {number}.png' for number in pictures])
        from design import clips
        clips.wait_for(lambda: len(page.row.song.pictures) == len(pictures))
        _settle(page)
    return page


def empty(window, _temp):
    _page(window)


def loading(window, temp):
    from tools.song_video import logic
    page, folder = _page(window), _files(temp)
    page._found([folder / name for name in NAMES], [], '')
    assert all(isinstance(row.song, logic.Song) for row in page.rows.values())


def one(window, temp):
    _filled(window, temp, NAMES[0])


def part(window, temp):
    """Several pictures in a marked part, with fades."""
    page = _filled(window, temp, *NAMES[:2], pictures=(3, 2, 4))
    song = page.row.song
    song.start, song.end, song.fade_in, song.fade_out = 42.0, 87.5, 2, 5
    for key, pick in page.fades.items():
        pick.set_value(getattr(song, key))
    page._go(60)
    page._changed()
    _settle(page)


def wide(window, temp):
    page = _filled(window, temp, NAMES[1])
    page.shape.set_value('16:9')
    page.choice.update(shape='16:9', fit='plain', colour='#2f4858')
    page.fit.set_value('plain')
    page._show_colour()
    page._changed()
    _settle(page)


def no_picture(window, temp):
    _filled(window, temp, NAMES[2])


def _busy(job):
    while True:
        job.token.check()
        time.sleep(0.05)


def working(window, temp):
    """One done, one being made, one waiting: nothing is really made."""
    from tools.song_video import maker
    page = _filled(window, temp, *NAMES[:2], LONG)
    first, second, third = page.rows.values()
    page.open_row(second)
    _settle(page)
    page.job = window.jobs.submit('Make 3 song videos', 'Song to video', _busy, ask_before_close=False)
    first.set_state('done', made=SimpleNamespace(path=first.song.path))
    second.set_state('working')
    third.set_state('waiting')
    page._refresh()
    page._moved(second.key, 38, maker.line(1, 3, 40))


def done(window, temp):
    page = _filled(window, temp, *NAMES[:2])
    for row in page.rows.values():
        row.made_from = row.song.order(page.look)
        row.set_state('done', made=SimpleNamespace(path=row.song.path.with_suffix('.mp4')))
    page._refresh()


def batch(window, temp):
    """Several videos were just made: the line under the list is about all of them."""
    page = _filled(window, temp, *NAMES[:2], LONG)
    for row in page.rows.values():
        row.made_from = row.song.order(page.look)
        row.set_state('done', made=SimpleNamespace(path=row.song.path.with_suffix('.mp4')))
    page._sum_up(tuple(page.rows))
    page._refresh()


def batch_failed(window, temp):
    """Two were made and the open song failed: its reason stays beside the news of all."""
    from core.errors import MultitoolError

    from tools.song_video import texts
    page = _filled(window, temp, *NAMES[:2], LONG)
    first, second, third = page.rows.values()
    first.set_state('failed', error=MultitoolError(texts.SONG_CHANGED))
    for row in (second, third):
        row.made_from = row.song.order(page.look)
        row.set_state('done', made=SimpleNamespace(path=row.song.path.with_suffix('.mp4')))
    page._sum_up(tuple(page.rows))
    page._refresh()


def failed(window, temp):
    page = _filled(window, temp, NAMES[0], 'broken.mp3')
    first, second = page.rows.values()
    first.made_from = first.song.order(page.look)
    first.set_state('done', made=SimpleNamespace(path=first.song.path))
    page.open_row(second)


def long_name(window, temp):
    _filled(window, temp, LONG, *NAMES)


def left(window, temp):
    """The app starts again after a crash."""
    from core import moves, unfinished
    from tools.song_video import leftover, texts
    page = _page(window)
    page.before = leftover.Before({}, dict(page.choice), 12, unfinished.Left(temp / 'none.json', [], {}, 12))
    page.offer_words.setText(texts.LEFT_SOME.format(count=7, total=12))
    page.put_back.setText(texts.PUT_BACK.format(count=7))
    page._refresh()
    moves.finish(page)
    page.before = None                  # (for the next picture)


SCENES = {'song-empty': empty, 'song-loading': loading, 'song-one': one, 'song-part': part, 'song-wide': wide,
          'song-no-picture': no_picture, 'song-working': working, 'song-done': done, 'song-batch': batch, 'song-batch-failed': batch_failed,
          'song-failed': failed, 'song-long-name': long_name, 'song-left': left}
