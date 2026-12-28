"""The page with small made-up videos and words."""
import threading
import time
from pathlib import Path

import pytest
from PySide6.QtWidgets import QFileDialog

from conftest import ffmpeg, make_clip, snapshot
from core import media, running, safety
from core.bus import busy_note
from core.subtitles import cues, texts as file_texts
from tools.subtitles import drawn, entries, maker, texts
from tools.subtitles import ui as page_module
from core.subtitles.cues import Cue, Words
from tools.subtitles.tests.test_making import ASS, pictures

pytestmark = pytest.mark.gui
WORDS = Words('srt', (Cue(0.5, 1.5, 'Hello'), Cue(2, 3, 'Good <i>bye</i>')))


@pytest.fixture
def page(qtbot, ctx):
    made = page_module.SubtitlesPage(ctx)
    made.said = []
    ctx.bus.message.connect(made.said.append)
    qtbot.addWidget(made)
    made.resize(960, 524)
    made.show()
    yield made
    made.shutdown()


@pytest.fixture
def folder(tmp_path):
    made = tmp_path / 'Mine'
    made.mkdir()
    make_clip(made / 'film.mp4', seconds=4, size=(320, 180))
    (made / 'words.es.srt').write_bytes(cues.write(Words('srt', (Cue(1, 2, '¿Mañana?'),)), 'srt').decode().encode('cp1252'))
    (made / 'words.en.srt').write_bytes(cues.write(WORDS, 'srt'))
    return made


def add(page, qtbot, *paths):
    assert page.accept_files([str(path) for path in paths]) is None
    qtbot.waitUntil(lambda: not page.ctx.jobs.active(), timeout=30000)
    settle(page, qtbot)


def settle(page, qtbot):
    qtbot.wait(20)
    qtbot.waitUntil(lambda: page.entry is None or page.entry.state != entries.READING, timeout=30000)
    qtbot.waitUntil(lambda: not page.errands.busy(), timeout=30000)


def press(page, qtbot):
    page.press()
    qtbot.waitUntil(lambda: not page.working() and page.outcome is not None, timeout=90000)


def test_a_video_first(page, qtbot, folder):
    assert not page.main.isEnabled() and page.main.toolTip() == texts.OPEN_FIRST
    assert page.accept_files([str(folder / 'words.en.srt')]) == texts.VIDEO_FIRST
    add(page, qtbot, folder / 'film.mp4')
    assert page.stack.currentIndex() == 1 and page.none.isVisibleTo(page) and not page.main.isEnabled()
    assert page.main.toolTip() == texts.PICK_FIRST and page.still.image is not None


def test_a_video_and_its_files_together(page, qtbot, folder):
    add(page, qtbot, folder / 'words.es.srt', folder / 'film.mp4', folder / 'words.en.srt')
    spanish, english = page.entries
    assert page.entry is spanish and page.language.value == 'es' and page.main.isEnabled()
    assert page.encoding.value == 'cp1252' and page.note.text() == texts.GUESSED and page.lines.cues[0].text == '¿Mañana?'
    page.encoding.picked.emit('cp1251')
    assert page.lines.cues[0].text != '¿Mañana?' and page.note.text() != texts.GUESSED and spanish.encoding == 'cp1251'
    page.open_entry(english)
    assert page.language.value == 'en' and page.encoding.value == 'utf-8' and page.lines.rowCount() == 2
    assert page.lines.data(page.lines.index(1, 2)) == 'Good bye'
    assert [page.lines.data(page.lines.index(1, column)) for column in (0, 1)] == ['0:00:02.00', '0:00:03.00']
    add(page, qtbot, folder / 'words.en.srt')                    # there already
    assert len(page.entries) == 2


def test_the_picture_follows_the_chosen_line_and_the_look(page, qtbot, folder):
    add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')
    page.how.set_value('burn')
    page._choose('how', 'burn')
    settle(page, qtbot)
    first = page.still.image.copy()
    page.table.selectRow(1)
    settle(page, qtbot)
    second = page.still.image.copy()
    page.look.picked.emit('box')
    settle(page, qtbot)
    assert first != second and page.still.image != second and page.moment() == pytest.approx(2.2)
    assert (page.still.image.width(), page.still.image.height()) == (320, 180)


