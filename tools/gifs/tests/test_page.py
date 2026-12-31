"""The page with a real small video: open, mark, make. The sound stays off: nothing is played aloud."""
import threading

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from conftest import ffmpeg, make_clip, snapshot
from core import page_texts, timefield_texts as field_texts
from core.jobs import Job
from tools.gifs import logic, texts
from tools.gifs import ui as page_module
from tools.gifs.partstrip import TALL, TOP

from .helpers import files_in


@pytest.fixture
def page(qtbot, ctx):
    made = page_module.GifsPage(ctx)
    qtbot.addWidget(made)
    made.resize(1000, 620)
    made.show()
    yield made
    made.shutdown()


@pytest.fixture
def video(tmp_path):
    (tmp_path / 'videos').mkdir()
    return make_clip(tmp_path / 'videos' / 'beach.mp4', seconds=6)


@pytest.fixture
def opened(page, qtbot, video):
    page.accept_files([video])
    qtbot.waitUntil(lambda: page.clip is not None, timeout=30000)
    return page


def go(page, qtbot, seconds):
    page._go(seconds)
    qtbot.waitUntil(lambda: abs(page.player.position - seconds) < 0.05, timeout=10000)


def over(page, qtbot):
    qtbot.waitUntil(lambda: page.job is not None and not page.working() and page.outcome is not None, timeout=90000)


def test_a_video_opens_with_its_facts(opened):
    assert opened.stack.currentIndex() == 1
    assert (opened.name.text(), opened.facts.text(), opened.rate.text()) == ('beach.mp4', '160×90  0:06', '10 frames/s')
    assert opened.make.text() == texts.MAKE_GIF and opened.make.isEnabled()
    assert opened.note.text() == texts.NOTE_ANIMATION.format(count=50, width=160, height=90)
    assert not opened.clear_mark.isVisibleTo(opened) and not opened.result.show_button.isVisibleTo(opened)
    assert list(opened.options.size.names) == ['0']             # nothing bigger than the video is offered


def test_marking_a_part_and_making_it(opened, qtbot, video, ctx):
    before = snapshot(video.parent)
    go(opened, qtbot, 2.0)
    opened.start_here()
    go(opened, qtbot, 4.0)
    opened.end_here()
    assert opened.marked == logic.Part(2.0, 4.0) and opened.clear_mark.isVisibleTo(opened)
    assert opened.strip.part == opened.marked
    opened.press()
    assert opened.working() and opened.make.text() == texts.STOP and not opened.options.isEnabled()
    over(opened, qtbot)
    saved = opened.outcome.paths[0]
    assert saved.name == 'beach.gif' and saved.is_file() and snapshot(video.parent) == before
    assert '160×90' in opened.result.text() and opened.result.show_button.text() == page_texts.SHOW_FILE
    assert opened.make.text() == texts.MAKE_GIF and opened.options.isEnabled() and opened.strip.working is None
    opened.clear()
    assert opened.marked is None and opened.outcome is None and not opened.result.isVisibleTo(opened)


def test_only_a_pull_moves_a_mark(opened, qtbot):
    opened._mark(logic.Part(2.0, 4.0))
    strip, middle = opened.strip, TOP + TALL // 2
    went, moved = [], []
    strip.went.connect(lambda seconds, dragging: went.append((seconds, dragging)))
    strip.moved.connect(lambda *what: moved.append(what))
    far = QApplication.startDragDistance()
    for mark in (2.0, 4.0):
        for beside in (-5, 0, 5):
            went.clear()
            x = round(strip.x_of(mark)) + beside
            qtbot.mousePress(strip, Qt.MouseButton.LeftButton, pos=QPoint(x, middle))
            qtbot.mouseMove(strip, QPoint(x + far - 1, middle))             # a hand that is not quite still
            qtbot.mouseRelease(strip, Qt.MouseButton.LeftButton, pos=QPoint(x, middle))
            assert went[-1] == (strip.seconds_at(x), False)
    assert not moved and opened.marked == logic.Part(2.0, 4.0)
    x = round(strip.x_of(4.0))
    qtbot.mousePress(strip, Qt.MouseButton.LeftButton, pos=QPoint(x, middle))
    qtbot.mouseMove(strip, QPoint(x + far, middle))
    qtbot.mouseMove(strip, QPoint(x + 3, middle))                           # once pulled, it also goes a little way only
    qtbot.mouseRelease(strip, Qt.MouseButton.LeftButton, pos=QPoint(x + 3, middle))
    assert moved == [('end', strip.seconds_at(x + far), True)] + [('end', strip.seconds_at(x + 3), last) for last in (True, False)]


