"""The line editor and "Write from speech" on the page. Whisper itself is a stand-in here."""
import tempfile
import threading
from pathlib import Path

import pytest
from PySide6.QtCore import QItemSelectionModel
from PySide6.QtWidgets import QLabel

from conftest import make_clip
from core import proc, safety
from core.errors import MediaError
from core.subtitles import cues
from tools.subtitles import engine, speech, texts
from tools.subtitles import speech_window as window_module
from tools.subtitles import ui as page_module
from core.subtitles.cues import Cue, Words
from tools.subtitles.lines import WORDS
from tools.subtitles.tests.test_page import add, folder, page, press, settle      # noqa: F401 (fixtures)

pytestmark = pytest.mark.gui
HEARD = Words('srt', (Cue(0.5, 1.5, 'Hello their.'), Cue(2, 3.5, 'How are you? Fine.')))


def pick(page, *rows):          # noqa: F811
    picks = page.table.selectionModel()
    picks.clear()
    for row in rows:
        picks.select(page.lines.index(row, 0), QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)


def starts(page):               # noqa: F811
    return [cue.start for cue in page.lines.cues]


@pytest.fixture
def opened(page, qtbot, folder):        # noqa: F811
    add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')
    return page


def test_other_words_in_a_line(opened, qtbot):
    page = opened               # noqa: F811
    index = page.lines.index(1, WORDS)
    page.table.edit(index)
    box = page.table.focusWidget() if page.table.state() == page.table.State.EditingState else None
    assert page.table.state() == page.table.State.EditingState and box is not None
    pick(page, 1)
    page.lines.setData(index, 'So long / and thanks')
    qtbot.waitUntil(lambda: page.lines.cues[1].text == 'So long\nand thanks', timeout=5000)
    assert page.entry.unsaved and page.note.text() == texts.CHANGED and page.chosen() == [1] and not page.encoding.isEnabled()
    page.correcting.undo.click()
    assert page.lines.cues[1].text == 'Good <i>bye</i>' and not page.entry.unsaved and page.encoding.isEnabled()
    assert not page.correcting.undo.isEnabled()
    page._redo()
    assert page.lines.cues[1].text == 'So long\nand thanks' and page.entry.unsaved and page.correcting.undo.isEnabled()
    page._redo()                                            # there is nothing more
    page._undo()
    page.lines.setData(index, 'Another way')
    qtbot.waitUntil(lambda: page.lines.cues[1].text == 'Another way', timeout=5000)
    page._redo()                                            # a new correction ends what could come back
    assert page.lines.cues[1].text == 'Another way'


def test_moving_dividing_and_deleting(opened, qtbot):
    page, bar = opened, opened.correcting       # noqa: F811
    bar.later.click()
    assert starts(page) == [1, 2.5]
    bar.whose.set_value('on')
    bar.step.set_value('1')
    pick(page, 1)
    bar.later.click()
    assert starts(page) == [1, 3.5] and page.chosen() == [1]
    bar.whose.set_value('chosen')
    pick(page, 0)
    bar.earlier.click()
    bar.earlier.click()
    assert starts(page) == [0, 3.5]
    pick(page, 1)
    assert bar.divide.isEnabled()
    bar.divide.click()
    assert [cue.text for cue in page.lines.cues] == ['Hello', 'Good', 'bye']
    pick(page, 0, 2)
    assert not bar.divide.isEnabled()
    bar.delete.click()
    assert [cue.text for cue in page.lines.cues] == ['Good']
    pick(page, 0)
    bar.delete.click()
    assert page.lines.rowCount() == 0 and page.note.text() == texts.ALL_DELETED and not page.main.isEnabled()
    bar.undo.click()
    assert page.lines.rowCount() == 1 and page.main.isEnabled()


