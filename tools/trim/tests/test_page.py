"""The page with a real small video: open, mark, save. The sound stays off: nothing is played aloud."""
import threading
import time

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QApplication, QFileDialog

from conftest import ffmpeg, make_clip, snapshot
from core import encode, media, texts as core_texts, timefield_texts as field_texts
from core.errors import ConversionError
from core.jobs import Job
from tools.trim import logic, texts
from tools.trim import ui as page_module
from tools.trim.cutstrip import TALL, TOP


@pytest.fixture
def page(qtbot, ctx):
    made = page_module.TrimPage(ctx)
    qtbot.addWidget(made)
    made.resize(1000, 700)
    made.show()
    yield made
    made.shutdown()


@pytest.fixture
def video(tmp_path):
    (tmp_path / 'videos').mkdir()
    return make_clip(tmp_path / 'videos' / 'beach.mp4', seconds=4)         # a key frame every second, 10 frames a second


@pytest.fixture
def opened(page, qtbot, video):
    page.accept_files([video])
    qtbot.waitUntil(lambda: page.clip is not None and page.keyframes is not None, timeout=30000)
    return page


def go(page, qtbot, seconds):
    page._go(seconds)
    qtbot.waitUntil(lambda: abs(page.player.position - seconds) < 0.05, timeout=10000)


def over(page, qtbot):
    qtbot.waitUntil(lambda: page.job is not None and not page.saving() and page.outcome is not None, timeout=60000)


def test_a_video_opens_with_its_facts(opened):
    assert opened.stack.currentIndex() == 1
    assert (opened.name.text(), opened.facts.text(), opened.rate.text()) == ('beach.mp4', '160×90  0:04', '10 frames/s')
    assert opened.keyframes == [0.0, 1.0, 2.0, 3.0]
    assert not opened.save.isEnabled() and opened.result.text() == texts.MARK_FIRST and opened.result.isVisibleTo(opened)


def test_exact_parts_are_saved_at_the_marks(opened, qtbot, video, ctx):
    before = snapshot(video.parent)
    for start, end in ((0.5, 1.2), (2.3, 3.5)):
        go(opened, qtbot, start)
        opened.start_here()
        go(opened, qtbot, end)
        opened.end_here()
    assert opened.save.text() == 'Save 2 parts'
    opened.press()
    assert opened.save.text() == texts.STOP and not opened.start.isEnabled()
    over(opened, qtbot)
    made = [media.read(one.path) for one in opened.outcome.saved]
    assert [clip.path.name for clip in made] == ['beach, part 1.mp4', 'beach, part 2.mp4']
    assert made[0].path.parent == ctx.guard().folder('Trimmed')
    assert [round(clip.seconds, 1) for clip in made] == [0.7, 1.2]
    assert opened.result.text() == '2 parts saved.' and opened.result.show_button.isVisibleTo(opened)
    assert snapshot(video.parent) == before and not opened.unsaved()


def test_a_lossless_part_shows_and_keeps_its_real_start(opened, qtbot):
    opened.how.set_value('lossless')
    opened.parts.all = [logic.Part(1.5, 2.5)]
    opened._changed()
    assert opened.strip.starts == [1.0]
    opened.press()
    over(opened, qtbot)
    one, = opened.outcome.saved
    assert media.read(one.path).seconds == pytest.approx(1.5, abs=0.11)


def test_nowhere_to_start_a_lossless_cut_is_said(opened):
    opened.how.set_value('lossless')
    opened.parts.all = [logic.Part(1.5, 2.5)]
    opened.keyframes = None
    opened._refresh()
    assert opened.note.text() == texts.LOSSLESS_LOOKING and not opened.save.isEnabled()
    opened.keyframes = []
    opened._refresh()
    assert opened.note.text() == texts.LOSSLESS_NONE and not opened.save.isEnabled()