def test_a_wrong_time_is_said_and_nothing_is_made(opened, qtbot):
    opened._mark(logic.Part(1.0, 5.0))
    mark, said = opened.strip.times['end'], []
    opened.ctx.bus.message.connect(said.append)
    for typed, why in (('soon', field_texts.WRONG), ('0:09', field_texts.TOO_LATE.format(time='0:06.00')), ('0', texts.NO_ROOM)):
        mark.edit()
        mark.field.setText(typed)
        qtbot.mouseClick(opened.make, Qt.MouseButton.LeftButton)
        assert opened.job is None and said[-1] == why and mark.editing and mark.field.property('error'), typed
    mark.field.setText('0:02')
    qtbot.mouseClick(opened.make, Qt.MouseButton.LeftButton)
    assert opened.working() and opened.marked == logic.Part(1.0, 2.0)
    over(opened, qtbot)


def test_the_keys_to_open_and_to_make(opened, qtbot, monkeypatch):
    known = {shortcut.key().toString(): shortcut for shortcut in opened.findChildren(QShortcut)}
    assert known['Ctrl+O'].whatsThis() and known['Ctrl+S'].whatsThis()
    asked = []
    monkeypatch.setattr(QFileDialog, 'getOpenFileName', lambda *_: asked.append(1) or ('', ''))
    known['Ctrl+O'].activated.emit()
    assert asked == [1]
    opened._mark(logic.Part(1.0, 2.0))
    for _ in range(2):                                      # the second time it is at work, and is not stopped
        known['Ctrl+S'].activated.emit()
        assert opened.working() and not opened.job.token.cancelled
    over(opened, qtbot)
    assert opened.outcome.paths


def test_webp_is_offered_and_made(opened, qtbot):
    qtbot.waitUntil(lambda: opened.options.format.buttons[logic.WEBP].isEnabled(), timeout=30000)
    opened.options.format.buttons[logic.WEBP].click()
    assert opened.make.text() == texts.MAKE_WEBP and opened.ctx.settings.section('gifs', logic.DEFAULTS)['format'] == 'webp'
    opened.press()
    over(opened, qtbot)
    assert opened.outcome.paths[0].suffix == '.webp'


def test_the_number_of_stills_is_said_first(opened, qtbot):
    opened.options.mode.buttons[logic.STILLS].click()
    assert opened.make.text() == texts.SAVE_FRAME and opened.note.text() == texts.NOTE_FRAME.format(width=160, height=90)
    opened.options.which.buttons[logic.EVERY].click()
    opened.options.every.setValue(1)
    assert opened.make.text() == texts.SAVE_STILLS.format(count=6) and len(opened.strip.marks) == 6
    assert opened.note.text() == texts.NOTE_STILLS.format(count=6, what=texts.THE_VIDEO)
    opened.press()
    over(opened, qtbot)
    assert len(opened.outcome.paths) == 6 and all(path.is_file() for path in opened.outcome.paths)
    assert opened.result.show_button.text() == page_texts.OPEN_FOLDER and '6' in opened.result.text()


def test_the_frame_shown_now(opened, qtbot):
    opened.options.mode.buttons[logic.STILLS].click()
    go(opened, qtbot, 3.2)
    opened.press()
    over(opened, qtbot)
    assert [path.name for path in opened.outcome.paths] == ['beach, 0m03.20s.png']


