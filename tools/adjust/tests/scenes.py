"""Pictures of Adjust for ``design/shots_qt.py``."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path


def _page(window):
    window.show_tool('adjust')
    return window.tool_widgets['adjust']


def empty(window, _temp):
    _page(window)


def wrong_file(window, temp):
    from design import clips
    page = _page(window)
    broken = Path(temp) / 'holiday.mp4'
    broken.write_bytes(b'not a video')
    page.accept_files([broken])
    clips.wait_for(lambda: page.empty_problem.text() != '')


def _sample(temp) -> Path:
    """A sample with sound: the footage itself has none."""
    from conftest import ffmpeg
    from design import clips
    source = clips.samples(temp)[0]
    path = Path(temp) / f'cape drive{source.suffix}'
    if not path.exists():
        ffmpeg('-i', source, '-f', 'lavfi', '-i', 'sine=frequency=300', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a',
               'libopus' if source.suffix == '.webm' else 'aac', '-shortest', path)
    return path


def _stop(page):
    """What a scene before this one left at work: the page takes no other video meanwhile."""
    from design import clips
    if page.job is not None and page.job.active:
        page.job.cancel()
        clips.wait_for(lambda: not page.job.active)


def _open(window, temp):
    from design import clips
    from tools.adjust import logic
    page = _page(window)
    path = _sample(temp)
    if page.clip is None or page.clip.path != Path(path).resolve():
        page._saved_choices = page.choices = logic.Choices()
        page.accept_files([path])
        clips.wait_for(lambda: page.clip is not None and page.clip.path == Path(path).resolve())
        clips.wait_for_frames()
    _stop(page)
    page.choices, page.shape, page.outcome, page.problem = logic.Choices(), 'off', None, ''
    page.job = None
    page.history.start((page.choices, page.shape))
    page._close_sound()
    page._hear()
    page._refresh()
    return page


def _settle(page, share=0.3):
    from design import clips
    page._go(share * page.clip.seconds)
    clips.wait_for(lambda: not page.player.busy and not page.view.busy())
    clips.wait_for_frames()


def loading(window, temp):
    from tools.adjust import texts
    page = _page(window)
    page.empty_words.setText(texts.OPENING)


def opened(window, temp):
    _settle(_open(window, temp))


def cropping(window, temp):
    page = _open(window, temp)
    page.options.changed.emit('shape', '1:1')
    _settle(page)


def several(window, temp):
    page = _open(window, temp)
    page.options.changed.emit('turn', 90)
    page.options.changed.emit('size', 480)
    page.options.changed.emit('speed', 1.5)
    page.options.changed.emit('sound', 'volume')
    page.options.changed.emit('volume', 160)
    _settle(page)


def evened(window, temp):
    page = _open(window, temp)
    page.options.changed.emit('sound', 'level')
    _settle(page)


def new_sound(window, temp):
    page = _open(window, temp)
    page.options.changed.emit('sound', 'replace')
    _settle(page)


def new_sound_chosen(window, temp):
    from design import clips
    page = _open(window, temp)
    song = Path(temp) / 'a long name of a song that someone saved from a trip to the mountains.m4a'
    if not song.exists():
        from conftest import ffmpeg
        ffmpeg('-f', 'lavfi', '-i', 'sine=duration=20', song)
    page.options.changed.emit('sound', 'replace')
    page.use_sound(song)
    clips.wait_for(lambda: page.choices.new_sound is not None)
    _settle(page)


def turned(window, temp):
    """A turn alone: copied, with the other way offered. (The sample is copied into the kind of file phones make.)"""
    page = _open(window, temp)
    page.options.changed.emit('turn', 90)
    _settle(page)
    stored, page.clip = page.clip, replace(page.clip, path=page.clip.path.with_suffix('.mp4'))
    page._refresh()
    page.clip = stored


def mirrored(window, temp):
    page = _open(window, temp)
    page.options.changed.emit('mirror', True)
    page.options.changed.emit('shape', '4:5')
    _settle(page)


def music(window, temp):
    from design import clips
    page = _open(window, temp)
    song = Path(temp) / 'a long name of a song that someone saved from a trip to the mountains.m4a'
    if not song.exists():
        from conftest import ffmpeg
        ffmpeg('-f', 'lavfi', '-i', 'sine=duration=20', song)
    page.options.changed.emit('sound', 'music')
    page.use_sound(song)
    clips.wait_for(lambda: page.choices.new_sound is not None)
    _settle(page)


def music_saved(window, temp):
    """The most the right column has to hold."""
    from core.encode import texts as encode_texts
    from core.encode.make import Made
    music(window, temp)
    page = window.tool_widgets['adjust']
    page.outcome = Made(Path(temp) / 'cape drive.webm', 1, 1.0, (encode_texts.HDR_TO_NORMAL, encode_texts.SUBTITLES_LEFT.format(count=2)))
    page._refresh()


def waits(window, temp):
    from core import texts as core_texts
    working(window, temp)
    page = window.tool_widgets['adjust']
    page._waits = core_texts.JOB_WAITING.format(title='Convert 12 videos')
    page.ctx.bus.status.emit('adjust', page._waits)
    page._refresh()


def working(window, temp):
    import time

    from core import jobs
    from design import clips
    from tools.adjust import texts
    page = _open(window, temp)
    page.options.changed.emit('turn', 180)
    _settle(page)

    def wait(job):
        job.report(40)
        for _ in range(600):
            job.token.check()
            time.sleep(0.05)
    page.job = page.ctx.jobs.submit(texts.JOB, texts.TITLE, wait, ask_before_close=False)
    clips.wait_for(lambda: page.job.state == jobs.RUNNING)
    page._refresh()
    page._saving(40, 75)


def done(window, temp):
    from core.encode import texts as encode_texts
    from core.encode.make import Made
    page = _open(window, temp)
    page.options.changed.emit('turn', 180)
    _settle(page)
    page.outcome = Made(Path(temp) / 'sintel trailer.mp4', 1, 1.0, (encode_texts.HDR_TO_NORMAL,))
    page._refresh()


def crowded(window, temp):
    """The most the right column has to hold."""
    from core.encode import texts as encode_texts
    from core.encode.make import Made
    new_sound_chosen(window, temp)
    page = window.tool_widgets['adjust']
    page.outcome = Made(Path(temp) / 'cape drive.webm', 1, 1.0, (encode_texts.HDR_TO_NORMAL,
                                                                  encode_texts.SUBTITLES_LEFT.format(count=2)))
    page._refresh()


def failed(window, temp):
    from core import texts as core_texts
    page = _open(window, temp)
    page.options.changed.emit('turn', 180)
    _settle(page)
    page.problem = core_texts.NOT_MADE
    page._refresh()


def long_name(window, temp):
    import shutil

    from design import clips
    page = _page(window)
    path = Path(temp) / ('A very long name of a video from a birthday party in the garden of the old house 2025 '
                         'final version.mp4')
    if not path.exists():
        shutil.copy(_sample(temp), path.with_suffix(_sample(temp).suffix))
    path = path.with_suffix(_sample(temp).suffix)
    _stop(page)
    page._saved_choices = page.choices = __import__('tools.adjust.logic', fromlist=['Choices']).Choices()
    page.accept_files([path])
    clips.wait_for(lambda: page.clip is not None and page.clip.path.name == path.name)
    page.options.changed.emit('shape', '16:9')
    _settle(page)


SCENES = {'adjust_empty': empty, 'adjust_wrong_file': wrong_file, 'adjust_loading': loading, 'adjust_opened': opened,
          'adjust_cropping': cropping, 'adjust_several': several, 'adjust_evened': evened, 'adjust_new_sound': new_sound,
          'adjust_new_sound_chosen': new_sound_chosen, 'adjust_working': working, 'adjust_done': done, 'adjust_crowded': crowded,
          'adjust_failed': failed, 'adjust_turned': turned, 'adjust_mirrored': mirrored, 'adjust_music': music,
          'adjust_music_saved': music_saved, 'adjust_waits': waits,
          'adjust_long_name': long_name}