def test_dragging_on_the_strip(opened, qtbot):
    opened.parts.all = [logic.Part(1.0, 2.0)]
    opened._changed()
    strip = opened.strip
    middle = TOP + TALL // 2

    def at(seconds):
        return QPoint(round(strip.x_of(seconds)), middle)
    qtbot.mousePress(strip, Qt.MouseButton.LeftButton, pos=at(2.0))
    qtbot.mouseMove(strip, at(2.5))
    qtbot.mouseRelease(strip, Qt.MouseButton.LeftButton, pos=at(3.0))
    assert opened.parts[0].end == pytest.approx(3.0, abs=0.11) and opened.parts[0].start == 1.0
    qtbot.mouseClick(strip, Qt.MouseButton.LeftButton, pos=at(0.5))
    qtbot.waitUntil(lambda: abs(opened.player.position - 0.5) < 0.1, timeout=10000)
    assert len(opened.parts) == 1
    strip._crosses[0].click()
    assert len(opened.parts) == 0 and not strip._crosses[0].isVisibleTo(strip)


def test_a_click_beside_a_mark_goes_there_and_leaves_it(opened, qtbot):
    opened.parts.all = [logic.Part(1.0, 2.0)]
    opened._changed()
    strip, middle = opened.strip, TOP + TALL // 2
    went, moved = [], []
    strip.went.connect(lambda seconds, dragging: went.append((seconds, dragging)))
    strip.moved.connect(lambda *what: moved.append(what))
    far = QApplication.startDragDistance()
    for mark in (1.0, 2.0):
        for beside in (-5, 0, 5):
            went.clear()
            x = round(strip.x_of(mark)) + beside
            qtbot.mousePress(strip, Qt.MouseButton.LeftButton, pos=QPoint(x, middle))
            qtbot.mouseMove(strip, QPoint(x + far - 1, middle))             # a hand that is not quite still
            qtbot.mouseRelease(strip, Qt.MouseButton.LeftButton, pos=QPoint(x, middle))
            assert went[-1] == (strip.seconds_at(x), False)
    assert not moved and opened.parts.all == [logic.Part(1.0, 2.0)]
    x = round(strip.x_of(2.0))
    qtbot.mousePress(strip, Qt.MouseButton.LeftButton, pos=QPoint(x, middle))
    qtbot.mouseMove(strip, QPoint(x + far, middle))
    qtbot.mouseMove(strip, QPoint(x + 3, middle))                           # once pulled, it also goes a little way only
    qtbot.mouseRelease(strip, Qt.MouseButton.LeftButton, pos=QPoint(x + 3, middle))
    assert moved == [(0, 'end', strip.seconds_at(x + far), True)] + [(0, 'end', strip.seconds_at(x + 3), last) for last in (True, False)]


def test_clicks_among_many_narrow_parts_change_none(opened, qtbot):
    strip, middle = opened.strip, TOP + TALL // 2
    opened._split(logic.pieces(opened.clip, opened.parts.length, into=40))
    marks, moved = list(opened.parts), []
    strip.moved.connect(lambda *what: moved.append(what))       # a short pull may end on the same picture: not seen in the marks
    for x in range(round(strip.x_of(1.0)), round(strip.x_of(1.0)) + 60, 4):
        qtbot.mouseClick(strip, Qt.MouseButton.LeftButton, pos=QPoint(x, middle))
    assert not moved and list(opened.parts) == marks
    qtbot.waitUntil(lambda: abs(opened.player.position - strip.seconds_at(x)) < 0.1, timeout=10000)