def test_put_in_burn_in_and_take_out(page, qtbot, folder, ctx):
    before = snapshot(folder)
    add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')
    lines = []
    ctx.bus.status.connect(lambda name, text: lines.append((name, text)))
    press(page, qtbot)
    put = page.outcome
    assert put.name == 'film with subtitles.mp4' and page.note.show_button.isVisibleTo(page) and put.name in page.note.text()
    assert lines[0] == ('subtitles', texts.STATUS['put']) and lines[-1] == ('subtitles', '')
    page.how.buttons['burn'].click()
    assert page.outcome is None and page.look.isVisibleTo(page) and not page.language.isVisibleTo(page)
    press(page, qtbot)
    assert page.outcome.name == 'film with fixed subtitles.mp4' and not media.read(page.outcome).subtitles
    page.how.buttons['take'].click()
    page.kind._pick('vtt')
    press(page, qtbot)
    assert page.outcome.name == 'film.en.vtt' and cues.read(page.outcome).cues == WORDS.cues and snapshot(folder) == before
    # the finished one has them inside
    add(page, qtbot, put)
    (entry,) = page.entries
    assert entry.track is not None and entry.name.text() == 'English' and page.lines.cues == WORDS.cues
    assert not page.encoding.isVisibleTo(page) and not entry.cross.isVisibleTo(page)


def test_an_ass_file_can_keep_its_look_or_not(page, qtbot, folder):
    (folder / 'words.ass').write_text(ASS, 'utf-8')
    add(page, qtbot, folder / 'film.mp4', folder / 'words.ass')
    page.how.buttons['burn'].click()
    assert page.look.value == drawn.OWN and not page.size.isEnabled() and page.look.actions_[drawn.OWN].isVisible()
    page.look._pick('outline')
    assert page.size.isEnabled() and page.style.look == 'outline'
    page.how.buttons['take'].click()
    page.kind._pick('ass')
    assert page.kind.actions_['ass'].isVisible()
    add(page, qtbot, folder / 'words.en.srt')
    assert page.kind.value == 'srt' and not page.kind.actions_['ass'].isVisible() and page.style.look == 'outline'


def test_pictures_and_broken_files_say_what_they_are(page, qtbot, folder):
    from conftest import ffmpeg
    ffmpeg('-i', folder / 'film.mp4', '-i', pictures(folder / 'p.sup'), '-map', 0, '-map', 1, '-c', 'copy', folder / 'disc.mkv')
    add(page, qtbot, folder / 'disc.mkv')
    assert page.entry.lasting and page.note.text() == texts.MADE_OF_PICTURES and not page.main.isEnabled()
    (folder / 'notes.srt').write_text('Buy milk.', 'utf-8')
    add(page, qtbot, folder / 'notes.srt')
    assert page.note.text() == file_texts.NOT_SUBTITLES.format(name='notes.srt') and not page.main.isEnabled()
    page.entry.off.emit(page.entry)
    assert len(page.entries) == 1 and page.entry.lasting


def test_letters_without_a_font(page, qtbot, folder):
    (folder / 'words.ja.srt').write_bytes(cues.write(Words('srt', (Cue(1, 2, '日本'),)), 'srt'))
    add(page, qtbot, folder / 'film.mp4', folder / 'words.ja.srt')
    assert page.main.isEnabled()                        # a player has the letters
    page.how.buttons['burn'].click()
    assert not page.main.isEnabled() and '日 本' in page.note.text()


def test_stop(page, qtbot, folder, ctx):
    make_clip(folder / 'long.mp4', seconds=60, size=(1280, 720))
    add(page, qtbot, folder / 'long.mp4', folder / 'words.en.srt')
    page.how.buttons['burn'].click()
    page.press()
    assert page.main.text() == texts.STOP and not page.how.isEnabled() and not page.add.isEnabled()
    assert page.accept_files([str(folder / 'film.mp4')]) == busy_note(texts.TITLE)
    qtbot.waitUntil(lambda: page._percent > 1, timeout=60000)
    page.press()
    qtbot.waitUntil(lambda: not page.working() and page.outcome is not None, timeout=30000)
    assert page.note.text() == texts.STOPPED and page.main.isEnabled() and page.how.isEnabled()
    assert list(ctx.guard().folder('Subtitles').iterdir()) == []


