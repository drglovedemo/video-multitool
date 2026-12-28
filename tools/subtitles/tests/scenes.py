"""Pictures of Subtitles for ``design/shots_qt.py``."""
from __future__ import annotations

import time

from PySide6.QtWidgets import QLineEdit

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
        ffmpeg('-i', plain, '-f', 'lavfi', '-i', 'anullsrc', '-shortest', '-c:v', 'copy', '-c:a', 'aac', folder / 'Harbour with sound.mp4')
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
    for entry in page.entries:
        entry.unsaved = False               # nobody is there to answer a question about corrections
    page.outcome = None
    _no_offer(page)
    page.how.set_value(how)
    page._choose('how', how)
    if video:
        page._forget()                      # (else the wait below could end before the same video is opened again)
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
    page.table.show_cues(())
    page.transport.show_cues()
    page.still.show_picture(None)
    page.entry.show_state()
    page._refresh()


def working(window, temp):
    from tools.subtitles import texts
    page, _ = _page(window, temp, how='burn')
    page.job = window.jobs.submit('Add subtitles to the picture', 'Subtitles', _busy, ask_before_close=False)
    page._now_doing(texts.STATUS['burn'])
    page._refresh()
    page._moved(38.0, 40)


def refused(window, temp):
    """Files were dropped while it works."""
    working(window, temp)
    window.take_files([str(_files(temp) / 'Upright.mp4')])