def test_the_corrected_lines_are_saved_and_the_first_file_stays(opened, qtbot, folder):        # noqa: F811
    page = opened               # noqa: F811
    before = (folder / 'words.en.srt').read_bytes()
    page.correcting.later.click()
    page.how.set_value('take')
    page._choose('how', 'take')
    assert page.has_unsaved()
    press(page, qtbot)
    assert cues.read(page.outcome).cues[0].start == 1 and (folder / 'words.en.srt').read_bytes() == before and not page.has_unsaved()


def test_corrections_are_not_lost_without_a_question(opened, qtbot, folder, monkeypatch):       # noqa: F811
    page, asked = opened, []            # noqa: F811
    monkeypatch.setattr(page_module, 'confirm', lambda *args, **kwargs: asked.append(args) or False)
    assert page.can_close() and not asked
    page.correcting.later.click()
    assert not page.can_close() and len(asked) == 1
    with monkeypatch.context() as during:
        during.setattr(page, 'working', lambda: True)
        assert not page.can_close() and len(asked) == 2     # the window's question about the job says nothing of the lines
    del asked[1:]
    page.take_off(page.entry)
    assert page.accept_files([str(folder / 'film.mp4')]) is None
    assert len(asked) == 3 and page.entries and not page.ctx.jobs.active()
    monkeypatch.setattr(page_module, 'confirm', lambda *args, **kwargs: True)
    page.take_off(page.entry)
    assert not page.entries and page.can_close()


# ----- from speech -----

@pytest.fixture
def whisper(monkeypatch):
    """What would happen, written down: ('fetch', model), ('write', model, language, detector, sound track)."""
    done = []
    monkeypatch.setattr(engine, 'can_run', lambda: True)
    monkeypatch.setattr(engine, 'missing', lambda model: () if ('fetch', model) in done else (engine.MODELS[model], engine.SILENCE))

    def fetch(model, *, progress, cancel, log):
        progress(50)
        done.append(('fetch', model))

    def write(clip, model, folder, *, language, detector, track, progress, cancel, log):       # noqa: F811
        progress(40, 5)
        done.append(('write', model, language, detector, track))
        return HEARD, language or 'en'
    monkeypatch.setattr(engine, 'fetch', fetch)
    monkeypatch.setattr(speech, 'write', write)
    return done


def ask(page):                  # noqa: F811
    page.ask_speech()
    return page.findChild(window_module.SpeechWindow)


@pytest.fixture
def film(page, qtbot, tmp_path):        # noqa: F811
    make_clip(tmp_path / 'talk.mp4', seconds=4, size=(320, 180), sound=True)
    add(page, qtbot, tmp_path / 'talk.mp4')
    return page


def test_nothing_is_fetched_before_a_yes(film, qtbot, whisper):
    window = ask(film)
    assert whisper == [] and '191 MB' in window.main.text() and 'huggingface.co' in window.note.text()
    window.model.set_value('turbo')
    window._refresh()
    assert '575 MB' in window.main.text()
    window.reject()
    assert whisper == [] and film.entries == []


def test_speech_becomes_a_corrected_and_saved_file(film, qtbot, whisper, ctx):
    window = ask(film)
    window.language.set_value('es')
    window.only.setChecked(False)
    window.main.click()
    qtbot.waitUntil(lambda: not film.working(), timeout=20000)
    settle(film, qtbot)
    assert whisper == [('fetch', 'small'), ('write', 'small', 'es', False, 0)]
    entry = film.entry
    assert entry.heard and entry.name.text() == texts.BY_COMPUTER and entry.unsaved and film.language.value == 'es'
    assert film.note.text() == texts.CHECK_IT and film.lines.rowCount() == 2 and film.main.isEnabled()
    assert ctx.settings.section('subtitles', window_module.DEFAULTS)['only_speech'] is False
    film.lines.setData(film.lines.index(0, WORDS), 'Hello there.')
    qtbot.waitUntil(lambda: film.lines.cues[0].text == 'Hello there.', timeout=5000)
    film._choose('how', 'take')
    press(film, qtbot)
    assert film.outcome.name == 'talk.es.srt' and not film.has_unsaved()
    assert ask(film).note.text() == texts.HERE_NOTE