def test_narrow_parts_are_all_named_and_can_all_be_removed(opened, qtbot):
    opened.resize(1000, 560)
    strip = opened.strip
    short = 25 / strip._inside() * strip.length             # 25 px wide: no room for a cross beside its number
    opened.parts.all = [logic.Part(start, start + short) for start in (0.5, 0.5 + 1.5 * short, 3.0)]
    opened._changed()
    def shown():
        return [number for number, cross in enumerate(strip._crosses) if cross.isVisibleTo(strip)]
    assert shown() == [1, 2]                    # none beside the number of the first: the second one begins there
    assert [(place.whole, place.number) for place in strip._label_places()] == [(False, True), (True, True), (True, True)]
    for number in (0, 1):                       # go into a narrow one, and it has all of its words
        go(opened, qtbot, opened.parts[number].start + short / 2)
        assert number in shown() and strip._label_places()[number].whole
        cross = strip._crosses[number].geometry()
        assert not any(cross.intersects(strip._crosses[other].geometry()) for other in shown() if other != number)
    strip._crosses[1].click()
    assert [round(part.start, 1) for part in opened.parts] == [0.5, 3.0]


def test_a_hundred_parts_never_write_over_each_other(opened, qtbot, app_look):
    strip = opened.strip
    each = opened.clip.seconds / 100
    opened.parts.all = [logic.Part(number * each, (number + 1) * each) for number in range(100)]
    opened._changed()
    for now in (0.0, 1.98, 3.99):
        strip.set_now(now)
        spans = []
        for number, place in enumerate(strip._label_places()):
            if place.whole:
                spans.append((place.x, place.x + 120))
                assert strip._crosses[number].isVisibleTo(strip)
            elif place.number:
                spans.append((place.x, place.x + 14))
        spans.sort()
        assert spans and all(a[1] <= b[0] + 2 for a, b in zip(spans, spans[1:])), now


def test_the_keys(opened, qtbot):
    go(opened, qtbot, 1.0)
    opened.step(1)
    qtbot.waitUntil(lambda: opened.player.position == pytest.approx(1.1, abs=0.02), timeout=10000)
    opened.step(-1)
    qtbot.waitUntil(lambda: opened.player.position == pytest.approx(1.0, abs=0.02), timeout=10000)
    opened.start_here()
    go(opened, qtbot, 3.0)
    opened._to_mark(-1)
    qtbot.waitUntil(lambda: opened.player.position == pytest.approx(1.0, abs=0.02), timeout=10000)
    opened.remove_here()
    assert len(opened.parts) == 0


def test_the_keys_work_without_clicking_into_the_page_first(ctx, video, qtbot):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QMainWindow, QTreeWidget, QTreeWidgetItem
    window = QMainWindow()
    qtbot.addWidget(window)
    page = page_module.TrimPage(ctx, window)
    window.setCentralWidget(page)
    window.show()
    window.activateWindow()
    qtbot.waitExposed(window)
    page.accept_files([str(video)])
    qtbot.waitUntil(lambda: page.clip is not None, timeout=20000)
    go(page, qtbot, 1.0)
    window.setFocus()
    QTest.keyClick(window, Qt.Key.Key_I)
    assert len(page.parts) == 1
    jobs = QTreeWidget(window)                          # a list keeps its own keys
    jobs.addTopLevelItems([QTreeWidgetItem(['one']), QTreeWidgetItem(['two'])])
    jobs.show()
    jobs.setCurrentItem(jobs.topLevelItem(0))
    jobs.setFocus()
    where = page.player.position
    QTest.keyClick(jobs, Qt.Key.Key_Down)
    assert jobs.currentItem() is jobs.topLevelItem(1) and page.player.position == where
    page.shutdown()


def test_another_video_starts_at_its_beginning(opened, qtbot, video, tmp_path):
    go(opened, qtbot, 2.0)
    assert opened.clock.text() == '0:02.00'
    opened.accept_files([make_clip(tmp_path / 'second.mp4', seconds=1)])
    qtbot.waitUntil(lambda: opened.clip.path.name == 'second.mp4', timeout=20000)
    assert opened.clock.text() == '0:00.00' and opened.strip.now == 0


