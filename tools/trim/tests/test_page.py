"""The page with a real small video: open, mark, save. The sound stays off: nothing is played aloud."""
import threading
import time

import pytest
from PySide6.QtCore import QPoint, Qt

from conftest import make_clip, snapshot
from core import encode, media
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
    assert (opened.name.text(), opened.facts.text(), opened.rate.text()) == ('beach.mp4', '160×90  0:04', '10 fps')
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


def test_parts_close_together_each_keep_their_cross(opened, qtbot):
    opened.resize(1000, 560)
    strip = opened.strip
    short = 25 / strip._inside() * strip.length             # 25 px wide: no room for a cross beside its number
    opened.parts.all = [logic.Part(start, start + short) for start in (0.5, 0.5 + 1.5 * short, 3.0)]
    opened._changed()
    crosses = [cross for cross in strip._crosses if cross.isVisibleTo(strip)]
    assert len(crosses) == 3
    assert all(not a.geometry().intersects(b.geometry()) for a, b in zip(crosses, crosses[1:]))
    crosses[1].click()
    assert [round(part.start, 1) for part in opened.parts] == [0.5, 3.0]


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