def test_a_contact_sheet(opened, qtbot):
    opened.options.mode.buttons[logic.SHEET].click()
    opened.options.across.setValue(3)
    opened.options.down.setValue(2)
    assert opened.make.text() == texts.MAKE_SHEET and len(opened.strip.marks) == 6
    opened.press()
    over(opened, qtbot)
    assert opened.outcome.paths[0].name == 'beach, picture sheet.png'


def test_stop_leaves_nothing(opened, qtbot, ctx):
    opened.options.mode.buttons[logic.STILLS].click()
    opened.options.which.buttons[logic.EVERY].click()
    opened.options.every.setValue(1)
    opened.press()
    opened.press()                  # Stop
    over(opened, qtbot)
    assert opened.outcome.said == texts.STOPPED and not opened.outcome.paths
    assert files_in(ctx.guard().root) == []


def test_another_video_is_not_opened_while_one_is_made(opened, video):
    opened.press()
    said = opened.accept_files([video])
    assert said and texts.TITLE in said
    opened.press()


def test_what_cannot_be_made_is_said_before(opened):
    opened.options.limit.setText('a little')
    assert not opened.make.isEnabled() and opened.note.text() == texts.LIMIT_WRONG
    assert opened.options.limit.property('error')
    opened.options.limit.setText('2')
    assert opened.make.isEnabled() and not opened.options.limit.property('error')
    opened.marked = logic.Part(0.0, 0.02)
    opened._changed()
    assert not opened.make.isEnabled() and opened.note.text() == texts.TOO_SHORT


def test_a_part_too_long_for_an_animation(page, qtbot, tmp_path):
    ffmpeg('-f', 'lavfi', '-i', 'color=red:s=64x36:r=1:d=700', '-c:v', 'libx264', '-preset', 'ultrafast', tmp_path / 'long.mp4')
    page.accept_files([tmp_path / 'long.mp4'])
    qtbot.waitUntil(lambda: page.clip is not None, timeout=30000)
    page.marked = logic.Part(0.0, 700.0)
    page._changed()
    assert not page.make.isEnabled() and '2:00' in page.note.text()
    page.options.mode.buttons[logic.STILLS].click()
    page.options.which.buttons[logic.EVERY].click()
    page.options.every.setValue(1)
    assert not page.make.isEnabled() and '700' in page.note.text() and '500' in page.note.text()


def test_a_fit_that_cannot_look_right_is_said_on_the_page(page, qtbot, tmp_path, ctx):
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=25:d=3,noise=alls=80:allf=t', '-c:v', 'libx264', '-preset', 'ultrafast',
           tmp_path / 'grain.mp4')
    page.accept_files([tmp_path / 'grain.mp4'])
    qtbot.waitUntil(lambda: page.clip is not None, timeout=30000)
    page.options.limit.setText('0.05')
    page.press()
    over(page, qtbot)
    assert page.outcome.wrong and '50 KB' in page.outcome.said and page.result.words.property('role') == 'warning'
    assert files_in(ctx.guard().root) == []


@pytest.mark.parametrize('kind', ['broken', 'sound', 'nothing'])
def test_what_cannot_be_opened_is_said_in_everyday_words(page, qtbot, tmp_path, kind):
    path = tmp_path / ('song.m4a' if kind == 'sound' else 'broken.mp4')
    if kind == 'sound':
        ffmpeg('-f', 'lavfi', '-i', 'sine=d=1', '-c:a', 'aac', path)
    elif kind == 'broken':
        path.write_bytes(b'this is not a video' * 100)
    else:
        path = tmp_path / 'empty folder'
        path.mkdir()
    page.accept_files([path])
    qtbot.waitUntil(lambda: page.empty_problem.text() != '', timeout=30000)
    said = page.empty_problem.text()
    assert page.clip is None and page.stack.currentIndex() == 0 and said.endswith('.') and 'Error(' not in said
    if kind == 'sound':
        assert said == texts.SOUND_ONLY.format(name='song.m4a')