def test_marked_parts_are_not_lost_without_a_question(opened, monkeypatch, video):
    asked = []
    monkeypatch.setattr(page_module, 'confirm', lambda *args, **more: asked.append(args[1]) or False)
    assert opened.can_close() and asked == []
    opened.parts.all = [logic.Part(0, 1)]
    assert opened.has_unsaved() and not opened.can_close() and asked == [texts.CLOSE_TITLE]
    assert opened.accept_files([str(video)]) == texts.OTHER_KEPT


def test_a_failed_part_is_named_and_the_rest_saved(opened, qtbot, monkeypatch):
    real = encode.make

    def make(clip, settings, *args, **more):
        if settings.start == 0:
            raise ConversionError('No luck.')
        return real(clip, settings, *args, **more)
    monkeypatch.setattr(encode, 'make', make)
    opened.parts.all = [logic.Part(0, 1), logic.Part(2, 3)]
    opened._changed()
    opened.press()
    over(opened, qtbot)
    assert opened.result.text() == '1 saved, 1 failed.\nPart 1: No luck.' and opened.unsaved()


def test_unsaved_parts_are_not_lost_without_asking(opened, qtbot, tmp_path, monkeypatch):
    other = make_clip(tmp_path / 'other.mp4', seconds=1)
    opened.parts.all = [logic.Part(0, 1)]
    monkeypatch.setattr(page_module, 'confirm', lambda *_, **__: False)
    opened.accept_files([other])
    assert opened.clip.path.name == 'beach.mp4' and len(opened.parts) == 1
    monkeypatch.setattr(page_module, 'confirm', lambda *_, **__: True)
    opened.accept_files([other])
    qtbot.waitUntil(lambda: opened.clip.path.name == 'other.mp4', timeout=30000)
    assert len(opened.parts) == 0


def test_what_is_no_video_is_refused_and_the_open_one_stays(opened, qtbot, tmp_path):
    from conftest import ffmpeg
    ffmpeg('-f', 'lavfi', '-i', 'sine=duration=1', tmp_path / 'song.mp4')
    said = []
    opened.ctx.bus.message.connect(said.append)
    opened.accept_files([tmp_path / 'song.mp4'])
    qtbot.waitUntil(lambda: bool(said), timeout=30000)
    assert said == [texts.SOUND_ONLY.format(name='song.mp4')] and opened.clip.path.name == 'beach.mp4'


def test_the_page_fits_the_smallest_window(in_language, app_look, opened):
    opened.parts.all = [logic.Part(0, 1), logic.Part(2, 3)]
    for how in texts.HOWS:
        opened.how.set_value(how)
        opened._refresh()
        hint = opened.minimumSizeHint()
        assert hint.width() <= 960 and hint.height() <= 524, how     # 600 without the two bars


def test_a_part_cannot_be_moved_while_it_is_saved(opened, qtbot, monkeypatch):
    go_on, real = threading.Event(), encode.make

    def waits(*args, **more):
        go_on.wait(30)
        return real(*args, **more)
    monkeypatch.setattr(encode, 'make', waits)
    opened.parts.all = [logic.Part(0.0, 1.0)]
    opened._changed()
    opened.press()
    opened.strip.moved.emit(0, 'end', 2.0, False)
    assert opened.saving() and opened.parts.all == [logic.Part(0.0, 1.0)]
    go_on.set()
    over(opened, qtbot)
    assert not opened.unsaved()
    opened.strip.moved.emit(0, 'end', 2.0, False)
    assert opened.parts[0].end == pytest.approx(2.0, abs=0.05) and opened.unsaved()


def test_a_click_on_save_takes_the_time_that_still_stands_in_its_field(opened, qtbot, monkeypatch):
    saved = []
    monkeypatch.setattr(opened, '_save', lambda: saved.append(list(opened.parts.all)))
    opened.parts.all = [logic.Part(0.5, 3.0)]
    opened._changed()
    mark = opened.strip._times[0][1]
    mark.edit()
    mark.field.setText('0:02')
    qtbot.mouseClick(opened.save, Qt.MouseButton.LeftButton)
    assert saved == [[logic.Part(0.5, 2.0)]]


