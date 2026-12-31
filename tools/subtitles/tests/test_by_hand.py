"""Lines written by hand, times that are typed, thousands of lines, a file beside the video, and waiting for another job."""
import threading
import time

import pytest
from PySide6.QtCore import Qt

from conftest import make_clip
from core import frames, media
from core.subtitles import cues
from core.subtitles.cues import Cue, Words
from tools.subtitles import edit, entries, maker, texts
from tools.subtitles.lines import END, START, WORDS
from tools.subtitles.tests.test_page import add, folder, page, press, settle      # noqa: F401 (fixtures)

THREE = Words('srt', (Cue(1, 2, 'One'), Cue(3, 4, 'Two'), Cue(6, 7, 'Three')))


# ----- the times (no window) -----
@pytest.mark.parametrize('typed, seconds', [('1:02.5', 62.5), ('0:01:02,50', 62.5), ('62.5', 62.5), (' 3 ', 3), ('1:00:00', 3600), ('75:10', 4510),
                                            ('', None), ('soon', None), ('1:', None), ('-2', None), ('1:2:3:4', None), ('1e5', None)])
def test_a_time_as_people_type_it(typed, seconds):
    assert edit.seconds_of(typed) == seconds


def test_a_line_begins_and_ends_at_other_times():
    new, at = edit.begin(THREE, 0, 1.5)
    assert new.cues[at] == Cue(1.5, 2, 'One')
    new, at = edit.begin(THREE, 0, 4.5)                             # past the next one: up as long as before
    assert at == 1 and new.cues[1] == Cue(4.5, 5.5, 'One')
    assert edit.end(THREE, 1, 5).cues[1] == Cue(3, 5, 'Two') and edit.end(THREE, 1, 3) is None and edit.end(THREE, 1, 2.5) is None
    assert edit.begin(THREE, 1, 3)[0] is THREE and edit.end(THREE, 1, 4) is THREE        # the same time is no change


@pytest.mark.parametrize('moment, start, end', [(0, 0, 1), (1.5, 2, 3), (4.5, 4.5, 6), (8, 8, 10), (9.9, 9.5, 10), (2.8, 2.8, 5.3)])
def test_where_a_new_line_finds_room(moment, start, end):
    """After the line that is up, up to the next one. Without a gap (the last) it is up together with others."""
    cue = edit.room(THREE, moment, 10)
    assert (cue.start, cue.end) == pytest.approx((start, end))


# ----- on the page -----
def box_of(page):               # noqa: F811
    return page.table.indexWidget(page.table.currentIndex())


def write(page, qtbot, words):          # noqa: F811
    box = box_of(page)
    assert page.table.editing() and box is not None
    box.setText(words)
    qtbot.keyClick(box, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: page.table.fresh is None and not page.table.editing(), timeout=5000)
    qtbot.wait(20)


@pytest.fixture
def bare(page, qtbot, tmp_path):        # noqa: F811
    make_clip(tmp_path / 'talk.mp4', seconds=8, size=(640, 360), sound=True)
    add(page, qtbot, tmp_path / 'talk.mp4')
    return page


@pytest.mark.gui
def test_no_empty_table_before_there_are_lines(bare, qtbot):
    page = bare                 # noqa: F811
    assert page.table.isHidden() and page.correcting.isHidden() and page.none.isVisibleTo(page) and page.none.text() == texts.NO_TRACKS
    alone = page.still.width()
    assert page.still.still.place().width() == pytest.approx(alone, abs=2)
    page.by_hand.click()
    assert page.table.isVisible() and page.correcting.isVisible()
    write(page, qtbot, 'A title')
    settle(page, qtbot)
    assert page.still.still.place().width() == pytest.approx(page.still.width(), abs=2)       # no gap beside the picture
    assert page.table.isVisible() and page.still.width() < alone and not page.none.isVisibleTo(page)
    page._delete()
    assert page.table.isHidden() and page.correcting.undo.isEnabled() and page.note.text() == texts.ALL_DELETED
    page._undo()
    assert page.table.isVisible() and page.lines.cues[0].text == 'A title'