def test_the_one_open_stays_when_the_next_is_broken(opened, qtbot, tmp_path):
    (tmp_path / 'broken.mp4').write_bytes(b'nothing to see' * 100)
    said = []
    opened.ctx.bus.message.connect(said.append)
    opened.accept_files([tmp_path / 'broken.mp4'])
    qtbot.waitUntil(lambda: bool(said), timeout=30000)
    assert opened.clip.path.name == 'beach.mp4' and opened.stack.currentIndex() == 1


def test_a_very_long_name(page, qtbot, tmp_path):
    path = make_clip(tmp_path / ('A very long name for a video ' * 5 + 'end.mp4'), seconds=1)
    page.accept_files([path])
    qtbot.waitUntil(lambda: page.clip is not None, timeout=30000)
    assert '…' in page.name.text() and page.name.toolTip() == path.name
    assert page.name.fontMetrics().horizontalAdvance(page.name.text()) <= page_module.LEFT


def test_choices_are_remembered(qtbot, ctx, opened):
    opened.options.mode.buttons[logic.SHEET].click()
    opened.options.down.setValue(7)
    again = page_module.GifsPage(ctx)
    qtbot.addWidget(again)
    assert again.choice['mode'] == logic.SHEET and again.choice['down'] == 7
    again.shutdown()


def test_the_strip_is_dragged(opened, qtbot):
    strip = opened.strip
    opened._edge_moved('end', 3.0, False)
    assert opened.marked == logic.Part(0.0, 3.0)
    opened._edge_moved('start', 1.0, False)
    assert opened.marked == logic.Part(1.0, 3.0) and strip.part == opened.marked
    assert strip.seconds_at(strip.x_of(2.0)) == pytest.approx(2.0)


def test_a_job_that_is_over_at_once_is_heard(page, qtbot, tmp_path, monkeypatch):
    """An empty folder is read before the page has gone on: its answer must not be missed."""
    start = Job.start
    monkeypatch.setattr(Job, 'start', lambda job: (start(job), job.thread.join(10)))
    (tmp_path / 'empty folder').mkdir()
    page.accept_files([tmp_path / 'empty folder'])
    qtbot.waitUntil(lambda: page.empty_problem.text() != '', timeout=5000)
    assert page.empty_words.text() == texts.DROP_HERE and page.empty_problem.isVisible()
    page.accept_files([tmp_path / 'empty folder'])
    assert not page.empty_problem.isVisible()               # about the file before: gone while the next one opens


def test_every_note_is_shown(opened):
    opened.outcome = page_module.Outcome('Saved.', ('one', 'two', 'three'))
    opened._refresh()
    assert opened.result.text().split('\n') == ['Saved.', 'one', 'two', 'three']


# ----- typed times, undo, tidy rows, waiting, half a download -----

def test_a_click_on_make_takes_the_time_that_still_stands_in_its_field(opened, qtbot):
    opened._mark(logic.Part(1.0, 5.0))
    opened.strip.times['end'].edit()
    opened.strip.times['end'].field.setText('0:02')
    window, place = opened.make.window(), opened.make.mapTo(opened.make.window(), opened.make.rect().center())
    QTest.mousePress(window.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, place)       # as the system sends it: to the window
    assert (opened.marked.start, opened.marked.end) == (1.0, 2.0)
    QTest.mouseRelease(window.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, place - QPoint(place.x(), 60))       # beside it: nothing is made, and no later test finds it held


