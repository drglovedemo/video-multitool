"""Pictures of the Player for ``design/shots_qt.py``."""
from __future__ import annotations

from pathlib import Path


def _page(window):
    window.show_tool('player')
    page = window.tool_widgets['player']
    for other in (page.big, page.small):
        if other is not None:
            other.close()
    page.show_equalizer(False)
    page.session.pause()
    return page


def _wait(page):
    from design import clips
    clips.wait_for(lambda: not page.session.opening and not page.player.busy)
    clips.wait_for_frames()


def _film(temp: Path) -> Path:
    """Two sound tracks and two subtitles, with a sample video's picture."""
    from conftest import ffmpeg
    from design import clips
    folder = temp / 'film'
    path = folder / 'Harbour walk, two languages.mkv'
    if not path.exists():
        folder.mkdir(exist_ok=True)
        (folder / 'a.srt').write_text('1\n00:00:00,100 --> 00:00:20,000\nThe tide is lower than yesterday.\n', 'utf-8')
        ffmpeg('-stream_loop', '9', '-t', 20, '-i', clips.samples(temp)[0], '-f', 'lavfi', '-i', 'sine=440:d=20', '-f', 'lavfi', '-i',
               'sine=600:d=20', '-i', folder / 'a.srt', '-map', '0:v', '-map', 1, '-map', 2, '-map', 3, '-map', 3,
               '-vf', 'scale=640:-2', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-c:s', 'srt',
               '-metadata:s:a:0', 'language=eng', '-metadata:s:a:1', 'language=spa', '-metadata:s:s:0', 'language=eng',
               '-metadata:s:s:1', 'language=spa', path)
    return path


def _sound(temp: Path) -> Path:
    from conftest import ffmpeg
    path = temp / 'film' / 'Interview, take 3.m4a'
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        ffmpeg('-f', 'lavfi', '-i', 'sine=440:d=200', '-c:a', 'aac', '-b:a', '64k', path)
    return path


def _queued(window, temp):
    """The page with the samples, a film with two languages, sound alone, and a file that is gone."""
    from design import clips
    page = _page(window)
    if not len(page.session.queue):
        lost = temp / 'film' / 'Birthday.mp4'
        files = [_film(temp), *clips.samples(temp), _sound(temp)]
        lost.write_bytes(b'x')
        page.accept_files([*files, lost])
        clips.wait_for(lambda: len(page.session.queue) == len(files) + 1 and page.session.clip is not None)
        lost.unlink()
    return page


def _show(page, number: int, share: float = 0.3, *, play: bool = False):
    from design import clips
    page.session.open(page.session.queue.entries[number])
    clips.wait_for(lambda: not page.session.opening)
    if page.session.clip is not None:
        page.session.seek(share * page.session.seconds, exact=True)
    _wait(page)
    if play:
        page.session.toggle()
        clips.wait_for(lambda: page.player.playing and page.player.frame is not None and not page.player.busy, 5)
    return page


def empty(window, _temp):
    page = _page(window)
    page.session.clear()


def paused(window, temp):
    _show(_queued(window, temp), 1)


def playing(window, temp):
    page = _show(_queued(window, temp), 0, play=True)
    page.session.set_track('subtitles', 0)


def loading(window, temp):
    page = _queued(window, temp)
    page.session.loader.open = lambda _entry: None          # it never answers
    page.session.open(page.session.queue.entries[2])
    del page.session.loader.open


def long_name(window, temp):
    _show(_queued(window, temp), 4)


def upright(window, temp):
    _show(_queued(window, temp), 5)


def sound_only(window, temp):
    page = _show(_queued(window, temp), 6)
    page.session.set_muted(True)


def cannot_play(window, temp):
    page = _show(_queued(window, temp), 1)
    page.session.set_muted(False)
    page.session._failed('')


def gone(window, temp):
    page = _queued(window, temp)
    _show(page, 7)


def equalizer(window, temp):
    from tools.player import logic
    page = _show(_queued(window, temp), 3)
    page.session.set_equalizer(True, logic.PRESETS['voices'])
    page.show_equalizer(True)


def long_queue(window, temp):
    page = _show(_queued(window, temp), 1)
    page.session.queue.add([temp / f'Holiday {number:03d}.mp4' for number in range(300)])
    page.session.set_repeat('all')
    page.session.set_shuffle(True)
    page.session.queue_changed.emit()


def small_is_open(window, temp):
    page = _show(_queued(window, temp), 1)
    page.toggle_small()


def small(window, temp):
    page = _show(_queued(window, temp), 1, play=True)
    page.toggle_small()
    page.small.show_bar()
    return page.small


def big(window, temp):
    page = _show(_queued(window, temp), 0, play=True)
    page.toggle_big()
    page.big.showNormal()
    page.big.resize(window.size())
    page.session.set_track('subtitles', 0)
    return page.big


SCENES = {'player-empty': empty, 'player-paused': paused, 'player-playing': playing, 'player-loading': loading,
          'player-long-name': long_name, 'player-upright': upright, 'player-sound': sound_only, 'player-problem': cannot_play,
          'player-gone': gone, 'player-equalizer': equalizer, 'player-small-open': small_is_open, 'player-small': small,
          'player-big': big, 'player-long-queue': long_queue}