@pytest.mark.parametrize('way', [logic.SEPARATE, logic.TOGETHER, logic.CUT_OUT])
def test_a_stop_is_said(opened, qtbot, ctx, monkeypatch, way):
    begun = threading.Event()

    def goes_on(*_, cancel, **__):
        begun.set()
        while True:
            cancel.check()
            time.sleep(0.01)
    monkeypatch.setattr(encode, 'make', goes_on)
    monkeypatch.setattr(encode, 'make_parts', goes_on)
    opened.parts.all = [logic.Part(1.0, 2.0), logic.Part(2.5, 3.0)]
    opened.becomes.actions_[way].trigger()
    assert opened.way == way
    opened._changed()
    opened.press()
    qtbot.waitUntil(begun.is_set, timeout=30000)
    opened.press()
    qtbot.waitUntil(lambda: not opened.saving() and opened.outcome is not None, timeout=10000)
    assert opened.result.text() == texts.STOPPED and not opened.result.show_button.isVisibleTo(opened)
    assert opened.unsaved() and opened.save.isEnabled()
    opened.remove(0)                            # the next change takes the words away
    assert opened.result.text() == ''


@pytest.mark.parametrize('way', [logic.SEPARATE, logic.TOGETHER])
def test_an_error_nobody_expected_is_said_on_the_page(opened, qtbot, monkeypatch, way):
    def breaks(*_, **__):
        raise KeyError('width')
    monkeypatch.setattr(encode, 'make', breaks)
    monkeypatch.setattr(encode, 'make_parts', breaks)
    opened.parts.all = [logic.Part(0.0, 1.0), logic.Part(2.0, 3.0)]
    opened.becomes.actions_[way].trigger()
    assert opened.way == way
    opened._changed()
    opened.press()
    qtbot.waitUntil(lambda: not opened.saving() and opened.outcome is not None, timeout=10000)
    assert opened.result.text() == core_texts.UNEXPECTED
    assert opened.unsaved() and opened.save.isEnabled()


def test_what_was_saved_before_a_stop_is_shown(opened, qtbot, monkeypatch):
    real, calls = encode.make, []

    def second_one_waits(*args, cancel, **more):
        calls.append(1)
        if len(calls) == 1:
            return real(*args, cancel=cancel, **more)
        while True:
            cancel.check()
            time.sleep(0.01)
    monkeypatch.setattr(encode, 'make', second_one_waits)
    opened.parts.all = [logic.Part(0.0, 1.0), logic.Part(2.0, 3.0)]
    opened._changed()
    opened.press()
    qtbot.waitUntil(lambda: len(calls) == 2, timeout=30000)
    opened.press()
    qtbot.waitUntil(lambda: not opened.saving() and opened.outcome is not None, timeout=10000)
    assert len(opened.outcome.saved) == 1 and opened.result.show_button.isVisibleTo(opened)
    assert opened.result.text() == texts.SAVED.format(count=1) and opened.unsaved()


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


# ----- times that are typed -----

def type_time(opened, number, side, text):
    mark = opened.strip._times[number][0 if side == 'start' else 1]
    mark.edit()
    mark.field.setText(text)
    mark.field.returnPressed.emit()


def test_a_time_can_be_typed(opened, qtbot):
    opened.parts.all = [logic.Part(0.5, 1.0), logic.Part(2.0, 3.0)]
    opened._changed()
    type_time(opened, 1, 'start', '0:02.5')
    assert opened.parts.all == [logic.Part(0.5, 1.0), logic.Part(2.5, 3.0)]
    qtbot.waitUntil(lambda: abs(opened.player.position - 2.5) < 0.05, timeout=10000)
    type_time(opened, 1, 'start', '0:00.7')                         # another part is there: the field says so
    mark = opened.strip._times[1][0]
    assert mark.editing and mark.field.toolTip() == texts.TAKEN and opened.parts.all == [logic.Part(0.5, 1.0), logic.Part(2.5, 3.0)]
    qtbot.keyClick(mark.field, Qt.Key.Key_Escape)
    assert not mark.editing and mark.text() == '0:02.50'