def test_a_time_can_be_typed(opened, qtbot):
    opened._mark(logic.Part(1.0, 3.0))
    for side, text, wanted in (('end', '0:04', (1.0, 4.0)), ('start', '0:04.5', (4.5, 6.0)), ('end', '1.0', (0.0, 1.0))):
        mark = opened.strip.times[side]
        mark.edit()
        mark.field.setText(text)
        mark.field.returnPressed.emit()
        assert (opened.marked.start, opened.marked.end) == wanted, text
    assert opened.strip.times['end'].text() == '0:01.00' and opened.strip.times['end'].isVisibleTo(opened)
    qtbot.waitUntil(lambda: abs(opened.player.position - 1.0) < 0.11, timeout=10000)
    said = []
    opened.ctx.bus.message.connect(said.append)
    opened._typed('end', 0.0)
    assert said == [texts.NO_ROOM] and opened.marked == logic.Part(0.0, 1.0)


def test_undo_and_redo_of_the_marks(opened, qtbot):
    from PySide6.QtCore import Qt
    assert not opened.back.isEnabled()
    opened._mark(logic.Part(1.0, 3.0))
    for seconds in (3.5, 4.0, 5.0):                         # one pull with the mouse is one step
        opened._edge_moved('end', seconds, True)
    opened._edge_moved('end', 5.0, False)
    opened.clear()
    qtbot.keyClick(opened, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert opened.marked == logic.Part(1.0, 5.0)
    opened.back.click()
    assert opened.marked == logic.Part(1.0, 3.0)
    opened.back.click()
    assert opened.marked is None and not opened.back.isEnabled()
    opened.again.click()
    assert opened.marked == logic.Part(1.0, 3.0)


@pytest.mark.parametrize(('height', 'row', 'gap'), [(524, 30, 6), (720, 38, 8)])      # (524: the smallest window, without its two bars)
def test_the_boxes_stand_in_one_column(in_language, app_look, opened, height, row, gap):
    options = opened.options
    opened.resize(960, height)
    for mode in logic.ANIMATION, logic.STILLS, logic.SHEET:
        options.mode.buttons[mode].click()
        options.which.buttons[logic.EVERY].click()
        opened._refresh()
        for _ in range(3):                                  # the page lays itself out from the outside in, one round for each
            QApplication.processEvents()
        boxes = [control.geometry() for _words, control in options.rows.values() if control.isVisibleTo(options)]
        assert len({(box.x(), box.width(), box.height()) for box in boxes}) == 1 and boxes[0].height() == row, (mode, boxes)
        assert boxes[0].x() + boxes[0].width() == options.width()
        assert all(b.y() - a.bottom() - 1 >= gap for a, b in zip(boxes, boxes[1:]))
    hint = opened.minimumSizeHint()
    assert hint.width() <= 960 and hint.height() <= 524


def test_it_waits_while_another_video_is_made(opened, qtbot, ctx):
    held = threading.Event()
    ctx.jobs.submit('Other work', 'Convert', lambda job: held.wait(20), heavy=True)
    try:
        opened.press()
        qtbot.waitUntil(lambda: 'Other work' in opened.note.text(), timeout=5000)
        assert opened.note.isVisibleTo(opened) and opened.make.text() == texts.STOP
    finally:
        held.set()
    over(opened, qtbot)
    assert opened.outcome.paths


def test_half_a_download_ends_where_it_ends(page, qtbot, tmp_path):
    whole = tmp_path / 'whole.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=10:d=40', '-c:v', 'libx264', '-preset', 'ultrafast', '-g', 10, '-movflags', '+faststart', whole)
    half = tmp_path / 'half.mp4'
    half.write_bytes(whole.read_bytes()[:whole.stat().st_size // 2])
    page.accept_files([half])
    qtbot.waitUntil(lambda: page.rate.text().startswith('Ends at'), timeout=30000)
    stop = logic.length(page.clip)
    assert 5 < stop < 35 and page.strip.length > 39
    page._go(stop - 2)
    qtbot.waitUntil(lambda: abs(page.player.position - stop + 2) < 0.2, timeout=10000)
    page.start_here()
    assert page.marked.end == stop
    page.press()
    over(page, qtbot)
    assert page.outcome.paths, page.outcome.said