@pytest.mark.gui
def test_a_title_by_hand_is_burned_in_where_it_belongs(bare, qtbot):
    page = bare                 # noqa: F811
    page.by_hand.click()
    assert not page.has_unsaved() and page.entry.by_hand
    write(page, qtbot, 'My holiday  /  in the north')
    assert page.lines.cues == (Cue(0, 2.5, 'My holiday\nin the north'),) and page.has_unsaved() and len(page.entry.before) == 1
    page.transport.go(5.0)
    page._add_line()
    write(page, qtbot, 'The end')
    assert [cue.start for cue in page.lines.cues] == [0, 5] and page.chosen() == [1]
    settle(page, qtbot)
    page._choose('how', 'burn')
    page.how.set_value('burn')
    press(page, qtbot)
    made, plain = media.read(page.outcome), page.clip

    def lower(clip, moment):
        rgb = frames.still(clip, moment, max_width=640, max_height=360).rgb
        return rgb[len(rgb) * 2 // 3:]

    def changed(moment):
        """How much of the lower third is another colour than in the video itself."""
        return sum(abs(new - old) > 90 for new, old in zip(lower(made, moment), lower(plain, moment), strict=True))
    for moment, there in ((1, True), (3.5, False), (6, True), (7.8, False)):
        assert (changed(moment) > 1500) == there, (moment, changed(moment))


@pytest.mark.gui
def test_a_new_line_left_empty_or_with_esc_is_gone(bare, qtbot):
    page = bare                 # noqa: F811
    page.by_hand.click()
    write(page, qtbot, '   ')
    assert page.lines.cues == () and not page.has_unsaved() and page.entry.before == [] and page.table.isHidden()
    assert page.note.text() == texts.WRITE_FIRST
    page.correcting.add.click()
    qtbot.keyClick(box_of(page), Qt.Key.Key_Escape)
    qtbot.waitUntil(lambda: page.table.fresh is None and page.lines.cues == (), timeout=5000)
    page.by_hand.click()                    # the empty list is used again
    assert len(page.entries) == 1 and page.table.editing()
    assert page.entry.taken.words.cues == ()                    # while it is typed it is in no list that could be saved
    page._write_down()
    assert not page._drafts()


@pytest.mark.gui
def test_half_typed_words_are_not_lost_when_something_else_is_pressed(bare, qtbot, monkeypatch):
    page = bare                 # noqa: F811
    page.by_hand.click()
    assert page.note.text() == texts.TYPE_IT
    box_of(page).setText('First')
    page.transport.at = 4.0
    page.correcting.add.click()
    box_of(page).setText('Second')
    page.correcting.later.click()
    assert [cue.text for cue in page.lines.cues] == ['First', 'Second'] and page.table.fresh is None
    page.table.edit(page.lines.index(1, WORDS))
    box_of(page).setText('Last')
    page._choose('how', 'take')
    press(page, qtbot)
    assert [cue.text for cue in cues.read(page.outcome).cues] == ['First', 'Last']
    page.correcting.add.click()
    box_of(page).setText('Never saved')
    asked = []
    monkeypatch.setattr('tools.subtitles.ui.confirm', lambda *args, **kwargs: asked.append(1) or False)
    assert not page.can_close() and asked


@pytest.mark.gui
def test_a_new_line_between_others_and_where_there_is_no_gap(page, qtbot, folder):       # noqa: F811
    said = page.said
    add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')
    page.correcting.add.click()                                 # the first line is chosen: after it
    write(page, qtbot, 'Between')
    assert [cue.text for cue in page.lines.cues] == ['Hello', 'Between', 'Good <i>bye</i>'] and page.lines.cues[1] == Cue(1.5, 2, 'Between')
    assert texts.OVERLAPS not in said
    page.table.choose([0])
    page.correcting.add.click()
    write(page, qtbot, 'Too much')
    assert len(page.lines.cues) == 4 and said[-1] == texts.OVERLAPS


@pytest.mark.gui
def test_times_are_typed_into_the_list(page, qtbot, folder):     # noqa: F811
    add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')
    page.table.setCurrentIndex(page.lines.index(0, START))
    page.table.edit(page.lines.index(0, START))
    write(page, qtbot, '0:00.75')
    assert page.lines.cues[0] == Cue(0.75, 1.5, 'Hello') and page.chosen() == [0] and page.has_unsaved()
    page.lines.setData(page.lines.index(0, END), '1,9')
    qtbot.waitUntil(lambda: page.lines.cues[0].end == 1.9, timeout=5000)
    for column, typed, words_ in ((END, '0.2', texts.ENDS_TOO_EARLY), (START, 'later', texts.NO_TIME.format(text='later')),
                                  (START, '9:00', texts.TOO_LATE.format(length='0:00:04.00'))):
        page.lines.setData(page.lines.index(0, column), typed)
        qtbot.waitUntil(lambda words_=words_: page.note.text() == words_, timeout=5000)
        assert page.lines.cues[0] == Cue(0.75, 1.9, 'Hello')
    steps = len(page.entry.before)
    page.lines.setData(page.lines.index(0, START), page.lines.data(page.lines.index(0, START)))        # closed without a change
    qtbot.wait(50)
    assert len(page.entry.before) == steps == 2


@pytest.mark.alone
@pytest.mark.gui
def test_thousands_of_lines_are_moved_without_a_standstill(page, qtbot, folder):       # noqa: F811
    """With 1,900 lines this took 25 s, and undoing it as long again."""
    add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')
    page.entry.set_taken(maker.Taken(Words('srt', tuple(Cue(n * 2.0, n * 2.0 + 1.5, f'Line {n}') for n in range(5000)))))
    page._show_entry()
    settle(page, qtbot)
    page.table.selectAll()
    page.correcting.whose.set_value('chosen')
    for act in (page.correcting.later.click, page.correcting.undo.click):
        begun = time.perf_counter()
        act()
        page.repaint()
        assert time.perf_counter() - begun < 0.5
        assert len(page.chosen()) == 5000
    page.table.choose(range(0, 5000, 2))                        # every other one: no two are neighbours
    begun = time.perf_counter()
    page.correcting.later.click()
    assert time.perf_counter() - begun < 1.0 and page.lines.cues[0].start == 0.5 and page.lines.cues[1].start == 2.0
    assert len(page.chosen()) == 2500


@pytest.mark.gui
def test_files_beside_the_video_are_on_the_list(page, qtbot, folder):       # noqa: F811
    for name, words_ in (('film.srt', 'Plain'), ('film.es.srt', 'Hola')):
        (folder / name).write_bytes(cues.write(Words('srt', (Cue(1, 2, words_),)), 'srt'))
    add(page, qtbot, folder / 'film.mp4')
    assert [entry.path.name for entry in page.entries] == ['film.srt', 'film.es.srt'] and page.said == [texts.FOUND_BESIDE.format(count=2, name='film.srt')]
    first, second = page.entries
    assert page.entry is first and page.lines.cues[0].text == 'Plain' and second.state == entries.READING        # read when it is chosen
    page.open_entry(second)
    assert page.lines.cues[0].text == 'Hola' and page.language.value == 'es' and page.main.isEnabled()
    add(page, qtbot, folder / 'film.srt')                       # added by hand as well: it is opened, not listed twice
    assert page.entry is first and len(page.entries) == 2


@pytest.mark.gui
@pytest.mark.parametrize('how', ['burn', 'speech'])
def test_it_waits_while_another_video_is_made(page, qtbot, folder, ctx, how):        # noqa: F811
    add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')
    free = threading.Event()
    other = ctx.jobs.submit('Another video', 'Convert', lambda job: free.wait(30), heavy=True)
    qtbot.waitUntil(lambda: other.state == 'Running', timeout=5000)
    waits = 'Another video'
    lines = []
    ctx.bus.status.connect(lambda tool, words_: lines.append(words_))
    if how == 'burn':
        page._choose('how', 'burn')
        page.press()
    else:
        page._write_speech('small', '', True)
    qtbot.waitUntil(lambda: page.job.waiting and waits in page.note.text(), timeout=5000)
    assert waits in lines[-1]
    page.press()                                                # Stop works meanwhile
    qtbot.waitUntil(lambda: not page.working() and page.note.text() == texts.STOPPED, timeout=5000)
    assert other.active
    page._choose('how', 'take')
    press(page, qtbot)                                          # a text file is no such work
    assert page.outcome.suffix == '.srt'
    if how == 'burn':
        page._choose('how', 'burn')
        page.press()
        qtbot.waitUntil(lambda: page.job.waiting, timeout=5000)
        free.set()
        qtbot.waitUntil(lambda: not page.working(), timeout=60000)
        assert page.outcome.suffix == '.mp4' and page._waits == ''
    free.set()