# ----- undo -----

def test_undo_and_redo_of_the_marks(opened, qtbot):
    go(opened, qtbot, 1.0)
    opened.start_here()
    go(opened, qtbot, 2.0)
    opened.end_here()
    assert opened.parts.all == [logic.Part(1.0, 2.0)]
    for seconds in (2.2, 2.6, 3.0):                                 # one pull with the mouse is one step
        opened._edge_moved(0, 'end', seconds, True)
    opened._edge_moved(0, 'end', 3.0, False)
    opened.remove(0)
    assert not len(opened.parts) and not opened.again.isEnabled()
    qtbot.keyClick(opened, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert opened.parts.all == [logic.Part(1.0, 3.0)]
    opened.back.click()
    assert opened.parts.all == [logic.Part(1.0, 2.0)]
    opened.again.click()
    assert opened.parts.all == [logic.Part(1.0, 3.0)]
    for _ in range(3):
        opened.undo()
    assert not len(opened.parts) and not opened.back.isEnabled()


# ----- one video -----

def test_the_marked_parts_become_one_video(opened, qtbot, video):
    before = snapshot(video.parent)
    opened.parts.all = [logic.Part(0.5, 1.2), logic.Part(2.3, 3.5)]
    opened.how.set_value('lossless')
    opened.becomes.actions_['together'].trigger()
    assert not opened.how.buttons['lossless'].isEnabled() and opened.how.value() == 'exact'
    assert texts.MADE_ANEW in opened.note.text() and opened.save.text() == texts.SAVE_TOGETHER
    opened.press()
    over(opened, qtbot)
    (one,) = opened.outcome.saved
    clip = media.read(one.path)
    assert clip.path.name == 'beach, parts.mp4' and round(clip.video.seconds, 2) == 1.9
    assert abs(clip.audio[0].seconds - clip.video.seconds) < 0.03
    assert opened.result.isVisibleTo(opened) and not opened.unsaved() and snapshot(video.parent) == before
    opened.becomes.actions_['separate'].trigger()
    assert opened.how.value() == 'lossless' and opened.ctx.settings.section('trim', logic.DEFAULTS)['how'] == 'lossless'


def test_what_is_marked_can_be_cut_out(opened, qtbot):
    opened.parts.all = [logic.Part(1.0, 3.0)]
    opened.becomes.actions_['cut_out'].trigger()
    opened.press()
    over(opened, qtbot)
    (one,) = opened.outcome.saved
    clip = media.read(one.path)
    assert clip.path.name == 'beach, shorter.mp4' and round(clip.video.seconds, 2) == 2.0
    opened.parts.all = [logic.Part(0.0, opened.parts.length)]
    opened._changed()
    assert not opened.save.isEnabled() and opened.note.text() == texts.NOTHING_LEFT


# ----- a size, equal pieces -----

def test_parts_fit_under_a_size(opened, qtbot, monkeypatch):
    seen = []
    real = encode.make
    monkeypatch.setattr(encode, 'make', lambda clip, settings, *rest, **more: seen.append(settings) or real(clip, settings, *rest, **more))
    opened.parts.all = [logic.Part(0.5, 2.5)]
    opened.limit.setText('nothing')
    assert not opened.save.isEnabled() and opened.note.text() == texts.LIMIT_WRONG
    opened.limit.setText('0,2 MB')
    assert opened.save.isEnabled() and '200 KB' in opened.note.text()
    opened.press()
    over(opened, qtbot)
    assert seen[0].fit_bytes == 200_000 and opened.outcome.saved[0].path.stat().st_size <= 200_000
    opened.how.set_value('lossless')
    assert not opened.limit_row.isVisibleTo(opened) and opened._limit() is None


def test_split_into_equal_pieces(opened, qtbot):
    opened.becomes.actions_['cut_out'].trigger()
    opened.ask_split()
    window = opened.findChild(page_module.SplitWindow)
    window.every.setText('0:01.5')
    assert len(window.pieces()[0]) == 3 and window.main.isEnabled() and '1.0 s' in window.note.text()
    window.every.setText('0:00.01')
    assert not window.main.isEnabled()
    window.way.set_value('into')
    window.into.setValue(4)
    window.main.click()
    assert [(part.start, part.end) for part in opened.parts] == [(0, 1), (1, 2), (2, 3), (3, 4)] and opened.way == logic.SEPARATE
    opened.undo()
    assert not len(opened.parts)


# ----- words -----

def test_how_to_mark_is_said_until_something_is_marked(opened):
    assert opened.strip.how_to.isVisibleTo(opened) and texts.START_HERE in opened.strip.how_to.text()
    opened.start_here()
    assert not opened.strip.how_to.isVisibleTo(opened)


def test_a_long_name_leaves_room_for_the_rest(in_language, app_look, opened, qtbot):
    from pathlib import Path
    from types import SimpleNamespace
    opened.resize(960, 524)                                         # 600 without the two bars
    opened.clip = SimpleNamespace(path=Path('A long name of a video ' * 5 + 'end.mp4'), seconds=4.0, video=opened.clip.video)
    opened._show_name()
    side = opened.name.parentWidget()
    side.layout().activate()
    assert opened.name.height() >= opened.name.heightForWidth(196) and opened.name.text().endswith('end.mp4')
    assert opened.another.geometry().bottom() < opened.clock.y() and opened.split.geometry().bottom() < side.height()


# ----- waiting, and half a download -----

def test_typed_times_count_or_nothing_is_saved(opened, qtbot):
    opened.parts.all = [logic.Part(0.5, 1.5), logic.Part(2.0, 3.0)]
    opened._changed()
    said = []
    opened.ctx.bus.message.connect(said.append)
    started = []
    opened._save = lambda: started.append(list(opened.parts))
    mark = opened.strip._times[0][1]                                        # where the first part ends
    for typed, why in (('later', field_texts.WRONG), ('0:09', field_texts.TOO_LATE.format(time='0:04.00')), ('0:02.5', texts.TAKEN)):
        mark.edit()
        mark.field.setText(typed)
        qtbot.mouseClick(opened.save, Qt.MouseButton.LeftButton)
        assert started == [] and said[-1] == why and mark.editing and mark.field.property('error'), typed
        opened._save_key()
        assert started == []
    mark.field.setText('0:01')
    qtbot.mouseClick(opened.save, Qt.MouseButton.LeftButton)
    assert started == [[logic.Part(0.5, 1.0), logic.Part(2.0, 3.0)]] and not mark.editing
    mark.edit()
    mark.field.setText('0:01.2')
    opened._save_key()
    assert started[-1][0] == logic.Part(0.5, 1.2)


def test_a_time_under_a_narrow_part_stays_while_the_video_moves_on(opened, qtbot):
    opened.resize(1000, 560)
    strip = opened.strip
    short = 25 / strip._inside() * strip.length
    opened.parts.all = [logic.Part(start, start + short) for start in (0.5, 0.5 + 1.5 * short, 3.0)]
    opened._changed()
    strip.set_now(0.5)
    mark = strip._times[0][0]
    assert mark.isVisibleTo(strip)
    mark.edit()
    mark.field.setText('0:00.3')
    strip.set_now(2.0)
    assert mark.editing
    assert mark.field.take() and opened.parts[0].start == pytest.approx(0.3, abs=0.01)
    strip.set_now(2.1)
    assert not mark.isVisibleTo(strip)


def test_the_keys_to_open_and_to_save(opened, qtbot, monkeypatch):
    known = {shortcut.key().toString(): shortcut for shortcut in opened.findChildren(QShortcut)}
    assert known['Ctrl+O'].whatsThis() and known['Ctrl+S'].whatsThis()
    asked = []
    monkeypatch.setattr(QFileDialog, 'getOpenFileName', lambda *_: asked.append(1) or ('', ''))
    known['Ctrl+O'].activated.emit()
    assert asked == [1]
    known['Ctrl+S'].activated.emit()                        # nothing is marked
    assert opened.job is None
    opened.parts.all = [logic.Part(1.0, 2.0)]
    opened._changed()
    known['Ctrl+S'].activated.emit()
    assert opened.saving()
    known['Ctrl+S'].activated.emit()                        # it never stops
    assert not opened.job.token.cancelled
    over(opened, qtbot)
    assert len(opened.outcome.saved) == 1


def test_a_stop_that_comes_too_late_tells_what_was_saved(opened, qtbot, monkeypatch):
    real = logic.save_together

    def stopped_at_the_end(job, *args):
        made = real(job, *args)
        job.token.cancel()
        return made
    monkeypatch.setattr(logic, 'save_together', stopped_at_the_end)
    opened.parts.all = [logic.Part(0.0, 1.0), logic.Part(2.0, 3.0)]
    opened.becomes.actions_['together'].trigger()
    opened._changed()
    opened.press()
    over(opened, qtbot)
    assert len(opened.outcome.saved) == 1 and opened.result.show_button.isVisibleTo(opened) and texts.STOPPED not in opened.result.text()


def test_a_stop_while_it_waits_is_said_too(opened, qtbot, ctx):
    held = threading.Event()
    ctx.jobs.submit('Other work', 'Convert', lambda job: held.wait(20), heavy=True)
    try:
        opened.parts.all = [logic.Part(1.0, 2.0)]
        opened._changed()
        opened.press()
        qtbot.waitUntil(lambda: 'Other work' in opened.result.text(), timeout=5000)
        opened.press()
        qtbot.waitUntil(lambda: not opened.saving() and opened.outcome is not None, timeout=5000)
        assert opened.result.text() == texts.STOPPED and opened.save.isEnabled()
    finally:
        held.set()


def test_it_waits_while_another_video_is_made(opened, qtbot, ctx):
    held = threading.Event()
    other = ctx.jobs.submit('Other work', 'Convert', lambda job: held.wait(20), heavy=True)
    try:
        opened.parts.all = [logic.Part(0.5, 1.5)]
        opened._changed()
        opened.press()
        qtbot.waitUntil(lambda: 'Other work' in opened.result.text(), timeout=5000)
        assert opened.save.text() == texts.STOP and opened.job.waiting
    finally:
        held.set()
    qtbot.waitUntil(lambda: not other.active, timeout=5000)
    over(opened, qtbot)
    assert len(opened.outcome.saved) == 1


def test_half_a_download_says_where_it_ends(page, qtbot, tmp_path):
    whole = tmp_path / 'whole.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=10:d=40', '-c:v', 'libx264', '-preset', 'ultrafast', '-g', 10, '-movflags', '+faststart', whole)
    half = tmp_path / 'half.mp4'
    half.write_bytes(whole.read_bytes()[:whole.stat().st_size // 2])
    page.accept_files([half])
    qtbot.waitUntil(lambda: page.stops is not None, timeout=30000)
    assert 5 < page.stops < 35 and page.rate.text().startswith('Ends at') and page.parts.length == page.stops
    page.parts.start_here(page.stops - 3)                           # to where it ends: this can be saved
    page._changed()
    page.press()
    over(page, qtbot)
    assert not page.outcome.problems and abs(media.read(page.outcome.saved[0].path).seconds - 3) < 0.3