def test_stop_and_failure(film, qtbot, whisper, monkeypatch):
    begun, asked, places = threading.Event(), [], []
    monkeypatch.setattr(page_module, 'confirm', lambda *args, **kwargs: asked.append(args) or False)

    def slow(clip, model, folder, *, cancel, **kwargs):
        places.append(folder)
        begun.set()
        while True:
            cancel.check()
            threading.Event().wait(0.01)
    monkeypatch.setattr(speech, 'write', slow)
    film._write_speech('small', '', True)
    qtbot.waitUntil(begun.is_set, timeout=10000)
    assert film.working() and film.main.text() == texts.STOP and not film.speech.isEnabled()
    assert film.can_close() and not asked           # nothing written yet; the window asks about the job
    assert places[0].parent == Path(tempfile.gettempdir()) and places[0].name.startswith(safety.LOCAL_PREFIX)    # not in the output folder
    press(film, qtbot)
    assert film.note.text() == texts.STOPPED and film.entries == [] and not places[0].exists()

    def fails(*args, **kwargs):
        raise MediaError(texts.NOBODY_SPEAKS)
    monkeypatch.setattr(speech, 'write', fails)
    film._write_speech('small', '', True)
    qtbot.waitUntil(lambda: not film.working() and film.outcome is not None, timeout=10000)
    assert film.note.text() == texts.NOBODY_SPEAKS and film.speech.isEnabled()


@pytest.mark.parametrize('tracks', [1, 2])
def test_one_of_several_sound_tracks_is_chosen(page, qtbot, tmp_path, whisper, tracks):       # noqa: F811
    make_clip(tmp_path / 'one.mp4', seconds=2, size=(320, 180), sound=True)
    proc.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-i', str(tmp_path / 'one.mp4'), '-map', '0:v', *['-map', '0:a'] * tracks, '-c', 'copy',
              str(tmp_path / 'talk.mp4')], timeout=60)
    add(page, qtbot, tmp_path / 'talk.mp4')
    window = ask(page)
    said = [line.text() for line in window.findChildren(QLabel)]
    assert (texts.SOUND_TRACK in said) == (tracks == 2) and len(window.track.names) == tracks
    if tracks == 2:
        window.track.set_value('1')
    window.main.click()
    qtbot.waitUntil(lambda: not page.working() and page.entry is not None, timeout=20000)
    assert whisper[-1][-1] == page.still.sound == tracks - 1        # and it is the one that is heard when it plays


def test_a_video_without_sound_is_said_at_once(page, qtbot, tmp_path):        # noqa: F811
    make_clip(tmp_path / 'mute.mp4', seconds=2, sound=False)
    add(page, qtbot, tmp_path / 'mute.mp4')
    page.ask_speech()
    assert page.note.text() == texts.NO_SOUND and page.findChild(window_module.SpeechWindow) is None


def test_models_can_be_removed(film, whisper, monkeypatch):
    removed = []
    monkeypatch.setattr(engine, 'models', lambda: ('small', 'turbo') if not removed else ('turbo',))
    monkeypatch.setattr(engine, 'size', lambda: 800_000_000)
    monkeypatch.setattr(engine, 'remove', removed.append)
    window = ask(film)
    assert not window.remove.isHidden() and len(window.remove.menu.actions()) == 3
    window.remove.menu.actions()[0].trigger()
    assert removed == ['small'] and texts.REMOVED in window.note.text() and len(window.remove.menu.actions()) == 1


def test_a_copy_of_the_app_without_whisper(film, monkeypatch):
    monkeypatch.setattr(engine, 'can_run', lambda: False)
    window = ask(film)
    assert not window.main.isEnabled() and window.note.text() == texts.NO_WHISPER
