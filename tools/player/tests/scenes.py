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
    if page.queue.find.isVisible():
        page.queue.close_find()
    page.session.set_row_height('roomy')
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
    new, _there = page.session.queue.add([temp / f'Holiday {number:03d}.mp4' for number in range(300)])
    for number, entry in enumerate(new):                # they are only names: as if they had been read
        entry.seconds, entry.looked, entry.asked = 65.0 + 7 * number % 400, True, True
    page.session._new_queue()
    page.session.set_shuffle(True)


def _songs(temp: Path) -> list[Path]:
    from conftest import ffmpeg
    from design import clips
    made = []
    for number, (title, artist) in enumerate((('Lanterns on the Water', 'The Tides'), ('Night Train to the Coast', 'Mira Sol'), ('Canción de cuna', 'Los Faros'))):
        song = temp / 'film' / f'{number + 1:02d}.mp3'
        song.parent.mkdir(exist_ok=True)
        if not song.exists():
            cover = song.with_suffix('.jpg')
            ffmpeg('-i', clips.samples(temp)[number], '-frames:v', 1, '-vf', 'crop=min(iw\\,ih):min(iw\\,ih),scale=600:600', cover)
            ffmpeg('-i', cover, '-f', 'lavfi', '-i', f'sine=440:d={200 + 31 * number}', '-map', 0, '-map', 1, '-c:v', 'copy', '-c:a', 'libmp3lame', '-b:a', '64k',
                   '-metadata', f'title={title}', '-metadata', f'artist={artist}', '-disposition:v', 'attached_pic', song)
        made.append(song)
    return made


def songs(window, temp):
    from design import clips
    page = _page(window)
    page.session.clear()
    files = [*_songs(temp), _film(temp)]
    page.accept_files(files)
    clips.wait_for(lambda: len(page.session.queue) == len(files))
    _show(page, 0, play=True)
    clips.wait_for(lambda: page.session.cover is not None and page.session.times.complete and len(page.session.pictures) == len(files))
    page.session.pause()


def compact(window, temp):
    from design import clips
    page = _queued(window, temp)
    page.session.set_row_height('compact')
    _show(page, 1)
    clips.wait_for(lambda: page.session.loader._thread is None)


def row_buttons(window, temp):
    """The buttons on the row under the mouse, and the way back to the playing file."""
    long_queue(window, temp)
    page = window.tool_widgets['player']
    listed = page.queue.list
    listed.verticalScrollBar().setValue(180)
    listed.keys.over(listed.visualRect(listed.indexAt(listed.viewport().rect().center())).center())


def boost(window, temp):
    from tools.player import logic
    page = _show(_queued(window, temp), 3)
    page.session.set_volume(100)
    page.session.set_equalizer(True, logic.PRESETS['bass'])
    page.show_equalizer(True)


def file_info(window, temp):
    from core.details import DetailsDialog
    from design import clips
    page = _show(_queued(window, temp), 0)
    page.session.inform(page.session.current)
    clips.wait_for(lambda: window.findChild(DetailsDialog) is not None)
    return window.findChild(DetailsDialog)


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


def search(window, temp):
    page = _show(_queued(window, temp), 1)
    page.queue.open_find()
    page.queue.find.setText('e')


def search_empty(window, temp):
    search(window, temp)
    window.tool_widgets['player'].queue.find.setText('zebra')


def went_on(window, temp):
    page = _show(_queued(window, temp), 1)
    page.queue.close_find()
    page.session.resumed = 754.0
    page.session.changed.emit()


def cover(window, temp):
    from conftest import ffmpeg
    from design import clips
    song = temp / 'film' / 'Evening, live.mp3'
    page = _page(window)
    page.queue.close_find()
    page.accept_files([_film(temp)])
    if not song.exists():
        ffmpeg('-i', clips.samples(temp)[0], '-frames:v', 1, '-vf', 'scale=640:-2', song.with_suffix('.jpg'))
        ffmpeg('-i', song.with_suffix('.jpg'), '-f', 'lavfi', '-i', 'sine=440:d=200', '-map', 0, '-map', 1, '-c:v', 'copy', '-c:a', 'libmp3lame', '-b:a', '64k', '-disposition:v', 'attached_pic', song)
    page.accept_files([song])
    clips.wait_for(lambda: any(entry.path == song for entry in page.session.queue.entries))
    _show(page, len(page.session.queue) - 1)
    clips.wait_for(lambda: page.session.cover is not None)


def _chapters(page):
    page.session.chapters = [(0.0, 'Arrival'), (0.35 * page.session.seconds, 'The old harbour'), (0.7 * page.session.seconds, 'Evening')]
    page.session.changed.emit()


def chapters(window, temp):
    _chapters(_show(_queued(window, temp), 1))


def big_sign(window, temp):
    made = big(window, temp)
    _chapters(window.tool_widgets['player'])
    made.sign.STAYS = 60000
    made.session.louder(-1)
    return made


def own_settings(window, temp):
    equalizer(window, temp)
    page = window.tool_widgets['player']
    page.session.keep_preset('Kitchen')
    page.equalizer.ask_name()


def cleared(window, temp):
    _queued(window, temp).session.clear()


SCENES = {'player-empty': empty, 'player-paused': paused, 'player-playing': playing, 'player-loading': loading,
          'player-long-name': long_name, 'player-upright': upright, 'player-sound': sound_only, 'player-problem': cannot_play,
          'player-gone': gone, 'player-equalizer': equalizer, 'player-small-open': small_is_open, 'player-small': small,
          'player-big': big, 'player-search': search, 'player-search-empty': search_empty, 'player-went-on': went_on, 'player-chapters': chapters,
          'player-big-sign': big_sign, 'player-cover': cover, 'player-equalizer-own': own_settings, 'player-long-queue': long_queue,
          'player-cleared': cleared, 'player-row-buttons': row_buttons, 'player-compact': compact, 'player-songs': songs, 'player-boost': boost,
          'player-file-info': file_info}