def half(window, temp):
    """A download that stopped, put in as far as it goes."""
    from design import clips
    from conftest import ffmpeg
    folder = _files(temp)
    if not (folder / 'Half.mp4').exists():
        ffmpeg('-i', folder / 'Harbour with sound.mp4', '-c', 'copy', '-movflags', '+faststart', folder / 'whole.mp4')
        data = (folder / 'whole.mp4').read_bytes()
        (folder / 'Half.mp4').write_bytes(data[:len(data) * 4 // 5])
    page, _ = _page(window, temp, 'Half.mp4', 'harbour.en.srt')
    page.press()
    clips.wait_for(lambda: not page.working() and page.outcome is not None)
    settle(page)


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


def _with_speech(window, temp, **how):
    """What the computer wrote down, with its small mistakes."""
    from core.subtitles import cues
    page, _ = _page(window, temp, 'Harbour with sound.mp4', **how)
    said = cues.parse(srt([line for line in LINES if line != '♪']).replace('asleep', 'a sleep'), 'srt')
    page._heard((said, 'en'))
    settle(page)
    return page


def heard(window, temp):
    page = _with_speech(window, temp)
    page.table.selectRow(1)
    settle(page)


def corrected(window, temp):
    from tools.subtitles import edit
    page = _with_speech(window, temp, how='take')
    page.table.selectRow(0)
    page._correct(lambda words, rows: (edit.say(words, 0, LINES[0]), rows))
    page.table.setFocus()
    page.table.setCurrentIndex(page.lines.index(3, 2))
    settle(page)
    page.table.edit(page.lines.index(3, 2))


def deleted(window, temp):
    page = _with_speech(window, temp)
    page.table.selectAll()
    page._delete()
    settle(page)


def listening(window, temp):
    from tools.subtitles import texts
    page, _ = _page(window, temp, 'Harbour with sound.mp4')
    page.job = window.jobs.submit('Speech', 'Subtitles', _busy, ask_before_close=False)
    page._now_doing(texts.LISTENING)
    page._refresh()
    page._moved(38.0, 240)


def fetch_failed(window, temp):
    from core.errors import MultitoolError
    from tools.subtitles import texts
    page, _ = _page(window, temp, 'Harbour with sound.mp4')
    page.outcome, page._stopped = MultitoolError(texts.NOT_REACHED.format(host='huggingface.co')), False
    page._refresh()


def _ask(window, temp, here=(), runs=True, model='small', tracks=()):
    from tools.subtitles import engine
    from tools.subtitles.speech_window import SpeechWindow
    real = engine.missing, engine.models, engine.size, engine.can_run
    engine.missing = lambda name: () if name in here else (engine.MODELS[name],) if here else (engine.MODELS[name], engine.SILENCE, engine.WINDOWS)
    engine.models, engine.size, engine.can_run = lambda: tuple(here), lambda: 215_000_000 if here else 0, lambda: runs
    page, _ = _page(window, temp, 'Harbour with sound.mp4')
    try:
        dialog = SpeechWindow(page.ctx, window, tracks=tracks)
        dialog.model.set_value(model)
        dialog._refresh()
    finally:
        engine.missing, engine.models, engine.size, engine.can_run = real
    dialog.open()
    return dialog


def ask(window, temp):
    return _ask(window, temp)


def ask_exact(window, temp):
    return _ask(window, temp, here=('small',), model='turbo')


def ask_again(window, temp):
    return _ask(window, temp, here=('small',))


def ask_without(window, temp):
    return _ask(window, temp, runs=False)


def ask_tracks(window, temp):
    return _ask(window, temp, here=('small',), tracks=('1. English', '2. Spanish, the director talks about the film'))


def offered(window, temp):
    from pathlib import Path
    from tools.subtitles import recovery
    page, _ = _page(window, temp, None)
    page._forget()
    page.stack.setCurrentIndex(0)
    page.offer.some = [recovery.Before(Path('Harbour at night, second version.mkv'), (), None)]
    page.offer._show()
    page._refresh()


def _no_offer(page):
    page.offer.some = []
    page.offer._show()


def typing(window, temp):
    """The first line by hand, half written."""
    page, _ = _page(window, temp, 'Harbour, no words.mp4')
    page._write_by_hand()
    settle(page)
    box = page.table.viewport().findChildren(QLineEdit)[-1]
    box.setText('The harbour at')


def by_hand(window, temp):
    from core.subtitles.cues import Cue
    page, _ = _page(window, temp, 'Harbour, no words.mp4', how='burn')
    page._write_by_hand()
    page.table.fresh = None
    page._wrote(Cue(0, 2.5, 'The harbour at night'))
    page._wrote(Cue(4, 5.5, 'The end'))
    settle(page)


def playing(window, temp):
    from design import clips
    page, _ = _page(window, temp, 'Harbour at night.mkv')
    page.table.selectRow(2)
    settle(page)
    page.transport.toggle()
    clips.wait_for(lambda: page.still.playing and page.still.film.isVisible() and page.transport.at > 1.7)


def beside(window, temp):
    import shutil
    folder = _files(temp)
    for language, name in (('en', 'harbour.en.srt'), ('es', 'harbour.es.srt')):
        shutil.copyfile(folder / name, folder / f'Harbour with sound.{language}.srt')
    _page(window, temp, 'Harbour with sound.mp4')
    for language in ('en', 'es'):
        (folder / f'Harbour with sound.{language}.srt').unlink()


def wrong_time(window, temp):
    from tools.subtitles.lines import START
    page, _ = _page(window, temp)
    page._time(1, START, 'soon')


def waiting(window, temp):
    from core import texts
    page, _ = _page(window, temp, how='burn')
    page.job = window.jobs.submit('Add subtitles to the picture', 'Subtitles', _busy, ask_before_close=False)
    page._waits = texts.JOB_WAITING.format(title='Convert: Harbour at night, second version.mkv')
    page._refresh()


SCENES = {'subs-empty': empty, 'subs-reading': reading, 'subs-put': put, 'subs-burn': burn, 'subs-upright': upright, 'subs-take': take,
          'subs-none': none, 'subs-working': working, 'subs-done': done, 'subs-no-font': no_font, 'subs-failed': failed, 'subs-long-name': long_name,
          'subs-heard': heard, 'subs-corrected': corrected, 'subs-deleted': deleted, 'subs-listening': listening,
          'subs-fetch-failed': fetch_failed, 'subs-ask': ask, 'subs-ask-exact': ask_exact, 'subs-ask-again': ask_again,
          'subs-ask-without': ask_without, 'subs-ask-tracks': ask_tracks, 'subs-offered': offered, 'subs-typing': typing,
          'subs-by-hand': by_hand, 'subs-playing': playing, 'subs-beside': beside, 'subs-wrong-time': wrong_time, 'subs-waiting': waiting,
          'subs-refused': refused, 'subs-half': half}