def test_a_failure_is_said_and_can_be_tried_again(page, qtbot, folder, monkeypatch):
    from core.errors import ConversionError
    add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')

    def fails(*_args, **_more):
        raise ConversionError(texts.PUT_DIFFERS)
    monkeypatch.setattr(maker, 'put', fails)
    press(page, qtbot)
    assert page.note.text() == texts.PUT_DIFFERS and page.main.isEnabled() and not page.note.show_button.isVisibleTo(page)


def test_choices_are_remembered_and_checked(page, qtbot, ctx):
    page.how.buttons['burn'].click()
    page.size._pick('large')
    page.place._pick('top')
    ctx.settings.update_section('subtitles', look='neon')
    again = page_module.SubtitlesPage(ctx)
    qtbot.addWidget(again)
    assert again.choice == {'how': 'burn', 'look': 'outline', 'size': 'large', 'place': 'top'} and again.how.value() == 'burn'
    again.shutdown()


def test_the_dialogs(page, qtbot, folder, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([str(folder / 'film.mp4')], ''))
    page.choose_files()
    qtbot.waitUntil(lambda: page.clip is not None, timeout=30000)
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([str(folder / 'words.en.srt')], ''))
    page.add.click()
    settle(page, qtbot)
    assert page.entry.path == folder / 'words.en.srt'


def test_nothing_is_left_in_the_temp_folder(page, qtbot, folder):
    add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')
    place = Path(page._temp.name)
    assert place.is_dir()
    add(page, qtbot, folder / 'film.mp4')
    assert not place.exists() and page._temp is not None and page.entries == []


def test_nothing_is_left_when_a_track_is_still_being_read(page, qtbot, folder, monkeypatch):
    """ffmpeg writes into the folder for a moment longer than the page is there: Windows does not delete it then."""
    ffmpeg('-i', folder / 'film.mp4', '-i', folder / 'words.en.srt', '-map', 0, '-map', 1, '-c', 'copy', '-c:s', 'srt', folder / 'stored.mkv')
    begun = threading.Event()

    def slow(_clip, _track, place, *, cancel):
        with open(place / 'track2.srt', 'w') as out:
            out.write('private words')
            begun.set()
            while not cancel.cancelled:
                time.sleep(0.01)
            time.sleep(0.3)
        cancel.check()
    monkeypatch.setattr(maker, 'take', slow)
    assert page.accept_files([str(folder / 'stored.mkv')]) is None
    qtbot.waitUntil(begun.is_set, timeout=30000)
    place = Path(page._temp.name)
    page.shutdown()
    qtbot.waitUntil(lambda: not place.exists(), timeout=3000)


def test_a_video_that_was_read_as_the_app_closed_is_not_opened_any_more(page, qtbot, folder):
    assert page.accept_files([str(folder / 'film.mp4')]) is None
    page.opening.thread.join(30)                    # its answer is on its way to the window
    page.shutdown()
    qtbot.wait(100)
    assert page.clip is None and page._temp is None


def test_what_a_crash_leaves_has_a_name_the_clean_up_knows(page, qtbot, folder, monkeypatch):
    used, noted = [], []
    prepare = drawn.prepare
    monkeypatch.setattr(drawn, 'prepare', lambda place, *rest: (used.append(place), prepare(place, *rest))[1])
    monkeypatch.setattr(running, 'uses', lambda place: noted.append(Path(place)))
    add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')
    qtbot.waitUntil(lambda: used and not page.errands.busy(), timeout=30000)
    for place in (used[0], Path(page._temp.name)):
        assert place in noted and place.name.startswith(safety.LOCAL_PREFIX)


def test_a_job_that_ends_at_once_is_heard(page, qtbot, folder, monkeypatch):
    """The whole job is over before ``start`` comes back."""
    from core.jobs import Job
    add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')
    start = Job.start
    monkeypatch.setattr(Job, 'start', lambda job: (start(job), job.thread.join()))
    page.how.buttons['take'].click()
    press(page, qtbot)
    assert page.outcome.name == 'film.en.srt' and page.main.isEnabled()
    add(page, qtbot, folder / 'film.mp4')
    qtbot.waitUntil(lambda: page.entries == [], timeout=5000)
