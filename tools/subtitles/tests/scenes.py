"""Pictures of Subtitles for ``design/shots_qt.py``."""
from __future__ import annotations

import time

LINES = ('I thought you would be asleep by now.', "The last bus left at <i>ten past one</i>.\nI walked.", 'All the way from the harbour?',
         'It is not that far. And the rain stopped.', "You could have called, you know.", 'My phone was off.', '♪',
         'There is soup on the stove.', 'What time do you leave tomorrow?', "Early. Don't get up.")
SPANISH = ('Pensé que ya estarías dormida.', 'El último autobús salió a la <i>una y diez</i>.\nMe vine caminando.', '¿Desde el puerto?',
           'No está tan lejos. Y ya no llueve.', 'Podrías haber llamado, ¿sabes?', 'Mi teléfono estaba apagado.', '♪',
           'Hay sopa en la estufa.', '¿A qué hora te vas mañana?', 'Temprano. No te levantes.')
JAPANESE = ('もう寝ていると思った。', '最終バスは一時十分に出た。')
LONG = 'The harbour at night, second version with the corrected colours and the new ending, final final.es.srt'


def stamp(seconds: float) -> str:
    return f'00:00:{int(seconds):02},{round(seconds % 1 * 1000):03}'


def srt(lines, each: float = 0.55) -> str:
    return ''.join(f'{number + 1}\n{stamp(number * each)} --> {stamp(number * each + each - 0.05)}\n{line}\n\n' for number, line in enumerate(lines))


def _files(temp):
    from conftest import ffmpeg
    from design import clips
    folder = temp / 'subtitles'
    if not folder.exists():
        folder.mkdir()
        (folder / 'harbour.en.srt').write_text(srt(LINES), 'utf-8')
        (folder / 'harbour.es.srt').write_bytes(srt(SPANISH[:6]).encode('cp1252'))
        (folder / LONG).write_text(srt(SPANISH), 'utf-8')
        (folder / 'harbour.ja.srt').write_text(srt(JAPANESE), 'utf-8')
        plain = folder / 'plain.mp4'
        source = next((path for path in clips.samples(temp) if path.exists()), None)
        ffmpeg('-stream_loop', -1, '-i', source, '-t', 6, '-an', '-vf', 'scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720',
               '-r', 25, '-c:v', 'libx264', '-preset', 'veryfast', plain)
        ffmpeg('-i', plain, '-i', folder / 'harbour.en.srt', '-map', '0:v', '-map', '1', '-c', 'copy', '-metadata:s:s:0', 'language=eng',
               folder / 'Harbour at night.mkv')
        ffmpeg('-i', plain, '-map', '0:v', '-c', 'copy', folder / 'Harbour, no words.mp4')
        ffmpeg('-i', plain, '-vf', 'crop=404:720,scale=606:1080', '-t', 6, folder / 'Upright.mp4')
    return folder


def _page(window, temp, video='Harbour at night.mkv', *files, how='put'):
    from design import clips
    window.show_tool('subtitles')
    page = window.tool_widgets['subtitles']
    for job in window.jobs.active():
        job.cancel()
    clips.wait_for(lambda: not window.jobs.active())
    folder = _files(temp)
    page.outcome = None
    page.how.set_value(how)
    page._choose('how', how)
    if video:
        page.accept_files([str(folder / name) for name in (video, *files)])
        clips.wait_for(lambda: page.clip is not None and not window.jobs.active() and page.clip.path.name == video)
        settle(page)
    return page, folder


def settle(page):
    from design import clips
    from tools.subtitles import entries
    clips.wait_for(lambda: page.entry is None or page.entry.state != entries.READING)
    clips.wait_for(lambda: not page.errands.busy())


def empty(window, temp):
    page, _ = _page(window, temp, None)
    page._forget()
    page.stack.setCurrentIndex(0)
    page._refresh()


def put(window, temp):
    page, _ = _page(window, temp, 'Harbour at night.mkv', 'harbour.es.srt')
    page.table.selectRow(1)
    settle(page)


def burn(window, temp):
    page, _ = _page(window, temp, how='burn')
    page.look.picked.emit('box')
    page.table.selectRow(1)
    settle(page)


def upright(window, temp):
    page, _ = _page(window, temp, 'Upright.mp4', 'harbour.en.srt', how='burn')
    page.look.picked.emit('outline')
    page.table.selectRow(1)
    settle(page)


def take(window, temp):
    _page(window, temp, how='take')


def none(window, temp):
    _page(window, temp, 'Harbour, no words.mp4')


def reading(window, temp):
    from tools.subtitles import entries
    page, _ = _page(window, temp)
    page.entry.state, page.entry.taken = entries.READING, None
    page.lines.show_cues(())
    page.still.show_picture(None)
    page.entry.show_state()
    page._refresh()


def working(window, temp):
    page, _ = _page(window, temp, how='burn')
    page.job = window.jobs.submit('Burn subtitles', 'Subtitles', _busy, ask_before_close=False)
    page._refresh()
    page._moved(38.0, 40)


def _busy(job):
    while not job.token.cancelled:
        time.sleep(0.02)


def done(window, temp):
    from pathlib import Path
    page, _ = _page(window, temp)
    page.outcome, page.notes = Path('Harbour at night with subtitles.mkv'), ()
    page._refresh()


def no_font(window, temp):
    _page(window, temp, 'Harbour, no words.mp4', 'harbour.ja.srt', how='burn')


def failed(window, temp):
    page, folder = _page(window, temp, 'Harbour, no words.mp4')
    (folder / 'notes.srt').write_text('Call the dentist. Buy milk.', 'utf-8')
    page.accept_files([str(folder / 'notes.srt')])
    settle(page)


def long_name(window, temp):
    _page(window, temp, 'Harbour at night.mkv', 'harbour.en.srt', LONG)


SCENES = {'subs-empty': empty, 'subs-reading': reading, 'subs-put': put, 'subs-burn': burn, 'subs-upright': upright, 'subs-take': take,
          'subs-none': none, 'subs-working': working, 'subs-done': done, 'subs-no-font': no_font, 'subs-failed': failed, 'subs-long-name': long_name}
